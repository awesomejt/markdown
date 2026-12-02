namespace Markdown.Windows.Document;

/// <summary>
/// The first external document of a launch, opened before WinUI starts so reading and
/// parsing overlap application and window startup (WIN-003D). The first window adopts the
/// loader and watcher. The watcher is armed before the read, as in a normal open; a change
/// it reports before a window connects is latched and replayed on connection.
/// </summary>
internal sealed class StartupOpen
{
    private readonly object _lock = new();
    private Action? _changed;
    private bool _changedBeforeConnect;

    public string RawInput { get; }
    public DocumentLoader Loader { get; }
    public DocumentWatcher? Watcher { get; }

    private StartupOpen(string rawInput, DocumentCapability capability, Func<Action, DocumentWatcher?> watch)
    {
        RawInput = rawInput;
        Loader = new DocumentLoader();
        Watcher = watch(OnChanged);
        Loader.Open(capability);
    }

    /// <summary>Starts loading <paramref name="rawInput"/>, or returns null when it is not a local document input.</summary>
    public static StartupOpen? TryStart(string rawInput) =>
        TryStart(rawInput, static (path, changed) => new DocumentWatcher(path, changed));

    internal static StartupOpen? TryStart(string rawInput, Func<string, Action, DocumentWatcher?> watch)
    {
        if (!DocumentCapability.TryFromUserInput(rawInput, out var capability, out _) || capability is null)
        {
            return null;
        }
        return new StartupOpen(
            rawInput,
            capability,
            changed => string.IsNullOrEmpty(capability.FullPath) ? null : watch(capability.FullPath, changed));
    }

    /// <summary>Routes watcher reports to <paramref name="changed"/>; true when one arrived before this call.</summary>
    public bool Connect(Action changed)
    {
        lock (_lock)
        {
            _changed = changed;
            return _changedBeforeConnect;
        }
    }

    internal void OnChanged()
    {
        Action? changed;
        lock (_lock)
        {
            changed = _changed;
            if (changed is null)
            {
                _changedBeforeConnect = true;
                return;
            }
        }
        changed();
    }
}
