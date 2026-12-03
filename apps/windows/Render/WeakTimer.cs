using Microsoft.UI.Dispatching;

namespace Markdown.Windows.Render;

/// <summary>
/// Creates dispatcher timers whose Tick handler holds its owner weakly (WIN-003L).
/// </summary>
/// <remarks>
/// A <see cref="DispatcherQueueTimer"/> is a plain WinRT object and takes no part in XAML
/// reference tracking. Its native side holds the Tick delegate's COM wrapper strongly, so a
/// handler that captures its owner forms a cycle across the interop boundary
/// (native timer → delegate → owner → timer) that the GC cannot collect. Every window that
/// created one stayed alive after it was closed, with its document, plan and rows.
/// </remarks>
internal static class WeakTimer
{
    /// <summary>
    /// Returns a stopped timer on the current thread's dispatcher, or null without one.
    /// <paramref name="tick"/> must not capture <paramref name="owner"/>; pass a static lambda.
    /// </summary>
    internal static DispatcherQueueTimer? Create<T>(T owner, TimeSpan interval, bool repeating,
        Action<T, DispatcherQueueTimer, object> tick) where T : class
    {
        var timer = DispatcherQueue.GetForCurrentThread()?.CreateTimer();
        if (timer is null)
        {
            return null;
        }
        timer.Interval = interval;
        timer.IsRepeating = repeating;
        var weakOwner = new WeakReference<T>(owner);
        timer.Tick += (sender, args) =>
        {
            if (weakOwner.TryGetTarget(out var target))
            {
                tick(target, sender, args);
            }
            else
            {
                sender.Stop();
            }
        };
        return timer;
    }
}
