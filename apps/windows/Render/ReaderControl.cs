using System.Diagnostics;
using Markdown.Windows.Core;
using Markdown.Windows.Render;
using Microsoft.UI.Dispatching;
using Microsoft.UI.Input;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Automation;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Input;
using Windows.Foundation;
using Windows.System;
using Windows.UI.Core;

namespace Markdown.Windows.Render;

/// <summary>
/// Native WinUI presentation control: a virtualized document ListView with recycled RowItems,
/// an outline ListView sidebar for jumping to headings, and global multi-row selection with
/// Win32 clipboard copying.
/// </summary>
public sealed partial class ReaderControl : UserControl
{
    private readonly Grid _rootGrid = new();
    private readonly ListView _documentList = new()
    {
        SelectionMode = ListViewSelectionMode.None,
        IsItemClickEnabled = false,
    };
    private readonly ListView _outlineList = new()
    {
        SelectionMode = ListViewSelectionMode.Single,
        IsItemClickEnabled = true,
    };
    private readonly HashSet<RowItem> _boundRows = [];
    private readonly Microsoft.UI.Dispatching.DispatcherQueueTimer? _autoScrollTimer;
    private readonly Microsoft.UI.Dispatching.DispatcherQueueTimer? _positionRestoreTimer;

    public ImageSourceCache ImageCache { get; } = new();

    private RenderPlan? _plan;
    private ScrollViewer? _scrollViewer;
    private bool _suppressOutlineSelection;
    private int _pendingFocusIndex = -1;
    private int _lastScrolledFragmentIndex = 0;
    private long _lastScrolledTimestamp;
    private long _positionRestoreOperation;
    private PendingRowRestore? _pendingRowRestore;

    private DocumentPosition? _dragAnchor;
    private bool _isDragging;
    private Point _lastPointerPosition;

    private sealed class PendingRowRestore(long operation, int fragmentIndex, RowViewportPosition position)
    {
        public long Operation { get; } = operation;
        public int FragmentIndex { get; } = fragmentIndex;
        public RowViewportPosition Position { get; } = position;
        public long Started { get; } = Stopwatch.GetTimestamp();
        public double PreviousTop { get; set; } = double.NaN;
        public double PreviousHeight { get; set; } = double.NaN;
        public double PreviousExtent { get; set; } = double.NaN;
    }

    public Func<Uri, bool>? ExternalUriLauncher { get; set; }
    public event Action<string, string?>? RelativeLinkActivated;
    public Expander PropertiesView { get; } = new() { Visibility = Visibility.Collapsed, HorizontalAlignment = HorizontalAlignment.Stretch };

    public ListView DocumentList => _documentList;
    public bool IsOutlineVisible
    {
        get => _outlineList.Visibility == Visibility.Visible;
        set
        {
            _outlineList.Visibility = value ? Visibility.Visible : Visibility.Collapsed;
            if (_rootGrid.ColumnDefinitions.Count > 0)
            {
                _rootGrid.ColumnDefinitions[0].Width = value ? new GridLength(240) : new GridLength(0);
            }
        }
    }

    public ListView OutlineList => _outlineList;
    public IReadOnlyCollection<RowItem> BoundRows => _boundRows;
    internal long MeasurementRowsBound { get; private set; }
    internal long MeasurementRowsUnbound { get; private set; }
    internal long MeasurementWheelEvents { get; private set; }
    internal ScrollViewer MeasurementScroller => EnsureScrollViewer()
        ?? throw new InvalidOperationException("Reader has no scroll viewport");
    public RenderPlan? CurrentPlan => _plan;
    public ulong CurrentGeneration { get; private set; }
    public double TextScale { get; private set; } = 1.0;
    public FindMatches? CurrentFindMatches { get; private set; }
    public int? CurrentMatchIndex { get; private set; }
    public nint WindowHandle { get; set; }

    public DocumentSelection? Selection { get; private set; }
    internal bool HasPendingRowRestore => _pendingRowRestore is not null;

    public ReaderControl()
    {
        _rootGrid.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(240) });
        _rootGrid.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(1, GridUnitType.Star) });

        _outlineList.ItemTemplate = (DataTemplate)Microsoft.UI.Xaml.Markup.XamlReader.Load(
            "<DataTemplate xmlns='http://schemas.microsoft.com/winfx/2006/xaml/presentation'><TextBlock Text='{Binding}' TextWrapping='NoWrap' Margin='8,4,8,4' FontSize='14'/></DataTemplate>");
        _outlineList.SelectionChanged += OnOutlineSelectionChanged;
        _outlineList.ItemClick += (_, args) =>
        {
            if (_plan is null || _outlineList.ItemsSource is not IList<string> items)
            {
                return;
            }
            var index = items.IndexOf(args.ClickedItem as string ?? string.Empty);
            if (index >= 0)
            {
                ActivateOutline(index);
            }
        };
        AutomationProperties.SetName(_outlineList, "Document outline");

        _documentList.ChoosingItemContainer += (_, args) => args.ItemContainer ??= new RowItem();
        _documentList.ItemTemplate = (DataTemplate)Microsoft.UI.Xaml.Markup.XamlReader.Load(
            "<DataTemplate xmlns='http://schemas.microsoft.com/winfx/2006/xaml/presentation'><Grid/></DataTemplate>");
        _documentList.ContainerContentChanging += OnContainerContentChanging;
        _documentList.AddHandler(UIElement.PointerPressedEvent, new PointerEventHandler(OnDocumentListPointerPressed), handledEventsToo: true);
        _documentList.AddHandler(UIElement.PointerMovedEvent, new PointerEventHandler(OnDocumentListPointerMoved), handledEventsToo: true);
        _documentList.AddHandler(UIElement.PointerReleasedEvent, new PointerEventHandler(OnDocumentListPointerReleased), handledEventsToo: true);
        _documentList.AddHandler(UIElement.PointerCaptureLostEvent, new PointerEventHandler(OnDocumentListPointerCaptureLost), handledEventsToo: true);
        _documentList.AddHandler(UIElement.PointerWheelChangedEvent, new PointerEventHandler(OnDocumentListPointerWheelChanged), handledEventsToo: true);
        AutomationProperties.SetName(_documentList, "Document content");

        PreviewKeyDown += OnPreviewKeyDown;

        // Weak owners: a timer whose handler captured this control kept every closed window alive.
        _autoScrollTimer = WeakTimer.Create(this, TimeSpan.FromMilliseconds(16), repeating: true,
            static (reader, timer, args) => reader.OnAutoScrollTick(timer, args));
        _positionRestoreTimer = WeakTimer.Create(this, TimeSpan.FromMilliseconds(16), repeating: true,
            static (reader, timer, args) => reader.OnPositionRestoreTick(timer, args));

        Grid.SetColumn(_outlineList, 0);
        Grid.SetColumn(_documentList, 1);

        _rootGrid.Children.Add(_outlineList);
        var documentGrid = new Grid();
        documentGrid.RowDefinitions.Add(new RowDefinition { Height = GridLength.Auto });
        documentGrid.RowDefinitions.Add(new RowDefinition());
        Grid.SetColumn(_documentList, 0);
        Grid.SetRow(_documentList, 1);
        documentGrid.Children.Add(PropertiesView);
        documentGrid.Children.Add(_documentList);
        Grid.SetColumn(documentGrid, 1);
        _rootGrid.Children.Add(documentGrid);
        AutomationProperties.SetName(PropertiesView, "Document properties");

        Content = _rootGrid;
    }

    public int FirstVisibleFragmentIndex()
    {
        var recentScroll = _lastScrolledTimestamp != 0 &&
            (Stopwatch.GetTimestamp() - _lastScrolledTimestamp) * 1000.0 / Stopwatch.Frequency < 1000;
        if (recentScroll)
        {
            if (!_boundRows.Any(r => Math.Abs(r.ItemIndex - _lastScrolledFragmentIndex) <= 1))
            {
                return _lastScrolledFragmentIndex;
            }
        }

        if (_boundRows.Count == 0)
        {
            return Math.Max(0, _lastScrolledFragmentIndex);
        }

        var visibleRows = new VisibleRowSelection(_documentList.ActualHeight);
        foreach (var row in _boundRows)
        {
            if (row.ItemIndex < 0) continue;
            try
            {
                var transform = row.TransformToVisual(_documentList);
                var top = transform.TransformPoint(default).Y;
                var height = row.ActualHeight;
                visibleRows.Consider(row.ItemIndex, top, height);
            }
            catch
            {
            }
        }

        if (visibleRows.FragmentIndex is { } firstVisible)
        {
            return firstVisible;
        }

        // Bound is not laid out: a requested row can still have an estimated position
        // thousands of DIPs offscreen. Do not save an arbitrary cached row meanwhile.
        if (recentScroll) return _lastScrolledFragmentIndex;
        return Math.Max(0, _boundRows.Min(r => r.ItemIndex));
    }

    public void SetTextScale(double scale)
    {
        var clamped = Markdown.Windows.Render.TextScale.Clamped(scale);
        if (clamped == TextScale) return;
        TextScale = clamped;
        if (_plan is null) return;
        foreach (var row in _boundRows)
        {
            if (row.ItemIndex >= 0 && row.ItemIndex < _plan.Fragments.Count)
            {
                row.Bind(row.ItemIndex, _plan.Fragments[row.ItemIndex], OnLinkActivated, ImageCache, TextScale, _plan.Fragments.Count);
                UpdateRowHighlights(row);
                UpdateRowSelection(row);
            }
        }
    }

    public void SetFindMatches(FindMatches? matches, int? currentMatchIndex = null)
    {
        CurrentFindMatches = matches;
        CurrentMatchIndex = currentMatchIndex;
        foreach (var row in _boundRows)
        {
            UpdateRowHighlights(row);
        }
    }

    public void NavigateToMatch(int matchIndex)
    {
        if (CurrentFindMatches is null || matchIndex < 0 || matchIndex >= CurrentFindMatches.Matches.Count)
        {
            return;
        }
        CurrentMatchIndex = matchIndex;
        var match = CurrentFindMatches.Matches[matchIndex];
        ScrollToFragment(match.PrimaryFragmentIndex);
        foreach (var row in _boundRows)
        {
            UpdateRowHighlights(row);
        }
    }

    private void UpdateRowHighlights(RowItem row)
    {
        if (CurrentFindMatches is null || row.ItemIndex < 0)
        {
            row.SetHighlights(null);
            return;
        }

        var fragRanges = CurrentFindMatches.RangesForFragment(row.ItemIndex);
        if (fragRanges.Count == 0)
        {
            row.SetHighlights(null);
            return;
        }

        var list = new List<(int Start, int Length, bool IsCurrent)>(fragRanges.Count);
        foreach (var (mIdx, range) in fragRanges)
        {
            var isCurrent = (CurrentMatchIndex.HasValue && CurrentMatchIndex.Value == mIdx);
            list.Add((range.Start, range.Length, isCurrent));
        }
        row.SetHighlights(list);
    }

    public void SetSelection(DocumentSelection? selection)
    {
        Selection = selection;
        foreach (var row in _boundRows)
        {
            UpdateRowSelection(row);
        }
    }

    public void ClearSelection() => SetSelection(null);

    public void SelectAll()
    {
        if (_plan is null || _plan.Fragments.Count == 0)
        {
            return;
        }

        var lastFrag = _plan.Fragments.Count - 1;
        var lastLen = _plan.Fragments[lastFrag].Text.Length;
        SetSelection(new DocumentSelection(new DocumentPosition(0, 0), new DocumentPosition(lastFrag, lastLen)));
    }

    public (string PlainText, byte[] MarkdownBytes)? CopySelection(CoreDocument? document)
    {
        if (Selection is not { } sel || sel.IsEmpty || _plan is null)
        {
            return null;
        }

        var plain = _plan.TextBetween(sel.Start, sel.End);
        var sourceSpan = _plan.SourceBetween(sel.Start, sel.End, document);
        var markdownBytes = sourceSpan.IsEmpty ? System.Text.Encoding.UTF8.GetBytes(plain) : sourceSpan.ToArray();

        if (!NativeClipboard.TrySet(WindowHandle, plain, markdownBytes))
        {
            return null;
        }

        return (plain, markdownBytes);
    }

    private void UpdateRowSelection(RowItem row)
    {
        if (Selection is not { } sel || sel.IsEmpty || row.ItemIndex < 0 || _plan is null)
        {
            row.SetSelectionRange(null, null);
            return;
        }

        var start = sel.Start;
        var end = sel.End;

        if (row.ItemIndex < start.FragmentIndex || row.ItemIndex > end.FragmentIndex)
        {
            row.SetSelectionRange(null, null);
            return;
        }

        var fragment = _plan.Fragments[row.ItemIndex];
        var textLen = fragment.Text.Length;

        var s = (row.ItemIndex == start.FragmentIndex) ? Math.Clamp(start.CharOffset, 0, textLen) : 0;
        var e = (row.ItemIndex == end.FragmentIndex) ? Math.Clamp(end.CharOffset, 0, textLen) : textLen;

        if (e > s)
        {
            row.SetSelectionRange(s, e - s);
        }
        else
        {
            row.SetSelectionRange(null, null);
        }
    }

    public SavedPosition? SavePosition(CoreDocument? document)
    {
        if (document is null || document.Snapshot is null || _plan is null || _plan.Fragments.Count == 0)
        {
            return null;
        }

        try
        {
            var topRow = ViewportTopRow();
            var topFrag = topRow?.Row.ItemIndex ?? FirstVisibleFragmentIndex();
            var topOffset = _plan.SourceOffsetAt(new DocumentPosition(topFrag, 0), document);
            var topAnchor = document.AnchorAt(topOffset);
            var rowPosition = topRow is { } visible
                ? RowViewportPosition.Create(visible.Top, visible.Row.ActualHeight, _plan.Fragments[topFrag].Text)
                : null;

            if (Selection is { } sel && !sel.IsEmpty)
            {
                var selStartOffset = _plan.SourceOffsetAt(sel.Start, document);
                var selEndOffset = _plan.SourceOffsetAt(sel.End, document);
                var startAnchor = document.AnchorAt(selStartOffset);
                var endAnchor = document.AnchorAt(selEndOffset);
                return new SavedPosition(topAnchor, startAnchor, endAnchor, rowPosition);
            }

            return new SavedPosition(topAnchor, topAnchor, null, rowPosition);
        }
        catch (CoreException)
        {
            return null;
        }
    }

    public void RestorePosition(SavedPosition? saved, CoreDocument? document)
    {
        // A later restore request, including one with a bad anchor, supersedes any
        // deferred adjustment from the previous document state.
        CancelPendingPositionRestore();
        if (saved is null || document?.Snapshot is null || _plan is null || _plan.Fragments.Count == 0)
        {
            return;
        }

        try
        {
            var topRes = document.ResolveAnchor(saved.Top);
            if (topRes.HasValue)
            {
                var topPos = _plan.PositionAtSourceOffset(topRes.Value.SourceOffset, document);
                var restoreOperation = _positionRestoreOperation;
                ScrollToFragmentCore(topPos.FragmentIndex);
                if (topRes.Value.Quality == AnchorQuality.Exact && saved.RowPosition is { RowTopFraction: < 0 } rowPosition)
                {
                    QueueRowViewportRestore(restoreOperation, topPos.FragmentIndex, rowPosition);
                }
            }

            if (saved.SelectionEnd is not null)
            {
                var startRes = document.ResolveAnchor(saved.SelectionStart);
                var endRes = document.ResolveAnchor(saved.SelectionEnd);
                if (startRes.HasValue && endRes.HasValue)
                {
                    var startPos = _plan.PositionAtSourceOffset(startRes.Value.SourceOffset, document);
                    var endPos = _plan.PositionAtSourceOffset(endRes.Value.SourceOffset, document);
                    SetSelection(new DocumentSelection(startPos, endPos));
                }
                else
                {
                    ClearSelection();
                }
            }
            else
            {
                ClearSelection();
            }
        }
        catch (CoreException)
        {
            // Position cannot be restored; keep default position
        }
    }

    public void InstallPlan(RenderPlan plan, ulong generation = 0, SavedPosition? savedPosition = null, CoreDocument? document = null)
    {
        if (generation != 0 && generation == CurrentGeneration && _plan is not null)
        {
            return;
        }

        var restoreIndex = CurrentGeneration > 0 ? FirstVisibleFragmentIndex() : 0;
        Clear();
        _plan = plan;
        PropertiesView.Header = $"Properties ({plan.Properties.Count})";
        PropertiesView.Content = plan.Properties.Count == 0 ? null : new TextBlock
        {
            Text = string.Join("\n", plan.Properties),
            TextWrapping = TextWrapping.Wrap,
            IsTextSelectionEnabled = true,
            Margin = new Thickness(12),
        };
        PropertiesView.Visibility = plan.Properties.Count == 0 ? Visibility.Collapsed : Visibility.Visible;
        CurrentGeneration = generation;

        var titles = new List<string>(plan.Outline.Count);
        foreach (var entry in plan.Outline)
        {
            var indent = new string(' ', Math.Max(0, entry.Level - 1) * 2);
            titles.Add($"{indent}{entry.Title}");
        }
        _outlineList.ItemsSource = titles;

        // Measure the newly installed rows in a visible viewport before restoring
        // an anchor; a collapsed ListView can accept a scroll without realizing it.
        Visibility = Visibility.Visible;
        _documentList.ItemsSource = new IndexList(plan.Fragments.Count);
        _documentList.UpdateLayout();

        _ = EnsureScrollViewer();
        if (savedPosition is not null && document is not null)
        {
            RestorePosition(savedPosition, document);
        }
        else if (restoreIndex > 0 && restoreIndex < plan.Fragments.Count)
        {
            ScrollToFragment(restoreIndex);
        }
    }

    public void Clear()
    {
        CancelPendingPositionRestore();
        PropertiesView.Content = null;
        PropertiesView.Visibility = Visibility.Collapsed;
        _pendingFocusIndex = -1;
        _lastScrolledFragmentIndex = 0;
        _suppressOutlineSelection = true;
        _outlineList.ItemsSource = null;
        _documentList.ItemsSource = null;
        _suppressOutlineSelection = false;

        foreach (var row in _boundRows)
        {
            row.Unbind();
        }
        _boundRows.Clear();
        ImageCache.Clear();

        ClearSelection();
        CurrentFindMatches = null;
        CurrentMatchIndex = null;
        _plan = null;
        CurrentGeneration = 0;
        Visibility = Visibility.Collapsed;
    }

    public void ActivateOutline(int index)
    {
        if (_plan is null || (uint)index >= (uint)_plan.Outline.Count)
        {
            return;
        }

        var fragmentIndex = _plan.Outline[index].Fragment;
        ScrollToFragment(fragmentIndex);
    }

    public bool ActivateFragmentLink()
    {
        if (_plan is null)
        {
            return false;
        }

        foreach (var row in _boundRows)
        {
            if (row.ItemIndex < 0 || row.ItemIndex >= _plan.Fragments.Count)
            {
                continue;
            }

            var fragment = _plan.Fragments[row.ItemIndex];
            foreach (var run in fragment.Runs)
            {
                if (run.Link >= 0 && _plan.TargetFor(row.ItemIndex, run.Link) is { } target && target.Kind == TargetKind.Fragment)
                {
                    OnLinkActivated(row.ItemIndex, run.Link);
                    return true;
                }
            }
        }

        return false;
    }

    public void ScrollToFragment(int fragmentIndex)
    {
        CancelPendingPositionRestore();
        ScrollToFragmentCore(fragmentIndex);
    }

    private void ScrollToFragmentCore(int fragmentIndex)
    {
        if (_plan is null || fragmentIndex < 0 || fragmentIndex >= _plan.Fragments.Count)
        {
            return;
        }

        _lastScrolledFragmentIndex = fragmentIndex;
        _lastScrolledTimestamp = Stopwatch.GetTimestamp();
        _documentList.ScrollIntoView(fragmentIndex, ScrollIntoViewAlignment.Leading);
        _documentList.UpdateLayout();
        if (_documentList.ContainerFromIndex(fragmentIndex) is RowItem row)
        {
            _pendingFocusIndex = -1;
            row.Focus(FocusState.Programmatic);
        }
        else
        {
            _pendingFocusIndex = fragmentIndex;
        }
    }

    private void CancelPendingPositionRestore()
    {
        _positionRestoreOperation++;
        _pendingRowRestore = null;
        _positionRestoreTimer?.Stop();
    }

    private void QueueRowViewportRestore(long operation, int fragmentIndex, RowViewportPosition position)
    {
        // The plan is immutable during this operation. Validate the fingerprint
        // once; timer ticks only need to project the fraction onto the row height.
        if (_plan is null || fragmentIndex < 0 || fragmentIndex >= _plan.Fragments.Count ||
            !position.TryOffset(1, _plan.Fragments[fragmentIndex].Text, out _)) return;
        _pendingRowRestore = new PendingRowRestore(operation, fragmentIndex, position);
        _positionRestoreTimer?.Start();
    }

    private ScrollViewer? EnsureScrollViewer()
    {
        if (_scrollViewer is null && FindScrollViewer(_documentList) is { } viewer)
        {
            _scrollViewer = viewer;
            viewer.DirectManipulationStarted += OnDirectManipulationStarted;
        }
        return _scrollViewer;
    }

    internal void OnDirectManipulationStarted(object? sender, object args) => CancelPendingPositionRestore();

    private void OnPositionRestoreTick(Microsoft.UI.Dispatching.DispatcherQueueTimer sender, object args)
    {
        var pending = _pendingRowRestore;
        if (pending is null || pending.Operation != _positionRestoreOperation || _plan is null ||
            pending.FragmentIndex < 0 || pending.FragmentIndex >= _plan.Fragments.Count ||
            Stopwatch.GetElapsedTime(pending.Started).TotalSeconds >= 3)
        {
            _pendingRowRestore = null;
            _positionRestoreTimer?.Stop();
            return;
        }

        _documentList.UpdateLayout();
        var row = _boundRows.FirstOrDefault(candidate => candidate.ItemIndex == pending.FragmentIndex);
        if (row is not null)
        {
            try
            {
                var top = row.TransformToVisual(_documentList).TransformPoint(default).Y;
                var wantedTop = pending.Position.RowTopFraction * row.ActualHeight;
                _ = EnsureScrollViewer();
                if (double.IsFinite(top) && double.IsFinite(wantedTop) && _scrollViewer is not null &&
                    _scrollViewer.ViewportHeight > 0 && double.IsFinite(row.ActualHeight) && row.ActualHeight > 0)
                {
                    // ScrollIntoView is asynchronous. Require an intersecting target
                    // and stable native geometry across timer ticks, with a real scroll
                    // extent. Near the document end, leading alignment may be impossible.
                    var stable = Math.Abs(top - pending.PreviousTop) <= 0.5 &&
                        Math.Abs(row.ActualHeight - pending.PreviousHeight) <= 0.5 &&
                        Math.Abs(_scrollViewer.ScrollableHeight - pending.PreviousExtent) <= 0.5;
                    pending.PreviousTop = top;
                    pending.PreviousHeight = row.ActualHeight;
                    pending.PreviousExtent = _scrollViewer.ScrollableHeight;
                    if (stable && Math.Abs(top - wantedTop) <= 1)
                    {
                        CancelPendingPositionRestore();
                    }
                    else if (stable && top < _scrollViewer.ViewportHeight && top + row.ActualHeight > 0 &&
                        _scrollViewer.ScrollableHeight > 0)
                    {
                        var target = Math.Clamp(_scrollViewer.VerticalOffset + top - wantedTop, 0, _scrollViewer.ScrollableHeight);
                        if (Math.Abs(target - _scrollViewer.VerticalOffset) <= 0.5)
                            CancelPendingPositionRestore(); // requested fraction is beyond the document end
                        else
                            _ = _scrollViewer.ChangeView(null, target, null, disableAnimation: true);
                    }
                }
            }
            catch (ArgumentException)
            {
                // The virtualized row detached while layout was settling; wait for a frame.
            }
            catch (InvalidOperationException)
            {
                // The virtualized row detached while layout was settling; wait for a frame.
            }
        }
    }

    private (RowItem Row, double Top)? ViewportTopRow()
    {
        if (_documentList.ActualHeight <= 0)
        {
            return null;
        }
        var recentScroll = _lastScrolledTimestamp != 0 &&
            (Stopwatch.GetTimestamp() - _lastScrolledTimestamp) * 1000.0 / Stopwatch.Frequency < 1000;
        if (recentScroll && !_boundRows.Any(row => Math.Abs(row.ItemIndex - _lastScrolledFragmentIndex) <= 1))
        {
            // A virtualized ListView can retain an old row while a requested distant
            // row still has only an estimated offset. FirstVisibleFragmentIndex carries
            // the requested fragment until the real target exists.
            return null;
        }
        foreach (var row in _boundRows.OrderBy(candidate => candidate.ItemIndex))
        {
            if (row.ItemIndex < 0 || row.ActualHeight <= 0) continue;
            try
            {
                var top = row.TransformToVisual(_documentList).TransformPoint(default).Y;
                if (double.IsFinite(top) && top <= 0 && top + row.ActualHeight > 0)
                {
                    return (row, top);
                }
            }
            catch (ArgumentException)
            {
            }
            catch (InvalidOperationException)
            {
            }
        }
        return null;
    }

    /// <summary>
    /// Returns measurement-only evidence that a fragment's actual row is both bound
    /// with its expected text and intersects the ListView's scrolling viewport, plus
    /// the range of fragments whose text geometrically intersects the viewport.
    /// This deliberately does not use FirstVisibleFragmentIndex because that method
    /// retains a recent-navigation fallback for position restoration.
    /// </summary>
    public MeasurementViewportEvidence MeasurementViewportEvidence(int fragmentIndex)
    {
        // SetPlan can run before the ListView template exists on first launch, leaving
        // _scrollViewer unset; look it up locally so the probe does not alter reader state.
        var scrollViewer = _scrollViewer ?? FindScrollViewer(_documentList);
        var visibleFirst = -1;
        var visibleLast = -1;
        foreach (var candidate in _boundRows)
        {
            if (candidate.ItemIndex < 0 || !TextIntersectsViewport(candidate, scrollViewer)) continue;
            visibleFirst = visibleFirst < 0 ? candidate.ItemIndex : Math.Min(visibleFirst, candidate.ItemIndex);
            visibleLast = Math.Max(visibleLast, candidate.ItemIndex);
        }

        if (_plan is null || fragmentIndex < 0 || fragmentIndex >= _plan.Fragments.Count)
        {
            return new MeasurementViewportEvidence(fragmentIndex, 0, 0, false, false, false, visibleFirst, visibleLast);
        }

        var expected = _plan.Fragments[fragmentIndex].Text;
        var row = _boundRows.FirstOrDefault(candidate => candidate.ItemIndex == fragmentIndex);
        if (row is null)
        {
            return new MeasurementViewportEvidence(fragmentIndex, expected.Length, 0, false, false, false, visibleFirst, visibleLast);
        }

        var textMatches = string.Equals(row.ShownText, expected, StringComparison.Ordinal) && row.RenderedTextMatches(expected);
        return new MeasurementViewportEvidence(
            fragmentIndex,
            expected.Length,
            row.ShownText.Length,
            textMatches,
            TextIntersectsViewport(row, scrollViewer),
            true,
            visibleFirst,
            visibleLast);
    }

    private static bool TextIntersectsViewport(RowItem row, ScrollViewer? scrollViewer)
    {
        if (scrollViewer is null || scrollViewer.ViewportWidth <= 0 || scrollViewer.ViewportHeight <= 0 ||
            row.ActualWidth <= 0 || row.ActualHeight <= 0 || row.TextBlock.Visibility != Visibility.Visible ||
            row.TextBlock.ActualWidth <= 0 || row.TextBlock.ActualHeight <= 0)
        {
            return false;
        }

        try
        {
            var topLeft = row.TextBlock.TransformToVisual(scrollViewer).TransformPoint(default);
            var rowBounds = new Rect(topLeft.X, topLeft.Y, row.TextBlock.ActualWidth, row.TextBlock.ActualHeight);
            var viewport = new Rect(0, 0, scrollViewer.ViewportWidth, scrollViewer.ViewportHeight);
            rowBounds.Intersect(viewport);
            return !rowBounds.IsEmpty && rowBounds.Width > 0 && rowBounds.Height > 0;
        }
        catch (Exception)
        {
            // A changing visual tree is not valid viewport evidence.
            return false;
        }
    }

    private void OnOutlineSelectionChanged(object sender, SelectionChangedEventArgs e)
    {
        if (_suppressOutlineSelection || _outlineList.SelectedIndex < 0 || _plan is null)
        {
            return;
        }

        ActivateOutline(_outlineList.SelectedIndex);
    }

    private void OnContainerContentChanging(ListViewBase sender, ContainerContentChangingEventArgs args)
    {
        var row = (RowItem)args.ItemContainer;
        if (args.InRecycleQueue)
        {
            if (Program.WindowMeasureMode?.StartsWith("scroll-", StringComparison.Ordinal) == true) MeasurementRowsUnbound++;
            _boundRows.Remove(row);
            row.Unbind();
        }
        else
        {
            row.Attach();
            if (_plan is not null && args.ItemIndex >= 0 && args.ItemIndex < _plan.Fragments.Count)
            {
                row.Bind(args.ItemIndex, _plan.Fragments[args.ItemIndex], OnLinkActivated, ImageCache, TextScale, _plan.Fragments.Count);
                UpdateRowHighlights(row);
                UpdateRowSelection(row);
                _boundRows.Add(row);
                if (Program.WindowMeasureMode?.StartsWith("scroll-", StringComparison.Ordinal) == true) MeasurementRowsBound++;
                if (args.ItemIndex == _pendingFocusIndex)
                {
                    _pendingFocusIndex = -1;
                    row.Focus(FocusState.Programmatic);
                }
            }
        }
        args.Handled = true;
    }

    private void OnLinkActivated(int fragmentIndex, int linkIndex)
    {
        if (_plan is null)
        {
            return;
        }

        var target = _plan.TargetFor(fragmentIndex, linkIndex);
        if (target is null)
        {
            return;
        }

        switch (target.Value.Kind)
        {
            case TargetKind.Fragment:
                ScrollToFragment(target.Value.Fragment);
                break;

            case TargetKind.External:
                if (!string.IsNullOrEmpty(target.Value.Uri) && Uri.TryCreate(target.Value.Uri, UriKind.Absolute, out var uri))
                {
                    if (ExternalUriLauncher is not null)
                    {
                        _ = ExternalUriLauncher(uri);
                    }
                    else
                    {
                        _ = Launcher.LaunchUriAsync(uri);
                    }
                }
                break;

            case TargetKind.Relative:
                if (target.Value.Uri is { } path) RelativeLinkActivated?.Invoke(path, target.Value.Anchor);
                break;

            case TargetKind.Inert:
            default:
                break;
        }
    }

    public DocumentPosition? HitTest(Point point)
    {
        if (_plan is null || _plan.Fragments.Count == 0 || _boundRows.Count == 0)
        {
            return null;
        }

        RowItem? best = null;
        var bestDistance = double.MaxValue;

        foreach (var row in _boundRows)
        {
            if (row.ItemIndex < 0 || row.ActualHeight <= 0)
            {
                continue;
            }

            var transform = row.TransformToVisual(_documentList);
            var top = transform.TransformPoint(default).Y;
            var height = row.ActualHeight;

            double distance;
            if (point.Y < top)
            {
                distance = top - point.Y;
            }
            else if (point.Y > top + height)
            {
                distance = point.Y - top - height;
            }
            else
            {
                distance = 0;
            }

            if (distance < bestDistance)
            {
                best = row;
                bestDistance = distance;
                if (distance == 0)
                {
                    break;
                }
            }
        }

        if (best is null)
        {
            return null;
        }

        var localPoint = _documentList.TransformToVisual(best.TextBlock).TransformPoint(point);
        return PositionInRow(best, localPoint);
    }

    public DocumentPosition PositionInRow(RowItem row, Point local)
    {
        if (_plan is null || row.ItemIndex < 0 || row.ItemIndex >= _plan.Fragments.Count)
        {
            return default;
        }

        var fragment = _plan.Fragments[row.ItemIndex];
        var text = fragment.Text;
        if (text.Length == 0)
        {
            return new DocumentPosition(row.ItemIndex, 0);
        }

        if (local.Y < 0)
        {
            return new DocumentPosition(row.ItemIndex, 0);
        }
        if (local.Y >= row.TextBlock.ActualHeight)
        {
            return new DocumentPosition(row.ItemIndex, text.Length);
        }

        var x = Math.Clamp(local.X, 0, Math.Max(0, row.TextBlock.ActualWidth - 1));
        var pointer = row.TextBlock.GetPositionFromPoint(new Point(x, local.Y));
        var charOffset = pointer is not null ? Math.Clamp(pointer.Offset, 0, text.Length) : 0;

        // Ensure we do not split a surrogate pair
        if (charOffset > 0 && charOffset < text.Length && char.IsLowSurrogate(text[charOffset]))
        {
            charOffset--;
        }

        return new DocumentPosition(row.ItemIndex, charOffset);
    }

    private void OnDocumentListPointerPressed(object sender, PointerRoutedEventArgs e)
    {
        // A direct reading gesture supersedes a deferred restoration adjustment.
        CancelPendingPositionRestore();
        var point = e.GetCurrentPoint(_documentList);
        if (!point.Properties.IsLeftButtonPressed || _plan is null || _plan.Fragments.Count == 0)
        {
            return;
        }

        var hit = HitTest(point.Position);
        if (hit is null)
        {
            return;
        }

        var shift = (InputKeyboardSource.GetKeyStateForCurrentThread(VirtualKey.Shift) & CoreVirtualKeyStates.Down) != 0;
        if (shift && Selection is { } sel)
        {
            _dragAnchor = sel.Anchor;
            SetSelection(new DocumentSelection(sel.Anchor, hit.Value));
        }
        else
        {
            _dragAnchor = hit.Value;
            SetSelection(null);
        }

        _isDragging = true;
        _lastPointerPosition = point.Position;
        _ = _documentList.CapturePointer(e.Pointer);

        if (_documentList.ContainerFromIndex(hit.Value.FragmentIndex) is RowItem row)
        {
            _ = row.Focus(FocusState.Pointer);
        }
    }

    private void OnDocumentListPointerWheelChanged(object sender, PointerRoutedEventArgs e)
    {
        if (Program.WindowMeasureMode?.StartsWith("scroll-", StringComparison.Ordinal) == true) MeasurementWheelEvents++;
        // A wheel gesture is a user navigation action even when no row receives focus.
        CancelPendingPositionRestore();
    }

    private void OnDocumentListPointerMoved(object sender, PointerRoutedEventArgs e)
    {
        if (!_isDragging || _dragAnchor is null)
        {
            return;
        }

        _lastPointerPosition = e.GetCurrentPoint(_documentList).Position;
        UpdateDrag();

        if (_lastPointerPosition.Y < 0 || _lastPointerPosition.Y > _documentList.ActualHeight)
        {
            _autoScrollTimer?.Start();
        }
        else
        {
            _autoScrollTimer?.Stop();
        }
    }

    private void OnDocumentListPointerReleased(object sender, PointerRoutedEventArgs e)
    {
        if (!_isDragging)
        {
            return;
        }

        _documentList.ReleasePointerCapture(e.Pointer);
        _isDragging = false;
        _autoScrollTimer?.Stop();
    }

    private void OnDocumentListPointerCaptureLost(object sender, PointerRoutedEventArgs e)
    {
        _isDragging = false;
        _autoScrollTimer?.Stop();
    }

    private void UpdateDrag()
    {
        if (_dragAnchor is not { } anchor || _plan is null)
        {
            return;
        }

        var clamped = new Point(
            _lastPointerPosition.X,
            Math.Clamp(_lastPointerPosition.Y, 0, Math.Max(0, _documentList.ActualHeight - 1)));

        if (HitTest(clamped) is not { } hit)
        {
            return;
        }

        SetSelection(new DocumentSelection(anchor, hit));
    }

    private void OnAutoScrollTick(Microsoft.UI.Dispatching.DispatcherQueueTimer sender, object args)
    {
        if (!_isDragging || _scrollViewer is null)
        {
            _autoScrollTimer?.Stop();
            return;
        }

        var delta = _lastPointerPosition.Y < 0
            ? _lastPointerPosition.Y
            : _lastPointerPosition.Y - _documentList.ActualHeight;

        var step = Math.Clamp(delta, -60, 60);
        var targetOffset = Math.Clamp(_scrollViewer.VerticalOffset + step, 0, _scrollViewer.ScrollableHeight);
        _ = _scrollViewer.ChangeView(null, targetOffset, null, disableAnimation: true);
        _documentList.UpdateLayout();
        UpdateDrag();
    }

    private void OnPreviewKeyDown(object sender, KeyRoutedEventArgs e)
    {
        // Keyboard navigation and scrolling must not be overwritten by a queued restore.
        CancelPendingPositionRestore();
        var shift = (InputKeyboardSource.GetKeyStateForCurrentThread(VirtualKey.Shift) & CoreVirtualKeyStates.Down) != 0;
        var ctrl = (InputKeyboardSource.GetKeyStateForCurrentThread(VirtualKey.Control) & CoreVirtualKeyStates.Down) != 0;

        if (shift)
        {
            if (e.Key == VirtualKey.Home)
            {
                if (ctrl)
                {
                    ExtendSelectionToEdge(toEnd: false);
                }
                else
                {
                    ExtendSelectionToFragmentEdge(toEnd: false);
                }
                e.Handled = true;
            }
            else if (e.Key == VirtualKey.End)
            {
                if (ctrl)
                {
                    ExtendSelectionToEdge(toEnd: true);
                }
                else
                {
                    ExtendSelectionToFragmentEdge(toEnd: true);
                }
                e.Handled = true;
            }
            else if (e.Key == VirtualKey.Left)
            {
                ExtendSelectionByChar(backwards: true);
                e.Handled = true;
            }
            else if (e.Key == VirtualKey.Right)
            {
                ExtendSelectionByChar(backwards: false);
                e.Handled = true;
            }
            else if (e.Key == VirtualKey.Up)
            {
                ExtendSelectionByFragment(delta: -1);
                e.Handled = true;
            }
            else if (e.Key == VirtualKey.Down)
            {
                ExtendSelectionByFragment(delta: 1);
                e.Handled = true;
            }
        }
    }

    public void ExtendSelectionByChar(bool backwards)
    {
        if (_plan is null || _plan.Fragments.Count == 0) return;
        var anchor = Selection?.Anchor ?? CurrentCaretPosition();
        var active = Selection?.Active ?? anchor;

        var frag = active.FragmentIndex;
        var offset = active.CharOffset;
        var text = _plan.Fragments[frag].Text;

        if (backwards)
        {
            if (offset > 0)
            {
                var step = (offset >= 2 && char.IsLowSurrogate(text[offset - 1]) && char.IsHighSurrogate(text[offset - 2])) ? 2 : 1;
                active = new DocumentPosition(frag, offset - step);
            }
            else if (frag > 0)
            {
                var prevText = _plan.Fragments[frag - 1].Text;
                active = new DocumentPosition(frag - 1, prevText.Length);
            }
        }
        else
        {
            if (offset < text.Length)
            {
                var step = (offset + 1 < text.Length && char.IsHighSurrogate(text[offset]) && char.IsLowSurrogate(text[offset + 1])) ? 2 : 1;
                active = new DocumentPosition(frag, offset + step);
            }
            else if (frag + 1 < _plan.Fragments.Count)
            {
                active = new DocumentPosition(frag + 1, 0);
            }
        }

        SetSelection(new DocumentSelection(anchor, active));
        ScrollToFragment(active.FragmentIndex);
    }

    public void ExtendSelectionByFragment(int delta)
    {
        if (_plan is null || _plan.Fragments.Count == 0) return;
        var anchor = Selection?.Anchor ?? CurrentCaretPosition();
        var active = Selection?.Active ?? anchor;

        var targetFrag = Math.Clamp(active.FragmentIndex + delta, 0, _plan.Fragments.Count - 1);
        var targetText = _plan.Fragments[targetFrag].Text;
        var targetOffset = Math.Min(active.CharOffset, targetText.Length);
        if (targetOffset > 0 && targetOffset < targetText.Length && char.IsLowSurrogate(targetText[targetOffset]))
        {
            targetOffset--;
        }

        active = new DocumentPosition(targetFrag, targetOffset);
        SetSelection(new DocumentSelection(anchor, active));
        ScrollToFragment(targetFrag);
    }

    public void ExtendSelectionToFragmentEdge(bool toEnd)
    {
        if (_plan is null || _plan.Fragments.Count == 0) return;
        var anchor = Selection?.Anchor ?? CurrentCaretPosition();
        var active = Selection?.Active ?? anchor;
        var frag = Math.Clamp(active.FragmentIndex, 0, _plan.Fragments.Count - 1);
        var offset = toEnd ? _plan.Fragments[frag].Text.Length : 0;
        SetSelection(new DocumentSelection(anchor, new DocumentPosition(frag, offset)));
    }

    public void ExtendSelectionToEdge(bool toEnd)
    {
        if (_plan is null || _plan.Fragments.Count == 0) return;
        var anchor = Selection?.Anchor ?? CurrentCaretPosition();
        DocumentPosition active;
        if (toEnd)
        {
            var lastFrag = _plan.Fragments.Count - 1;
            active = new DocumentPosition(lastFrag, _plan.Fragments[lastFrag].Text.Length);
        }
        else
        {
            active = new DocumentPosition(0, 0);
        }

        SetSelection(new DocumentSelection(anchor, active));
        ScrollToFragment(active.FragmentIndex);
    }

    private DocumentPosition CurrentCaretPosition()
    {
        var focused = Microsoft.UI.Xaml.Input.FocusManager.GetFocusedElement(XamlRoot) as RowItem;
        var idx = focused?.ItemIndex ?? FirstVisibleFragmentIndex();
        idx = Math.Clamp(idx, 0, Math.Max(0, (_plan?.Fragments.Count ?? 1) - 1));
        return new DocumentPosition(idx, 0);
    }

    private static ScrollViewer? FindScrollViewer(DependencyObject node)
    {
        for (var i = 0; i < Microsoft.UI.Xaml.Media.VisualTreeHelper.GetChildrenCount(node); i++)
        {
            var child = Microsoft.UI.Xaml.Media.VisualTreeHelper.GetChild(node, i);
            if (RowItem.TryAs<ScrollViewer>(child) is { } viewer)
            {
                return viewer;
            }
            if (FindScrollViewer(child) is { } found)
            {
                return found;
            }
        }
        return null;
    }
}

/// <summary>Stable, content-free state emitted by a measurement probe.</summary>
public readonly record struct MeasurementViewportEvidence(
    int TargetIndex,
    int ExpectedTextCharacters,
    int ObservedTextCharacters,
    bool TextMatches,
    bool IntersectsViewport,
    bool RowBound,
    int VisibleFirstIndex,
    int VisibleLastIndex)
{
    public bool IsCorrectlyVisible => RowBound && TextMatches && IntersectsViewport &&
        VisibleFirstIndex <= TargetIndex && TargetIndex <= VisibleLastIndex;
}
