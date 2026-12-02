using System.Runtime.InteropServices;
using System.Text.Json.Nodes;

namespace Markdown.Windows;

/// <summary>Opt-in, count/time-only instrumentation for the single-document launch probe.</summary>
internal static partial class LaunchTrace
{
    private static readonly object s_lock = new();
    private static readonly Dictionary<string, long> s_marks = new();
    private static readonly Dictionary<string, int> s_hits = new();
    private static readonly Dictionary<string, double> s_durations = new();
    // CPU charged to the marking thread and to the whole process, in TSC cycles (WIN-003D).
    private static readonly Dictionary<string, ulong> s_threadCycles = new();
    private static readonly Dictionary<string, ulong> s_processCycles = new();
    internal static bool Enabled { get; set; }

    [LibraryImport("kernel32.dll")]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static partial bool QueryThreadCycleTime(IntPtr thread, out ulong cycles);

    [LibraryImport("kernel32.dll")]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static partial bool QueryProcessCycleTime(IntPtr process, out ulong cycles);

    [LibraryImport("kernel32.dll")]
    private static partial IntPtr GetCurrentThread();

    [LibraryImport("kernel32.dll")]
    private static partial IntPtr GetCurrentProcess();

    internal static void Mark(string name)
    {
        if (!Enabled) return;
        var tick = Measurement.Qpc();
        _ = QueryThreadCycleTime(GetCurrentThread(), out var threadCycles);
        _ = QueryProcessCycleTime(GetCurrentProcess(), out var processCycles);
        lock (s_lock)
        {
            if (s_marks.TryAdd(name, tick))
            {
                s_threadCycles[name] = threadCycles;
                s_processCycles[name] = processCycles;
            }
            s_hits[name] = s_hits.GetValueOrDefault(name) + 1;
        }
    }

    internal static void Duration(string name, TimeSpan duration)
    {
        if (!Enabled) return;
        lock (s_lock) { s_durations.TryAdd(name, duration.TotalMilliseconds); }
    }

    /// <summary>
    /// Cycle counters advance at the invariant TSC rate while a thread runs. Spin briefly
    /// after the measured interval to convert them to milliseconds of CPU time.
    /// </summary>
    private static double CyclesPerMs()
    {
        var thread = GetCurrentThread();
        var best = 0.0;
        for (var attempt = 0; attempt < 3; attempt++)
        {
            _ = QueryThreadCycleTime(thread, out var startCycles);
            var start = Measurement.Qpc();
            long now;
            do { now = Measurement.Qpc(); } while (Measurement.QpcToMs(start, now) < 10);
            _ = QueryThreadCycleTime(thread, out var endCycles);
            // A preempted spin undercounts; keep the highest rate.
            best = Math.Max(best, (endCycles - startCycles) / Measurement.QpcToMs(start, now));
        }
        return best;
    }

    internal static JsonObject Report()
    {
        var cyclesPerMs = CyclesPerMs();
        lock (s_lock)
        {
            var marks = new JsonObject();
            foreach (var (name, tick) in s_marks) marks[name] = tick;
            var durations = new JsonObject();
            foreach (var (name, duration) in s_durations) durations[name] = duration;
            var hits = new JsonObject();
            foreach (var (name, count) in s_hits) hits[name] = count;
            var threadCycles = new JsonObject();
            foreach (var (name, cycles) in s_threadCycles) threadCycles[name] = cycles;
            var processCycles = new JsonObject();
            foreach (var (name, cycles) in s_processCycles) processCycles[name] = cycles;
            return new JsonObject
            {
                ["marks_qpc"] = marks,
                ["mark_hits"] = hits,
                ["durations_ms"] = durations,
                ["thread_cycles"] = threadCycles,
                ["process_cycles"] = processCycles,
                ["cycles_per_ms"] = cyclesPerMs,
            };
        }
    }
}
