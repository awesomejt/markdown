using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Text.Json;
using System.Text.Json.Nodes;
using Markdown.Windows.Core;
using Markdown.Windows.Document;
using Markdown.Windows.Render;
using Microsoft.UI.Xaml;
using Windows.System;

namespace Markdown.Windows;

/// <summary>
/// Development performance measurements (D-012/D-016) launched by measure.py or directly via --measure.
/// Outputs structured JSON results to stdout.
/// </summary>
public static partial class Measurement
{
    [LibraryImport("kernel32.dll")]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static partial bool QueryPerformanceCounter(out long lpPerformanceCount);

    [LibraryImport("kernel32.dll")]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static partial bool QueryPerformanceFrequency(out long lpFrequency);

    [LibraryImport("dwmapi.dll")]
    private static partial int DwmFlush();

    private static readonly long s_frequency = GetFrequency();

    private static long GetFrequency()
    {
        _ = QueryPerformanceFrequency(out var freq);
        return freq > 0 ? freq : Stopwatch.Frequency;
    }

    public static long Qpc()
    {
        _ = QueryPerformanceCounter(out var qpc);
        return qpc;
    }

    public static double QpcToMs(long from, long to)
    {
        return (to - from) * 1000.0 / s_frequency;
    }

    private static CoreDocument ParseDoc(byte[] bytes)
    {
        using var session = new CoreSession("measure");
        var res = session.ParseBlocking(bytes, null, copyUnchanged: true);
        session.Close();
        return res.Document ?? throw new InvalidOperationException("Failed to parse document for measurement");
    }

    public static int Run(string[] args)
    {
        if (args.Length < 1)
        {
            Console.Error.WriteLine("Usage: Markdown.Windows.exe --measure <launch|interaction|repeated=N> [document-path]");
            return 2;
        }

        var modeArg = args[0];
        var docPath = args.Length > 1 ? args[1] : null;

        if (modeArg == "launch")
        {
            return RunLaunch(docPath);
        }
        if (modeArg.StartsWith("repeated=", StringComparison.Ordinal) &&
            int.TryParse(modeArg.AsSpan(9), out var count) && count > 0)
        {
            return RunRepeated(docPath, count);
        }
        if (modeArg == "interaction")
        {
            return RunInteraction(docPath);
        }
        if (modeArg.StartsWith("refresh=", StringComparison.Ordinal) &&
            int.TryParse(modeArg.AsSpan(8), out var refreshCount) && refreshCount > 0)
        {
            return RunRefresh(docPath, refreshCount);
        }
        if (modeArg == "plan")
        {
            return RunPlan(docPath);
        }

        Console.Error.WriteLine($"Unknown measure mode: {modeArg}");
        return 2;
    }

    internal static async Task RunWindowAsync(ReaderWindow window, string mode, Action close)
    {
        using var completed = new ManualResetEventSlim(false);
        var watchdog = new Thread(() =>
        {
            if (!completed.Wait(TimeSpan.FromSeconds(40)))
            {
                Console.Error.WriteLine("window-measure: timed out before validated shutdown");
                Console.Error.Flush();
                Program.TerminateNow(1);
            }
        })
        { IsBackground = true, Name = "window-measure-watchdog" };
        watchdog.Start();
        try
        {
            Console.Error.WriteLine("window-measure: load");
            var timeout = Stopwatch.StartNew();
            while (window.Loader.IsLoading || window.Loader.Document is null || window.Reader.CurrentPlan is null)
            {
                if (window.Loader.Error is not null || timeout.ElapsedMilliseconds > 30000)
                    throw new InvalidOperationException("Window measurement failed to load");
                await Task.Delay(25);
            }
            Console.Error.WriteLine("window-measure: frame");
            // A restored session must present its saved top fragment as the first visible row (WIN-003K).
            var launchTarget = Program.RestoreMeasureTop ?? 0;
            var (launchViewport, presented) = await WaitForCorrectViewportAsync(
                window.Reader, launchTarget, "launch viewport", TimeSpan.FromSeconds(5),
                requireTop: Program.RestoreMeasureTop is not null);
            // Storage reads up to the presented launch viewport (WIN-003J), before any jump.
            var launchIo = ProcessIoEvidence.Report();
            Console.Error.WriteLine("window-measure: presented");
            JsonObject? scroll = null;
            if (mode.StartsWith("scroll-", StringComparison.Ordinal))
                scroll = await ScrollPacingAsync(window.Reader, mode);
            var jumps = new JsonArray();
            var jumpTimes = new JsonArray();
            if (mode == "restore-seed")
            {
                await SeedRestorationAsync(window, Program.RestoreSeedPosition!, close);
                completed.Set();
                Program.TerminateNow(0);
                return;
            }
            if (mode == "jump-frame")
            {
                var plan = window.Reader.CurrentPlan!;
                foreach (var (name, index) in new[]
                {
                    ("end", plan.Fragments.Count - 1),
                    ("start", 0),
                    ("middle", plan.Fragments.Count / 2),
                })
                {
                    var beforeViewport = window.Reader.MeasurementViewportEvidence(index);
                    if (beforeViewport.IntersectsViewport)
                    {
                        throw new InvalidOperationException($"jump {name}: target {index} was already visible before the jump");
                    }
                    var before = Qpc();
                    window.Reader.ScrollToFragment(index);
                    var (afterViewport, jumpPresented) = await WaitForCorrectViewportAsync(window.Reader, index, $"jump {name}", TimeSpan.FromSeconds(5));
                    var elapsedMs = QpcToMs(before, jumpPresented);
                    jumps.Add((JsonNode)ViewportReport(name, beforeViewport, afterViewport, offscreenBefore: true, elapsedMs));
                    jumpTimes.Add((JsonNode)JsonValue.Create(elapsedMs));
                }
            }
            else if (mode == "jump-wrong-target")
            {
                var plan = window.Reader.CurrentPlan!;
                var expected = plan.Fragments.Count - 1;
                window.Reader.ScrollToFragment(0);
                await PresentedFrameAsync();
                ThrowIfNotCorrectlyVisible(window.Reader.MeasurementViewportEvidence(expected), $"jump wrong-target: expected {expected}");
            }
            else if (mode == "viewport-timeout")
            {
                var target = window.Reader.CurrentPlan!.Fragments.Count - 1;
                _ = await WaitForCorrectViewportAsync(window.Reader, target, "viewport timeout probe", TimeSpan.FromMilliseconds(100));
            }
            var report = new JsonObject
            {
                ["mode"] = mode,
                ["presented_qpc"] = presented,
                ["qpc_frequency"] = s_frequency,
                ["fragments"] = window.Reader.CurrentPlan!.Fragments.Count,
                ["realized_rows"] = window.Reader.BoundRows.Count,
                ["launch_viewport"] = ViewportReport("launch", launchViewport, launchViewport, offscreenBefore: null, elapsedMs: null),
                ["peak_rss_mib"] = Process.GetCurrentProcess().PeakWorkingSet64 / (1024.0 * 1024.0),
                ["launch_io"] = launchIo,
                ["jumps"] = jumps,
                ["jump_ms"] = jumpTimes,
                ["proxy"] = "WinUI layout + two CompositionTarget.Rendering callbacks + DwmFlush; not physical display latency",
            };
            if (LaunchTrace.Enabled) report["trace"] = LaunchTrace.Report();
            if (scroll is not null) report["scroll"] = scroll;
            Console.Error.WriteLine("window-measure: close");
            close();
            Console.Error.WriteLine("window-measure: closed");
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

    /// <summary>
    /// Scrolls a saved-position target to the top, saves the session as the app does on exit,
    /// and reports the fragment restore-launch must present first (WIN-003K).
    /// </summary>
    private static async Task SeedRestorationAsync(ReaderWindow window, string position, Action close)
    {
        var count = window.Reader.CurrentPlan!.Fragments.Count;
        var target = position == "deep" ? count * 9 / 10 : Math.Min(count - 1, Math.Max(1, count / 100));
        window.Reader.ScrollToFragment(target);
        var (evidence, _) = await WaitForCorrectViewportAsync(window.Reader, target, $"seed {position}",
            TimeSpan.FromSeconds(5), requireTop: true);
        var document = window.Loader.Document!;
        var saved = window.Reader.SavePosition(document)
            ?? throw new InvalidOperationException("seed: no reading position to save");
        var state = WindowRestorationState.Create(window.Loader.Capability!.FullPath, saved,
            window.Preferences.TextScaleValue, window.Reader.IsOutlineVisible);
        close();
        if (!Program.WaitZeroLiveHandles(2000)) throw new InvalidOperationException("Measurement leaked core handles");
        // Closing saved the same session; write the verified one explicitly and read it back.
        RestorationStore.Save([state]);
        var stored = RestorationStore.Load();
        if (stored.Count != 1 || stored[0].ToSavedPosition() is null)
            throw new InvalidOperationException("seed: restoration state did not round-trip");
        Console.WriteLine(new JsonObject
        {
            ["mode"] = "restore-seed",
            ["position"] = position,
            ["fragments"] = count,
            ["top_index"] = target,
            ["seed_viewport"] = ViewportReport("seed", evidence, evidence, offscreenBefore: null, elapsedMs: null),
        }.ToJsonString());
        Console.Out.Flush();
    }

    private static async Task PresentedFrameAsync()
    {
        // Two rendering turns ensure layout has been submitted before the compositor flush.
        for (var i = 0; i < 2; i++)
        {
            var completion = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
            EventHandler<object>? handler = null;
            handler = (_, _) =>
            {
                Microsoft.UI.Xaml.Media.CompositionTarget.Rendering -= handler;
                completion.TrySetResult();
            };
            Microsoft.UI.Xaml.Media.CompositionTarget.Rendering += handler;
            try { await completion.Task.WaitAsync(TimeSpan.FromSeconds(5)); }
            finally { Microsoft.UI.Xaml.Media.CompositionTarget.Rendering -= handler; }
        }
        var flushResult = DwmFlush();
        if (flushResult != 0)
        {
            throw new InvalidOperationException($"DwmFlush failed with HRESULT 0x{flushResult:X8}");
        }
    }

    /// <summary>
    /// Waits frame by frame and returns the QPC of the first presented frame whose layout
    /// shows the target correctly. The stamp precedes the check, so verification cost and
    /// any later frames are not charged to the measured interval.
    /// </summary>
    private static async Task<(MeasurementViewportEvidence Evidence, long PresentedQpc)> WaitForCorrectViewportAsync(
        ReaderControl reader, int target, string label, TimeSpan timeout, bool requireTop = false)
    {
        var wait = Stopwatch.StartNew();
        MeasurementViewportEvidence last = default;
        while (wait.Elapsed < timeout)
        {
            await PresentedFrameAsync();
            var presented = Qpc();
            last = reader.MeasurementViewportEvidence(target);
            if (last.IsCorrectlyVisible && (!requireTop || last.VisibleFirstIndex == target)) return (last, presented);
        }
        throw new TimeoutException($"{label}: timed out waiting for target {target} (bound={last.RowBound}, textMatches={last.TextMatches}, visible={last.IntersectsViewport}, viewport={last.VisibleFirstIndex}..{last.VisibleLastIndex})");
    }

    private static void ThrowIfNotCorrectlyVisible(MeasurementViewportEvidence viewport, string label)
    {
        if (!viewport.IsCorrectlyVisible)
        {
            throw new InvalidOperationException($"{label}: wrong target (bound={viewport.RowBound}, textMatches={viewport.TextMatches}, visible={viewport.IntersectsViewport})");
        }
    }

    private static JsonObject ViewportReport(string name, MeasurementViewportEvidence before,
        MeasurementViewportEvidence after, bool? offscreenBefore, double? elapsedMs)
    {
        var report = new JsonObject
        {
            ["name"] = name,
            ["target_index"] = after.TargetIndex,
            // Computed from every bound row's geometry, independently of the target lookup.
            ["visible_first_index"] = after.VisibleFirstIndex,
            ["visible_last_index"] = after.VisibleLastIndex,
            ["expected_text_characters"] = after.ExpectedTextCharacters,
            ["observed_text_characters"] = after.ObservedTextCharacters,
            ["row_bound"] = after.RowBound,
            ["text_matches"] = after.TextMatches,
            ["visible"] = after.IntersectsViewport,
            ["correct"] = after.IsCorrectlyVisible,
        };
        if (offscreenBefore.HasValue) report["offscreen_before"] = offscreenBefore.Value && !before.IntersectsViewport;
        if (elapsedMs.HasValue) report["elapsed_ms"] = elapsedMs.Value;
        return report;
    }

    private static int RunLaunch(string? docPath)
    {
        var proc = Process.GetCurrentProcess();
        var startTime = proc.StartTime;
        var startQpc = Qpc();

        if (string.IsNullOrEmpty(docPath) || !File.Exists(docPath))
        {
            Console.Error.WriteLine($"File not found: {docPath}");
            return 1;
        }

        var sw = Stopwatch.StartNew();
        var bytes = File.ReadAllBytes(docPath);
        var readMs = sw.Elapsed.TotalMilliseconds;

        var coreDoc = ParseDoc(bytes);
        var parseMs = sw.Elapsed.TotalMilliseconds - readMs;

        var plan = RenderPlan.Build(coreDoc, () => false);
        var planMs = sw.Elapsed.TotalMilliseconds - readMs - parseMs;

        // Presentation flush
        var flushSw = Stopwatch.StartNew();
        var flushResult = DwmFlush();
        if (flushResult != 0)
        {
            throw new InvalidOperationException($"DwmFlush failed with HRESULT 0x{flushResult:X8}");
        }
        var flushMs = flushSw.Elapsed.TotalMilliseconds;
        var pipelineMs = sw.Elapsed.TotalMilliseconds;

        proc.Refresh();
        var peakRss = proc.PeakWorkingSet64 / 1024;
        var currentRss = proc.WorkingSet64 / 1024;

        var report = new JsonObject
        {
            ["mode"] = "launch",
            ["document"] = Path.GetFileName(docPath),
            ["source_bytes"] = bytes.Length,
            ["nodes"] = coreDoc.NodeCount,
            ["fragments"] = plan.Fragments.Count,
            ["read_ms"] = readMs,
            ["parse_ms"] = parseMs,
            ["plan_ms"] = planMs,
            ["dwm_flush_ms"] = flushMs,
            ["pipeline_ms"] = pipelineMs,
            ["peak_rss_kib"] = peakRss,
            ["working_set_kib"] = currentRss,
            ["pipeline_under_400ms"] = pipelineMs <= 400.0,
            ["presentation_measured"] = false,
        };

        Console.WriteLine(report.ToJsonString(new JsonSerializerOptions { WriteIndented = true }));
        return 0;
    }

    /// <summary>
    /// First render-plan build in a fresh process (WIN-003C), with the allocation volume and GC
    /// work charged to that build. The core document is parsed and copied before timing starts.
    /// </summary>
    private static int RunPlan(string? docPath)
    {
        if (string.IsNullOrEmpty(docPath) || !File.Exists(docPath))
        {
            Console.Error.WriteLine($"File not found: {docPath}");
            return 1;
        }

        var bytes = File.ReadAllBytes(docPath);
        var doc = ParseDoc(bytes);

        var gen0 = GC.CollectionCount(0);
        var gen1 = GC.CollectionCount(1);
        var gen2 = GC.CollectionCount(2);
        var pause = GC.GetTotalPauseDuration();
        var allocated = GC.GetAllocatedBytesForCurrentThread();
        var start = Qpc();
        var plan = RenderPlan.Build(doc, () => false);
        var planMs = QpcToMs(start, Qpc());
        var allocatedBytes = GC.GetAllocatedBytesForCurrentThread() - allocated;

        var runs = 0;
        foreach (var fragment in plan.Fragments)
        {
            runs += fragment.Runs.Length;
        }

        var report = new JsonObject
        {
            ["mode"] = "plan",
            ["document"] = Path.GetFileName(docPath),
            ["source_bytes"] = bytes.Length,
            ["nodes"] = doc.NodeCount,
            ["fragments"] = plan.Fragments.Count,
            ["runs"] = runs,
            ["accounted_bytes"] = plan.AccountedBytes,
            ["plan_ms"] = planMs,
            ["allocated_bytes"] = allocatedBytes,
            ["gc_gen0"] = GC.CollectionCount(0) - gen0,
            ["gc_gen1"] = GC.CollectionCount(1) - gen1,
            ["gc_gen2"] = GC.CollectionCount(2) - gen2,
            ["gc_pause_ms"] = (GC.GetTotalPauseDuration() - pause).TotalMilliseconds,
            ["plan_sha256"] = PlanDigest(plan),
        };

        Console.WriteLine(report.ToJsonString(new JsonSerializerOptions { WriteIndented = true }));
        return 0;
    }

    /// <summary>
    /// Digest of every presentation value a plan exposes, so builds from different binaries can be
    /// compared for semantic identity after a construction change.
    /// </summary>
    private static string PlanDigest(RenderPlan plan)
    {
        using var hash = System.Security.Cryptography.IncrementalHash.CreateHash(System.Security.Cryptography.HashAlgorithmName.SHA256);
        var buffer = new System.Text.StringBuilder();
        void Field(object? value)
        {
            var text = Convert.ToString(value, System.Globalization.CultureInfo.InvariantCulture) ?? "␀";
            buffer.Append(text.Length).Append(':').Append(text).Append(';');
            if (buffer.Length > 1 << 16)
            {
                Flush();
            }
        }
        void Flush()
        {
            hash.AppendData(System.Text.Encoding.UTF8.GetBytes(buffer.ToString()));
            buffer.Clear();
        }

        Field(plan.AccountedBytes);
        Field(plan.Properties.Count);
        plan.Properties.ForEach(Field);
        Field(plan.Fragments.Count);
        foreach (var f in plan.Fragments)
        {
            Field(f.Kind); Field(f.HeadingLevel); Field(f.HeadingStart); Field(f.Indent); Field(f.Quote);
            Field(f.Language); Field(f.IsHeader); Field(f.StartsBlock); Field(f.SeparatorBefore); Field(f.Utf8Length);
            Field(f.Images.Count);
            foreach (var image in f.Images)
            {
                Field(plan.Images.IndexOf(image));
            }
            Field(f.Runs.Length);
            foreach (var r in f.Runs)
            {
                Field(r.Text); Field(r.Style); Field(r.Link); Field(r.NodeId); Field(r.NodeCharOffset); Field(r.Atomic);
            }
        }
        Field(plan.Outline.Count);
        foreach (var o in plan.Outline)
        {
            Field(o.Title); Field(o.Anchor); Field(o.Level); Field(o.Fragment);
        }
        Field(plan.Targets.Count);
        foreach (var t in plan.Targets)
        {
            Field(t.Kind); Field(t.Fragment); Field(t.Uri); Field(t.Anchor);
        }
        Field(plan.Images.Count);
        foreach (var i in plan.Images)
        {
            Field(i.Target); Field(i.Alt); Field(i.Failure); Field(i.Width); Field(i.Height); Field(i.Data?.Length);
        }
        Flush();
        return Convert.ToHexStringLower(hash.GetHashAndReset());
    }

    private static int RunRepeated(string? docPath, int count)
    {
        if (string.IsNullOrEmpty(docPath) || !File.Exists(docPath))
        {
            Console.Error.WriteLine($"File not found: {docPath}");
            return 1;
        }

        var bytes = File.ReadAllBytes(docPath);
        var proc = Process.GetCurrentProcess();
        proc.Refresh();
        var baselineRss = proc.WorkingSet64 / (1024 * 1024);

        var results = new JsonArray();
        for (var i = 1; i <= count; i++)
        {
            var sw = Stopwatch.StartNew();
            var doc = ParseDoc(bytes);
            var plan = RenderPlan.Build(doc, () => false);
            var elapsedMs = sw.Elapsed.TotalMilliseconds;

            proc.Refresh();
            var rssMib = proc.WorkingSet64 / (1024.0 * 1024.0);

            results.Add((JsonNode)new JsonObject
            {
                ["load"] = i,
                ["elapsed_ms"] = elapsedMs,
                ["retained_rss_mib"] = Math.Round(rssMib, 2),
            });

            // Allow GC trim
            GC.Collect(2, GCCollectionMode.Aggressive, blocking: true, compacting: true);
        }

        proc.Refresh();
        var finalRss = proc.WorkingSet64 / (1024.0 * 1024.0);

        var report = new JsonObject
        {
            ["mode"] = "repeated",
            ["document"] = Path.GetFileName(docPath),
            ["loads"] = count,
            ["baseline_rss_mib"] = baselineRss,
            ["final_rss_mib"] = Math.Round(finalRss, 2),
            ["loads_data"] = results,
        };

        Console.WriteLine(report.ToJsonString(new JsonSerializerOptions { WriteIndented = true }));
        return 0;
    }

    private static int RunInteraction(string? docPath)
    {
        if (string.IsNullOrEmpty(docPath) || !File.Exists(docPath))
        {
            Console.Error.WriteLine($"File not found: {docPath}");
            return 1;
        }

        var bytes = File.ReadAllBytes(docPath);
        var doc = ParseDoc(bytes);
        var plan = RenderPlan.Build(doc, () => false);

        // 1. Off-screen jump timing (simulated navigation to middle and last headings)
        var jumpTimes = new List<double>();
        if (plan.Outline.Count > 0)
        {
            var targets = new[] { plan.Outline.Count / 2, plan.Outline.Count - 1, 0 };
            foreach (var t in targets)
            {
                var targetFrag = plan.Outline[t].Fragment;
                var sw = Stopwatch.StartNew();
                // Model jump target resolution
                var resolved = plan.Fragments[targetFrag];
                _ = resolved.Text;
                jumpTimes.Add(sw.Elapsed.TotalMilliseconds);
            }
        }

        // 2. Select All and Copy plain / source slice timing
        var copySw = Stopwatch.StartNew();
        var allText = plan.TextBetween(new DocumentPosition(0, 0), new DocumentPosition(plan.Fragments.Count - 1, plan.Fragments[^1].Text.Length));
        var allSource = plan.SourceBetween(new DocumentPosition(0, 0), new DocumentPosition(plan.Fragments.Count - 1, plan.Fragments[^1].Text.Length), doc);
        var copyMs = copySw.Elapsed.TotalMilliseconds;

        // Clipboard write
        var clipSw = Stopwatch.StartNew();
        NativeClipboard.Set(0, allText, allSource);
        var clipWriteMs = clipSw.Elapsed.TotalMilliseconds;

        // Clipboard readback
        var readbackText = NativeClipboard.ReadUnicodeText();
        var readbackMarkdown = NativeClipboard.ReadMarkdownBytes();

        var report = new JsonObject
        {
            ["mode"] = "interaction",
            ["document"] = Path.GetFileName(docPath),
            ["fragments"] = plan.Fragments.Count,
            ["outline_count"] = plan.Outline.Count,
            ["target_resolution_ms"] = jumpTimes.Count > 0 ? jumpTimes.Max() : 0.0,
            ["meets_target_resolution_150ms"] = jumpTimes.Count == 0 || jumpTimes.Max() <= 150.0,
            ["copy_slice_ms"] = copyMs,
            ["clipboard_write_ms"] = clipWriteMs,
            ["plain_chars"] = allText.Length,
            ["markdown_bytes"] = allSource.Length,
            ["markdown_equals_source"] = allSource.SequenceEqual(doc.Source),
            ["readback_plain_equals_model"] = readbackText == allText,
            ["readback_markdown_equals_source"] = readbackMarkdown is not null && readbackMarkdown.SequenceEqual(doc.Source),
        };

        Console.WriteLine(report.ToJsonString(new JsonSerializerOptions { WriteIndented = true }));
        return 0;
    }
    private static int RunRefresh(string? docPath, int count)
    {
        if (string.IsNullOrEmpty(docPath) || !File.Exists(docPath))
        {
            Console.Error.WriteLine($"File not found: {docPath}");
            return 1;
        }

        var original = File.ReadAllBytes(docPath);
        var maxLen = Math.Max(original.Length - 64, 0);
        var cut = -1;
        for (var i = maxLen; i >= 0; i--)
        {
            if (original[i] == (byte)'\n')
            {
                cut = i;
                break;
            }
        }
        if (cut < 0) cut = original.Length;

        var prefix = System.Text.Encoding.UTF8.GetBytes("Refreshed from outside.\n\n");
        var edited = new byte[prefix.Length + cut];
        Buffer.BlockCopy(prefix, 0, edited, 0, prefix.Length);
        Buffer.BlockCopy(original, 0, edited, prefix.Length, cut);

        using var session = new CoreSession("measure-refresh");
        var initialRes = session.ParseBlocking(original, null, copyUnchanged: true);
        var initialDoc = initialRes.Document ?? throw new InvalidOperationException("initial parse failed");
        var initialPlan = RenderPlan.Build(initialDoc, () => false);

        if (initialPlan.Outline.Count == 0)
        {
            throw new InvalidOperationException("document has no headings");
        }

        var middleHeading = initialPlan.Outline.Count / 2;
        var expectedTitle = initialDoc.OutlineTitle(middleHeading);
        var middleFrag = initialPlan.Outline[middleHeading].Fragment;
        var middleOffset = initialPlan.SourceOffsetAt(new DocumentPosition(middleFrag, 0), initialDoc);
        var initialAnchor = initialDoc.AnchorAt(middleOffset) ?? throw new InvalidOperationException("failed to anchor middle heading");
        var savedPosition = new SavedPosition(initialAnchor, initialAnchor, null);

        var proc = Process.GetCurrentProcess();
        proc.Refresh();
        var baselineRssMib = Math.Round(proc.WorkingSet64 / (1024.0 * 1024.0), 2);

        var results = new JsonArray();
        try
        {
            for (var iteration = 1; iteration <= count; iteration++)
            {
                var bytesToWrite = (iteration % 2 == 1) ? edited : original;
                var sw = Stopwatch.StartNew();
                File.WriteAllBytes(docPath, bytesToWrite);

                var readBytes = File.ReadAllBytes(docPath);
                var parseRes = session.ParseBlocking(readBytes, null, copyUnchanged: false);
                using var newDoc = parseRes.Document ?? throw new InvalidOperationException("refresh parse failed");
                var newPlan = RenderPlan.Build(newDoc, () => false);
                var flushResult = DwmFlush();
                if (flushResult != 0)
                {
                    throw new InvalidOperationException($"DwmFlush failed with HRESULT 0x{flushResult:X8}");
                }
                var refreshMs = sw.Elapsed.TotalMilliseconds;

                var topRes = newDoc.ResolveAnchor(savedPosition.Top);
                var restoredPos = topRes is not null ? newPlan.PositionAtSourceOffset(topRes.Value.SourceOffset, newDoc) : (DocumentPosition?)null;
                var keptPlace = restoredPos is not null &&
                                restoredPos.Value.FragmentIndex >= 0 &&
                                (newPlan.Fragments[restoredPos.Value.FragmentIndex].Text.Contains(expectedTitle, StringComparison.Ordinal) ||
                                 newPlan.Outline.Any(o => o.Title == expectedTitle && Math.Abs(o.Fragment - restoredPos.Value.FragmentIndex) <= 1));

                proc.Refresh();
                var currentRssMib = Math.Round(proc.WorkingSet64 / (1024.0 * 1024.0), 2);

                results.Add((JsonNode)new JsonObject
                {
                    ["iteration"] = iteration,
                    ["refresh_ms"] = Math.Round(refreshMs, 2),
                    ["kept_place"] = keptPlace,
                    ["baseline_footprint_mib"] = baselineRssMib,
                    ["footprint_mib"] = currentRssMib,
                });

                GC.Collect(2, GCCollectionMode.Aggressive, blocking: true, compacting: true);
            }
        }
        finally
        {
            initialDoc.Dispose();
            try
            {
                File.WriteAllBytes(docPath, original);
            }
            catch
            {
            }
        }

        var report = new JsonObject
        {
            ["mode"] = "refresh",
            ["document"] = Path.GetFileName(docPath),
            ["refreshes"] = count,
            ["baseline_footprint_mib"] = baselineRssMib,
            ["refreshes_data"] = results,
        };

        Console.WriteLine(report.ToJsonString(new JsonSerializerOptions { WriteIndented = true }));
        return 0;
    }
}
