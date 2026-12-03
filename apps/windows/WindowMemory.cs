using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Text.Json.Nodes;
using Markdown.Windows.Core;
using Markdown.Windows.Document;

namespace Markdown.Windows;

/// <summary>
/// Whole-window retained memory in one real app process (WIN-003L). The launch window stays
/// empty as an anchor. Each document cycle opens the profile in a new window, waits for its
/// first fragment to be presented, reloads it, waits for the reloaded document to be presented
/// and closes the window. Each window cycle opens and closes an empty New Window. After every
/// cycle the probe forces collection at an idle point and samples process memory, handle,
/// GDI/USER and live core-handle counts.
/// </summary>
public static partial class Measurement
{
    private const uint GR_GDIOBJECTS = 0, GR_USEROBJECTS = 1;

    [LibraryImport("user32.dll")]
    private static partial uint GetGuiResources(nint hProcess, uint uiFlags);

    internal static async Task RunWindowMemoryAsync(ReaderApp app, string docPath, int cycles, Action close)
    {
        using var completed = new ManualResetEventSlim(false);
        // A 5 MiB cycle takes about two seconds; leave generous room before declaring a hang.
        var limit = TimeSpan.FromSeconds(60 + 20.0 * cycles);
        var watchdog = new Thread(() =>
        {
            if (!completed.Wait(limit))
            {
                Console.Error.WriteLine("window-memory: timed out before validated shutdown");
                Console.Error.Flush();
                Program.TerminateNow(1);
            }
        })
        { IsBackground = true, Name = "window-memory-watchdog" };
        watchdog.Start();
        try
        {
            await PresentedFrameAsync();
            var baseline = await IdleSampleAsync(app, 0);
            var fragments = 0;
            var documentCycles = new JsonArray();
            for (var cycle = 1; cycle <= cycles; cycle++)
            {
                var started = Stopwatch.StartNew();
                var (released, count, opened, reloaded) = await DocumentCycleAsync(app, docPath, cycle);
                fragments = count;
                var sample = await IdleSampleAsync(app, cycle);
                released.Report(sample);
                sample["open_generation"] = opened;
                sample["reload_generation"] = reloaded;
                sample["cycle_ms"] = Math.Round(started.Elapsed.TotalMilliseconds, 2);
                documentCycles.Add((JsonNode)sample);
                Console.Error.WriteLine($"window-memory: document cycle {cycle}");
            }
            var windowCycles = new JsonArray();
            for (var cycle = 1; cycle <= cycles; cycle++)
            {
                var released = await WindowCycleAsync(app, cycle);
                var sample = await IdleSampleAsync(app, cycle);
                released.Report(sample);
                windowCycles.Add((JsonNode)sample);
            }
            var report = new JsonObject
            {
                ["mode"] = "window-memory",
                ["cycles"] = cycles,
                ["fragments"] = fragments,
                ["baseline"] = baseline,
                ["document_cycles"] = documentCycles,
                ["window_cycles"] = windowCycles,
                ["idle_point"] = "Anchor window only; three presented frames, then three rounds of blocking " +
                    "compacting gen-2 collection, pending finalizers and one presented frame",
            };
            close();
            if (!Program.WaitZeroLiveHandles(2000)) throw new InvalidOperationException("Measurement leaked core handles");
            Console.WriteLine(report.ToJsonString());
            Console.Out.Flush();
            completed.Set();
            Program.TerminateNow(0);
        }
        catch (Exception ex)
        {
            Console.Error.WriteLine(ex);
            Console.Error.Flush();
            Program.TerminateNow(1);
        }
    }

    // Each cycle runs in its own method, so no state-machine slot of the caller (unoptimized
    // Debug code keeps every local) holds the window during the idle sample.
    private static async Task<(ReleaseProbe Released, int Fragments, ulong Opened, ulong Reloaded)> DocumentCycleAsync(
        ReaderApp app, string docPath, int cycle)
    {
        var window = app.NewWindow();
        // Closing a window revokes its capability, so each cycle opens as File > Open does.
        window.OpenCapability(DocumentCapability.FromPickerPath(docPath));
        var opened = await WaitForPresentedDocumentAsync(window, null, null, $"cycle {cycle} open");
        var fragments = window.Reader.CurrentPlan!.Fragments.Count;
        window.ReloadCommand();
        var reloaded = await WaitForPresentedDocumentAsync(window, window.Loader.Document, window.Loader.Plan,
            $"cycle {cycle} reload");
        var released = ReleaseProbe.Watch(window);
        await CloseAndWaitAsync(app, window, $"cycle {cycle}");
        return (released, fragments, opened, reloaded);
    }

    private static async Task<ReleaseProbe> WindowCycleAsync(ReaderApp app, int cycle)
    {
        var window = app.NewWindow();
        await PresentedFrameAsync();
        if (window.Loader.HasFile || window.Reader.CurrentPlan is not null)
            throw new InvalidOperationException($"window cycle {cycle}: New Window was not empty");
        var released = ReleaseProbe.Watch(window);
        await CloseAndWaitAsync(app, window, $"window cycle {cycle}");
        return released;
    }

    /// <summary>
    /// Waits until the loader holds a document and plan that replace <paramref name="previous"/>
    /// and <paramref name="previousPlan"/>, the reader shows that generation, and its first
    /// fragment is presented with matching text. Reloading unchanged content publishes a copied
    /// snapshot at the same generation with a rebuilt plan; the reader then keeps its displayed
    /// rows for the same generation, so a reload is recognized by the loader's replaced objects.
    /// </summary>
    private static async Task<ulong> WaitForPresentedDocumentAsync(ReaderWindow window, CoreDocument? previous,
        Render.RenderPlan? previousPlan, string label)
    {
        var wait = Stopwatch.StartNew();
        while (window.Loader.IsLoading || window.Loader.Document is not { } document ||
               ReferenceEquals(document, previous) || window.Loader.Plan is not { } plan ||
               ReferenceEquals(plan, previousPlan) || window.Reader.CurrentPlan is null ||
               window.Reader.CurrentGeneration != document.Generation)
        {
            if (window.Loader.Error is not null)
                throw new InvalidOperationException($"{label}: load failed: {window.Loader.Error}");
            if (wait.Elapsed > TimeSpan.FromSeconds(30))
                throw new TimeoutException($"{label}: the document was not replaced and presented " +
                    $"(loading={window.Loader.IsLoading}, sameDocument={ReferenceEquals(window.Loader.Document, previous)}, " +
                    $"samePlan={ReferenceEquals(window.Loader.Plan, previousPlan)}, " +
                    $"generation={window.Loader.Document?.Generation}, shown={window.Reader.CurrentGeneration})");
            window.SyncFromLoader();
            await Task.Delay(10);
        }
        _ = await WaitForCorrectViewportAsync(window.Reader, 0, label, TimeSpan.FromSeconds(5));
        return window.Loader.Document!.Generation;
    }

    /// <summary>Weak references to a closed window's main parts, read after the idle collection.</summary>
    private sealed class ReleaseProbe
    {
        private readonly WeakReference _window, _reader, _loader;

        private ReleaseProbe(ReaderWindow window)
        {
            _window = new WeakReference(window);
            _reader = new WeakReference(window.Reader);
            _loader = new WeakReference(window.Loader);
        }

        internal static ReleaseProbe Watch(ReaderWindow window) => new(window);

        internal void Report(JsonObject sample)
        {
            sample["window_collected"] = !_window.IsAlive;
            sample["reader_collected"] = !_reader.IsAlive;
            sample["loader_collected"] = !_loader.IsAlive;
        }
    }

    private static async Task CloseAndWaitAsync(ReaderApp app, ReaderWindow window, string label)
    {
        window.Close();
        var wait = Stopwatch.StartNew();
        while (app.Windows.Contains(window))
        {
            if (wait.Elapsed > TimeSpan.FromSeconds(5))
                throw new TimeoutException($"{label}: window did not close");
            await Task.Delay(10);
        }
        if (app.Windows.Count != 1) throw new InvalidOperationException($"{label}: expected only the anchor window");
    }

    private static async Task<JsonObject> IdleSampleAsync(ReaderApp app, int cycle)
    {
        for (var i = 0; i < 3; i++) await PresentedFrameAsync();
        // Native XAML releases managed peers only after a collection and a UI turn, so repeat.
        for (var i = 0; i < 3; i++)
        {
            GC.Collect(2, GCCollectionMode.Aggressive, blocking: true, compacting: true);
            GC.WaitForPendingFinalizers();
            await PresentedFrameAsync();
        }
        GC.Collect(2, GCCollectionMode.Forced, blocking: true, compacting: true);
        using var process = Process.GetCurrentProcess();
        var gc = GC.GetGCMemoryInfo(GCKind.Any);
        var core = CoreRuntime.LiveHandles();
        return new JsonObject
        {
            ["cycle"] = cycle,
            ["windows"] = app.Windows.Count,
            ["private_bytes"] = process.PrivateMemorySize64,
            ["working_set_bytes"] = process.WorkingSet64,
            ["gc_heap_bytes"] = GC.GetTotalMemory(forceFullCollection: false),
            ["gc_committed_bytes"] = gc.TotalCommittedBytes,
            ["handles"] = process.HandleCount,
            ["gdi_objects"] = GetGuiResources(process.Handle, GR_GDIOBJECTS),
            ["user_objects"] = GetGuiResources(process.Handle, GR_USEROBJECTS),
            ["core_sessions"] = core.Sessions,
            ["core_jobs"] = core.Jobs,
            ["core_snapshots"] = core.Snapshots,
        };
    }
}
