using System.Security.Cryptography;
using System.Text;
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
public sealed record SavedPosition(
    byte[] Top,
    byte[] SelectionStart,
    byte[]? SelectionEnd,
    RowViewportPosition? RowPosition = null);

/// <summary>
/// The bounded visual portion of a saved top fragment.  It is deliberately a
/// fraction of row height rather than a character or pixel offset: reflow,
/// text scaling and DPI can change both of those independently of the source.
/// </summary>
public sealed record RowViewportPosition(double RowTopFraction, string TextFingerprint)
{
    // A saved row must intersect the viewport top.  Keeping the lower bound
    // open avoids restoring an entirely invisible row after malformed state.
    public const double MinimumFraction = -0.999999;

    public static RowViewportPosition? Create(double rowTop, double rowHeight, string text)
    {
        if (!double.IsFinite(rowTop) || !double.IsFinite(rowHeight) || rowHeight <= 0 ||
            rowTop > 0 || rowTop + rowHeight <= 0)
        {
            return null;
        }

        var fraction = Math.Clamp(rowTop / rowHeight, MinimumFraction, 0);
        return new RowViewportPosition(fraction, Fingerprint(text));
    }

    public static RowViewportPosition? FromSerialized(double? fraction, string? fingerprint)
    {
        if (fraction is not { } value || !double.IsFinite(value) || value < MinimumFraction || value > 0 ||
            fingerprint is null || fingerprint.Length != 64 || !fingerprint.All(Uri.IsHexDigit))
        {
            return null;
        }
        return new RowViewportPosition(value, fingerprint.ToUpperInvariant());
    }

    public bool TryOffset(double rowHeight, string text, out double offset)
    {
        offset = 0;
        if (!double.IsFinite(RowTopFraction) || RowTopFraction < MinimumFraction || RowTopFraction > 0 ||
            !double.IsFinite(rowHeight) || rowHeight <= 0 ||
            string.IsNullOrEmpty(TextFingerprint) ||
            !CryptographicOperations.FixedTimeEquals(
                Encoding.ASCII.GetBytes(TextFingerprint),
                Encoding.ASCII.GetBytes(Fingerprint(text))))
        {
            return false;
        }

        offset = RowTopFraction * rowHeight;
        return double.IsFinite(offset);
    }

    public static string Fingerprint(string text) =>
        Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(text)));
}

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

        // Anchor-only fallbacks restore fragment starts. Pick the nearest visible
        // boundary to minimize that snap: a mostly visible
        // heading wins, but the readable successor wins over a nearly clipped tail.
        var distance = Math.Abs(top);
        if (_index is null || distance < _distance || (distance == _distance && index < _index.Value))
        {
            _index = index;
            _distance = distance;
        }
    }
}
