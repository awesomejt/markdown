using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Text.Json.Nodes;
using Markdown.Windows.Render;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Input;

namespace Markdown.Windows;

public static partial class Measurement
{
    // x64 INPUT union. This host targets win-x64 only.
    [StructLayout(LayoutKind.Explicit, Size = 40)]
    private struct PacingInput
    {
        [FieldOffset(0)] public uint Type;
        [FieldOffset(8)] public ushort Key;
        [FieldOffset(8)] public int MouseX;
        [FieldOffset(12)] public uint KeyFlags;
        [FieldOffset(12)] public int MouseY;
        [FieldOffset(16)] public int WheelDelta;
        [FieldOffset(20)] public uint MouseFlags;
    }

    // dwmapi.h uses pack(1). Only composition-wide fields are meaningful with HWND=NULL.
    // Packed native size is 292 bytes (320 would be the unpacked x64 size).
    // Retain unused fields as reserved storage.
    [StructLayout(LayoutKind.Explicit, Size = 292)]
    private struct PacingDwm
    {
        [FieldOffset(0)] public uint Size;
        [FieldOffset(4)] public uint RefreshNumerator;
        [FieldOffset(8)] public uint RefreshDenominator;
        [FieldOffset(36)] public ulong Refresh;
        [FieldOffset(56)] public ulong Frame;
    }

    [LibraryImport("user32.dll")]
    private static partial uint SendInput(uint count, in PacingInput input, int size);
    [LibraryImport("user32.dll")]
    private static partial nint GetForegroundWindow();
    [LibraryImport("user32.dll")]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static partial bool SetForegroundWindow(nint window);
    [LibraryImport("user32.dll")]
    private static partial uint GetWindowThreadProcessId(nint window, out uint process);
    [LibraryImport("kernel32.dll")]
    private static partial uint GetCurrentThreadId();
    [LibraryImport("user32.dll")]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static partial bool AttachThreadInput(uint from, uint to, [MarshalAs(UnmanagedType.Bool)] bool attach);
    [LibraryImport("user32.dll")]
    private static partial int GetSystemMetrics(int index);
    [LibraryImport("user32.dll")]
    private static partial nint WindowFromPoint(PacingPoint point);
    [LibraryImport("user32.dll")]
    private static partial nint GetAncestor(nint window, uint flags);
    [LibraryImport("user32.dll")]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static partial bool GetCursorPos(out PacingPoint point);
    [LibraryImport("user32.dll")]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static partial bool ClientToScreen(nint window, ref PacingPoint point);
    [StructLayout(LayoutKind.Sequential)]
    private struct PacingPoint { public int X; public int Y; }
    [LibraryImport("dwmapi.dll")]
    private static partial int DwmGetCompositionTimingInfo(nint window, ref PacingDwm timing);

    private static void SendPacingInput(bool wheel)
    {
        var input = wheel
            ? new PacingInput { WheelDelta = -15, MouseFlags = 0x0800 }
            : new PacingInput { Type = 1, Key = 0x22 }; // VK_NEXT
        if (SendInput(1, in input, 40) != 1) throw new InvalidOperationException("Scroll SendInput failed");
        if (!wheel)
        {
            input.KeyFlags = 2; // KEYEVENTF_KEYUP
            if (SendInput(1, in input, 40) != 1) throw new InvalidOperationException("Scroll key release failed");
        }
    }

    private static void MovePacingPointer(PacingPoint point)
    {
        // SetCursorPos alone can update cursor coordinates without refreshing the
        // new XAML window's input hit target. Send a real absolute MOVE through
        // the input stream, normalized over the entire multi-monitor desktop.
        var left = GetSystemMetrics(76); // SM_XVIRTUALSCREEN
        var top = GetSystemMetrics(77);
        var width = GetSystemMetrics(78);
        var height = GetSystemMetrics(79);
        if (width <= 1 || height <= 1 || point.X < left || point.X >= (long)left + width ||
            point.Y < top || point.Y >= (long)top + height)
            throw new InvalidOperationException("Scroll input point is outside the active desktop");
        var input = new PacingInput
        {
            MouseX = (int)Math.Round((point.X - (double)left) * 65535 / (width - 1)),
            MouseY = (int)Math.Round((point.Y - (double)top) * 65535 / (height - 1)),
            MouseFlags = 0x8000 | 0x4000 | 0x0001, // ABSOLUTE | VIRTUALDESK | MOVE
        };
        if (SendInput(1, in input, 40) != 1)
            throw new InvalidOperationException("Scroll pointer MOVE injection failed");
    }

    private static async Task<JsonObject> ScrollPacingAsync(ReaderControl reader, string mode)
    {
        var wheel = mode == "scroll-wheel";
        var stalled = mode == "scroll-stalled";
        var viewer = reader.MeasurementScroller;
        const double distance = 6000;
        if (viewer.ScrollableHeight - viewer.VerticalOffset < distance * 2)
            throw new InvalidOperationException("Scroll probe needs more document extent");
        // The launching terminal may own foreground input. Temporarily join that queue
        // for activation, then detach before recording or injecting any scroll input.
        var foregroundThread = GetWindowThreadProcessId(GetForegroundWindow(), out _);
        var currentThread = GetCurrentThreadId();
        var attached = foregroundThread != currentThread && AttachThreadInput(currentThread, foregroundThread, true);
        try { _ = SetForegroundWindow(reader.WindowHandle); }
        finally { if (attached) _ = AttachThreadInput(currentThread, foregroundThread, false); }
        if (!reader.DocumentList.Focus(FocusState.Programmatic))
            throw new InvalidOperationException("Cannot focus document for scroll input");
        var center = viewer.TransformToVisual(null).TransformPoint(
            new global::Windows.Foundation.Point(viewer.ActualWidth / 2, viewer.ActualHeight / 2));
        var scale = reader.XamlRoot.RasterizationScale;
        var point = new PacingPoint { X = (int)(center.X * scale), Y = (int)(center.Y * scale) };
        if (!ClientToScreen(reader.WindowHandle, ref point))
            throw new InvalidOperationException("Cannot position pointer over scroll viewport");
        await Task.Delay(300);
        // Prove that this document receives native pointer input before sampling;
        // cursor coordinates and foreground ownership alone do not prove routing.
        var pointerArrived = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        PointerEventHandler moved = (_, args) =>
        {
            var local = args.GetCurrentPoint(viewer).Position;
            if (local.X >= 0 && local.Y >= 0 && local.X < viewer.ViewportWidth && local.Y < viewer.ViewportHeight)
                pointerArrived.TrySetResult();
        };
        reader.DocumentList.AddHandler(UIElement.PointerMovedEvent, moved, handledEventsToo: true);
        try
        {
            MovePacingPointer(new PacingPoint { X = point.X + 5, Y = point.Y });
            await Task.Delay(50);
            MovePacingPointer(point);
            await pointerArrived.Task.WaitAsync(TimeSpan.FromSeconds(2));
            await Task.Delay(50);
        }
        finally { reader.DocumentList.RemoveHandler(UIElement.PointerMovedEvent, moved); }
        if (GetForegroundWindow() != reader.WindowHandle)
            throw new InvalidOperationException("Scroll window is not foreground");
        if (GetAncestor(WindowFromPoint(point), 2) != reader.WindowHandle) // GA_ROOT
            throw new InvalidOperationException("Scroll input point does not hit the probe window");
        var startEvidence = reader.MeasurementViewportEvidence(0);
        var start = viewer.VerticalOffset;
        var bound = reader.MeasurementRowsBound;
        var unbound = reader.MeasurementRowsUnbound;
        var received = reader.MeasurementWheelEvents;
        var peak = reader.BoundRows.Count;
        var offsets = new List<double>();
        var intervals = new List<double>();
        var firstFrame = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        long previous = 0;
        EventHandler<object> rendering = (_, _) =>
        {
            var now = Qpc();
            if (previous != 0) intervals.Add(QpcToMs(previous, now));
            previous = now;
            offsets.Add(viewer.VerticalOffset);
            peak = Math.Max(peak, reader.BoundRows.Count);
            firstFrame.TrySetResult();
        };
        var beforeDwm = new PacingDwm { Size = (uint)Marshal.SizeOf<PacingDwm>() };
        var beforeHr = DwmGetCompositionTimingInfo(0, ref beforeDwm);
        CheckDwmLayout(beforeHr);
        var clock = Stopwatch.StartNew();
        var events = 0;
        Microsoft.UI.Xaml.Media.CompositionTarget.Rendering += rendering;
        try
        {
            await firstFrame.Task.WaitAsync(TimeSpan.FromSeconds(2));
            while (offsets[^1] - start < distance)
            {
                if (GetForegroundWindow() != reader.WindowHandle)
                    throw new InvalidOperationException("Scroll probe lost foreground window");
                if (clock.ElapsedMilliseconds > (stalled ? 1200 : 20000))
                    throw new TimeoutException($"Scroll probe stalled before reaching fixed distance (offset={viewer.VerticalOffset}, start={start}, sampled={offsets[^1]}, events={events}, received={reader.MeasurementWheelEvents}, wheel={wheel}, pointer={point.X},{point.Y})");
                if (!GetCursorPos(out var actualPoint) || Math.Abs(actualPoint.X - point.X) > 2 || Math.Abs(actualPoint.Y - point.Y) > 2)
                    throw new InvalidOperationException($"Scroll probe pointer moved outside its input position (expected={point.X},{point.Y}, actual={actualPoint.X},{actualPoint.Y})");
                if (!stalled && viewer.VerticalOffset - start < distance) { SendPacingInput(wheel); events++; }
                await Task.Delay(wheel ? 16 : 200);
            }
        }
        finally { Microsoft.UI.Xaml.Media.CompositionTarget.Rendering -= rendering; }
        var elapsed = clock.Elapsed.TotalMilliseconds;
        var end = offsets[^1];
        var afterDwm = new PacingDwm { Size = (uint)Marshal.SizeOf<PacingDwm>() };
        var afterHr = DwmGetCompositionTimingInfo(0, ref afterDwm);
        CheckDwmLayout(afterHr);
        // Verify actual bound text after input/animation settles, outside the sampled interval.
        await Task.Delay(400);
        await PresentedFrameAsync();
        var range = reader.MeasurementViewportEvidence(-1);
        var final = reader.MeasurementViewportEvidence(range.VisibleFirstIndex);
        ThrowIfNotCorrectlyVisible(final, "scroll final viewport");
        if (end - start < distance || final.VisibleFirstIndex <= startEvidence.VisibleFirstIndex || intervals.Count < 2)
            throw new InvalidOperationException("Scroll probe did not verify movement and rendering");
        var dwm = new JsonObject
        {
            ["available"] = beforeHr == 0 && afterHr == 0,
            ["hresult"] = beforeHr != 0 ? beforeHr : afterHr,
            ["scope"] = "desktop composition counters; not per-window presentation or dropped frames"
        };
        if (beforeHr == 0 && afterHr == 0)
        {
            if (afterDwm.Frame < beforeDwm.Frame || afterDwm.Refresh < beforeDwm.Refresh)
                throw new InvalidOperationException("DWM composition counters reset during scroll measurement");
            dwm["refresh_hz"] = afterDwm.RefreshDenominator == 0 ? 0 : (double)afterDwm.RefreshNumerator / afterDwm.RefreshDenominator;
            dwm["composed_frames"] = afterDwm.Frame - beforeDwm.Frame;
            dwm["refreshes"] = afterDwm.Refresh - beforeDwm.Refresh;
        }
        return new JsonObject
        {
            ["input_kind"] = wheel ? "wheel" : "page",
            ["target_distance_dip"] = distance,
            ["start_offset_dip"] = start,
            ["end_offset_dip"] = end,
            ["elapsed_ms"] = elapsed,
            ["input_events"] = events,
            ["received_input_events"] = wheel ? JsonValue.Create(reader.MeasurementWheelEvents - received) : null,
            ["rendering_intervals_ms"] = new JsonArray(intervals.Select(v => (JsonNode)JsonValue.Create(v)!).ToArray()),
            ["offset_samples_dip"] = new JsonArray(offsets.Select(v => (JsonNode)JsonValue.Create(v)!).ToArray()),
            ["first_visible_start"] = startEvidence.VisibleFirstIndex,
            ["first_visible_end"] = final.VisibleFirstIndex,
            ["final_viewport_verified"] = final.IsCorrectlyVisible,
            ["realized_peak"] = peak,
            ["rows_bound"] = reader.MeasurementRowsBound - bound,
            ["rows_unbound"] = reader.MeasurementRowsUnbound - unbound,
            ["dwm"] = dwm,
        };
    }

    private static void CheckDwmLayout(int result)
    {
        // MILERR_MISMATCHED_SIZE / E_INVALIDARG indicate a bad ABI/cbSize, not
        // unavailable composition statistics. Never silently publish those as optional evidence.
        if (result == unchecked((int)0x88980090) || result == unchecked((int)0x80070057))
            throw new InvalidOperationException($"Invalid DWM timing ABI (HRESULT 0x{result:X8})");
    }
}
