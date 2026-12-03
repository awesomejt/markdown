using System.Diagnostics;
using System.IO;
using System.Text;
using Markdown.Windows.Document;
using Markdown.Windows.Render;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media;

namespace Markdown.Windows;

/// <summary>Opt-in native regressions with controlled row and viewport geometry.</summary>
internal static class IntraRowChecks
{
    internal const string Marker = "Tall retained paragraph";
    internal static string Fixture => "# Before\n\n" + Marker + "\n\n" +
        string.Join("\n\n", Enumerable.Range(0, 35).Select(i => $"Following paragraph {i}."));

    internal static void Configure(ReaderControl reader, double rowHeight = 600)
    {
        // Control geometry rather than relying on installed font metrics. Recycled
        // containers must regain automatic height when they represent another row.
        reader.DocumentList.ContainerContentChanging += (_, args) =>
        {
            if (args.ItemContainer is RowItem row)
                row.Height = !args.InRecycleQueue && reader.CurrentPlan is { } plan &&
                    args.ItemIndex >= 0 && args.ItemIndex < plan.Fragments.Count &&
                    plan.Fragments[args.ItemIndex].Text == Marker ? rowHeight : double.NaN;
        };
    }

    internal static int Target(ReaderWindow window) => window.Loader.Plan!.Fragments.FindIndex(f => f.Text == Marker);

    internal static async Task WaitLoaded(ReaderWindow window, ulong? afterGeneration = null)
    {
        var wait = Stopwatch.StartNew();
        while (wait.ElapsedMilliseconds < 5000)
        {
            window.SyncFromLoader();
            if (!window.Loader.IsLoading && window.Loader.Document is { } document && window.Loader.Plan is not null &&
                (afterGeneration is null || document.Generation > afterGeneration.Value)) return;
            await Task.Delay(20);
        }
        throw new TimeoutException("intra-row document did not load");
    }

    internal static async Task AssertTop(ReaderWindow window, int target, double expected, string stage)
    {
        var wait = Stopwatch.StartNew();
        var top = double.NaN;
        while (wait.ElapsedMilliseconds < 3000)
        {
            window.Reader.DocumentList.UpdateLayout();
            var row = window.Reader.BoundRows.FirstOrDefault(r => r.ItemIndex == target);
            try
            {
                if (row is not null && row.ActualHeight > 0)
                {
                    top = row.TransformToVisual(window.Reader.DocumentList).TransformPoint(default).Y;
                    var text = window.Loader.Plan!.Fragments[target].Text;
                    if (Math.Abs(top - expected) <= 2 && top < window.Reader.DocumentList.ActualHeight &&
                        top + row.ActualHeight > 0 && row.ShownText == text && row.RenderedTextMatches(text) &&
                        !window.Reader.HasPendingRowRestore) return;
                }
            }
            catch (Exception ex) when (ex is ArgumentException or InvalidOperationException) { }
            await Task.Delay(20);
        }
        throw new InvalidOperationException($"{stage}: target={target}, top={top:F2}, expected={expected:F2}");
    }

    internal static async Task Place(ReaderWindow window, double offset)
    {
        var target = Target(window);
        if (target < 0) throw new InvalidOperationException("intra-row target missing");
        window.Reader.ScrollToFragment(target);
        await AssertTop(window, target, 0, "initial tall-row navigation");
        var scroll = FindScroll(window.Reader.DocumentList) ?? throw new InvalidOperationException("intra-row scroll viewer missing");
        scroll.ChangeView(null, scroll.VerticalOffset + offset, null, disableAnimation: true);
        await AssertTop(window, target, -offset, "tall-row placement");
    }

    private static ScrollViewer? FindScroll(DependencyObject node)
    {
        if (RowItem.TryAs<ScrollViewer>(node) is { } scroll) return scroll;
        for (var i = 0; i < VisualTreeHelper.GetChildrenCount(node); i++)
            if (FindScroll(VisualTreeHelper.GetChild(node, i)) is { } found) return found;
        return null;
    }

    internal static async Task Run(ReaderApp app, string directory)
    {
        var file = Path.Combine(directory, "intra-row.md");
        File.WriteAllText(file, Fixture, new UTF8Encoding(false));
        var window = app.NewWindow();
        Configure(window.Reader);
        window.OpenCapability(DocumentCapability.FromPickerPath(file));
        await WaitLoaded(window);
        foreach (var offset in new[] { 300.0, 590.0 })
        {
            await Place(window, offset);
            var saved = window.Reader.SavePosition(window.Loader.Document)
                ?? throw new InvalidOperationException("intra-row save failed");
            if (saved.RowPosition is null || Math.Abs(saved.RowPosition.RowTopFraction + offset / 600) > 0.005)
                throw new InvalidOperationException("intra-row visual metadata missing or incorrect");
            window.Reader.RestorePosition(saved with
            {
                RowPosition = saved.RowPosition with { TextFingerprint = RowViewportPosition.Fingerprint("changed target") },
            }, window.Loader.Document);
            await AssertTop(window, Target(window), 0, "changed fingerprint fallback");
            window.Reader.RestorePosition(saved, window.Loader.Document);
            await AssertTop(window, Target(window), -offset, "retained original row");
            // Unchanged reload and edits before the target must retain the real
            // visual offset, even though the fragment index moves after the edit.
            window.ReloadCommand();
            await WaitLoaded(window);
            await AssertTop(window, Target(window), -offset, "Reload");
            var beforeEdit = window.Loader.Document!.Generation;
            File.WriteAllText(file, $"# Inserted {offset}\n\nNew paragraph.\n\n" + Fixture, new UTF8Encoding(false));
            window.Loader.RefreshExternal();
            await WaitLoaded(window, beforeEdit);
            if (Target(window) != 3) throw new InvalidOperationException("external edit did not move the target fragment");
            await AssertTop(window, Target(window), -offset, "external edit");

            var restored = app.NewWindow();
            Configure(restored.Reader);
            restored.Reader.DocumentList.Height = 200; // sole visible tall row at offset 300
            restored.PendingRestorePosition = window.Reader.SavePosition(window.Loader.Document);
            restored.OpenCapability(DocumentCapability.FromPickerPath(file));
            await WaitLoaded(restored);
            await AssertTop(restored, Target(restored), -offset, "new window with short viewport");
            if (offset == 300)
            {
                var sole = restored.Reader.SavePosition(restored.Loader.Document)!;
                restored.Reader.ScrollToFragment(0);
                restored.Reader.RestorePosition(sole, restored.Loader.Document);
                await AssertTop(restored, Target(restored), -300, "sole visible row");
                // Reflow/scaling: apply the fraction to the new native row height.
                restored.Reader.SetTextScale(1.5);
                restored.Reader.DocumentList.Width = 350;
                var row = restored.Reader.BoundRows.First(r => r.ItemIndex == Target(restored));
                row.Height = 900;
                restored.Reader.DocumentList.UpdateLayout();
                restored.Reader.RestorePosition(sole, restored.Loader.Document);
                await AssertTop(restored, Target(restored), -450, "reflow and scale");
            }
            restored.CloseCommand();
        }
        // A removed target must remain safe and use the core fallback without the
        // previous row fraction being applied to unrelated text.
        var beforeRemoval = window.Loader.Document!.Generation;
        File.WriteAllText(file, "# Replacement\n\nUnrelated body.\n", new UTF8Encoding(false));
        window.Loader.RefreshExternal();
        await WaitLoaded(window, beforeRemoval);
        if (Target(window) >= 0) throw new InvalidOperationException("target removal was not published");
        await AssertTop(window, 0, 0, "removed target fallback");
        var beforeLastRow = window.Loader.Document!.Generation;
        File.WriteAllText(file, string.Join("\n\n", Enumerable.Range(0, 35).Select(i => $"Preceding paragraph {i}.")) +
            "\n\n" + Marker + "\n", new UTF8Encoding(false));
        window.Loader.RefreshExternal();
        await WaitLoaded(window, beforeLastRow);
        window.Reader.DocumentList.Height = 200;
        window.Reader.DocumentList.UpdateLayout();
        var lastTarget = Target(window);
        var anchor = window.Loader.Document!.AnchorAt(window.Loader.Plan!.SourceOffsetAt(new DocumentPosition(lastTarget, 0), window.Loader.Document));
        var lastSaved = new SavedPosition(anchor, anchor, null, RowViewportPosition.Create(-300, 600, Marker));
        window.Reader.RestorePosition(lastSaved, window.Loader.Document);
        await AssertTop(window, lastTarget, -300, "last row offset");
        window.Reader.RestorePosition(lastSaved with { RowPosition = RowViewportPosition.Create(-590, 600, Marker) }, window.Loader.Document);
        await AssertTop(window, lastTarget, -400, "last row clamps to document end");
        window.Reader.RestorePosition(lastSaved, window.Loader.Document);
        if (!window.Reader.HasPendingRowRestore) throw new InvalidOperationException("direct manipulation test requires a queued restore");
        window.Reader.OnDirectManipulationStarted(window.Reader.DocumentList, new object());
        if (window.Reader.HasPendingRowRestore) throw new InvalidOperationException("direct manipulation did not cancel restoration");
        // The native input event does not itself navigate to a different row;
        // verify that its cancelled adjustment cannot later move the leading row.
        await AssertTop(window, lastTarget, 0, "direct manipulation cancels adjustment");
        await Task.Delay(100);
        await AssertTop(window, lastTarget, 0, "direct manipulation remains cancelled");
        window.Reader.RestorePosition(lastSaved, window.Loader.Document);
        window.Reader.ScrollToFragment(0);
        await AssertTop(window, 0, 0, "navigation supersedes deferred restore");
        await Task.Delay(100);
        await AssertTop(window, 0, 0, "deferred restore stays cancelled");
        window.CloseCommand();
        Console.WriteLine("smoke: intra-row 300/590, sole row, refresh, Reload, reflow/scale, removal, end clamp and cancellation passed.");
    }
}
