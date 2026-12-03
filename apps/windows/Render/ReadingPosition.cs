using Markdown.Windows.Core;

namespace Markdown.Windows.Render;

/// <summary>
/// A reading position in rendered text: the document position (fragment and character offset)
/// at the top of the view, and the optional text selection.
/// </summary>
public sealed record ReadingPosition(DocumentPosition Top, DocumentSelection? Selection)
{
    public static ReadingPosition Default => new(new DocumentPosition(0, 0), null);
}

/// <summary>
/// A reading position saved as core block anchors (specs/session), which survive external edits,
/// reloads, and application relaunches where rendered indices and character offsets do not.
/// </summary>
public sealed record SavedPosition(byte[] Top, byte[] SelectionStart, byte[]? SelectionEnd);

/// <summary>Chooses the visible row boundary nearest the viewport top, independent of XAML order.</summary>
internal struct VisibleRowSelection(double viewportHeight)
{
    private int? _index;
    private double _distance;

    public readonly int? FragmentIndex => _index;

    public void Consider(int index, double top, double height)
    {
        if (!double.IsFinite(viewportHeight) || viewportHeight <= 0 || index < 0 || !double.IsFinite(top) || !double.IsFinite(height) || height <= 0 ||
            top + height <= 0 || top >= viewportHeight) return;

        // Anchors currently restore fragment starts, not an intra-row pixel offset.
        // Pick the nearest visible boundary to minimize that snap: a mostly visible
        // heading wins, but the readable successor wins over a nearly clipped tail.
        var distance = Math.Abs(top);
        if (_index is null || distance < _distance || (distance == _distance && index < _index.Value))
        {
            _index = index;
            _distance = distance;
        }
    }
}
