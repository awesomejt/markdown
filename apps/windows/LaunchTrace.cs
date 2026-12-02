using System.Text.Json.Nodes;

namespace Markdown.Windows;

/// <summary>Opt-in, count/time-only instrumentation for the single-document launch probe.</summary>
internal static class LaunchTrace
{
    private static readonly object s_lock = new();
    private static readonly Dictionary<string, long> s_marks = new();
    private static readonly Dictionary<string, int> s_hits = new();
    private static readonly Dictionary<string, double> s_durations = new();
    internal static bool Enabled { get; set; }

    internal static void Mark(string name)
    {
        if (!Enabled) return;
        var tick = Measurement.Qpc();
        lock (s_lock)
        {
            s_marks.TryAdd(name, tick);
            s_hits[name] = s_hits.GetValueOrDefault(name) + 1;
        }
    }

    internal static void Duration(string name, TimeSpan duration)
    {
        if (!Enabled) return;
        lock (s_lock) { s_durations.TryAdd(name, duration.TotalMilliseconds); }
    }

    internal static JsonObject Report()
    {
        lock (s_lock)
        {
            var marks = new JsonObject();
            foreach (var (name, tick) in s_marks) marks[name] = tick;
            var durations = new JsonObject();
            foreach (var (name, duration) in s_durations) durations[name] = duration;
            var hits = new JsonObject();
            foreach (var (name, count) in s_hits) hits[name] = count;
            return new JsonObject { ["marks_qpc"] = marks, ["mark_hits"] = hits, ["durations_ms"] = durations };
        }
    }
}
