#!/usr/bin/env python3
"""Measure the Windows Native AOT app on generated performance profiles (WIN-001G).

D-012 launch to presented content, repeated-load memory, and interaction timings
from the app's own `--measure` modes. Rows hold counts, times, and memory only.
Build the app first (apps/windows/tools/check.py) and generate the performance fixtures
(tools/generate_performance_fixtures.py).
"""
import argparse
import ctypes
import uuid
import json
import math
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile

REPO_ROOT = Path(__file__).resolve().parents[3]
PROFILES = ["prose-1mib", "prose-5mib", "long-lines-1mib"]

# D-016 initial targets, in milliseconds.
WARM_LAUNCH, COLD_LAUNCH, JUMP = 400, 700, 150

STARTUP_MARKS = (
    "main", "core_validation_started", "core_validated", "com_initialized",
    "application_start_callback", "app_constructed", "on_launched",
    "window_construction_started", "window_activated",
)
LOAD_MARKS = (
    "open_requested", "read_started", "read_finished", "parse_submitted", "core_callback",
    "plan_started", "plan_finished", "install_started", "install_finished",
)
# Causal chains per probe. `window-launch-trace` opens from root Loaded (WIN-003A).
# `external-launch-trace` takes the production external-input path, which starts
# loading after core validation, alongside application and window startup; only
# plan installation needs the window (WIN-003D).
TRACE_ORDERS = {
    "window-launch-trace": (STARTUP_MARKS + ("root_loaded",) + LOAD_MARKS,),
    "external-launch-trace": (
        STARTUP_MARKS,
        ("core_validated",) + LOAD_MARKS,
        ("window_activated", "install_started"),
    ),
    # A restored session opens from OnLaunched, after the first window is activated (WIN-003K).
    "restore-launch-trace": (STARTUP_MARKS, ("window_activated",) + LOAD_MARKS),
}
# Observed once between window activation and the presented frame, in any order
# relative to the load chain.
FRAME_MARKS = ("on_launched_returned", "root_size_changed", "first_rendering", "root_loaded")
TRACE_MARKS = STARTUP_MARKS + LOAD_MARKS + FRAME_MARKS
# UI-thread CPU intervals reported alongside elapsed time (WIN-003D).
UI_CPU_INTERVALS = (
    ("main", "com_initialized"),
    ("application_start_callback", "app_constructed"),
    ("window_construction_started", "window_activated"),
    ("window_activated", "on_launched_returned"),
    ("on_launched_returned", "root_loaded"),
)


def trace_offsets(row: dict, before: int, mode: str = "window-launch-trace") -> dict[str, float]:
    """Reject incomplete/out-of-order probes instead of publishing partial timings."""
    trace = row.get("trace", {})
    marks = trace.get("marks_qpc", {})
    missing = [name for name in TRACE_MARKS if name not in marks]
    if missing:
        raise ValueError(f"launch trace missing marks: {missing}")
    hits = trace.get("mark_hits", {})
    invalid_hits = [name for name in TRACE_MARKS if hits.get(name) != 1]
    if invalid_hits:
        raise ValueError(f"launch trace marks must fire exactly once: {invalid_hits}")
    for chain in TRACE_ORDERS[mode]:
        ticks = [marks[name] for name in chain]
        if row["qpc_frequency"] <= 0 or not before <= ticks[0] or ticks[-1] > row["presented_qpc"]:
            raise ValueError("launch trace falls outside the process/frame interval")
        if any(a > b for a, b in zip(ticks, ticks[1:])):
            raise ValueError("launch trace is out of causal order")
    if any(not marks["window_activated"] <= marks[name] <= row["presented_qpc"] for name in FRAME_MARKS):
        raise ValueError("first-frame marks fall outside activation and presentation")
    if marks["on_launched_returned"] > marks["root_loaded"]:
        raise ValueError("root Loaded preceded the return from OnLaunched")
    durations = trace.get("durations_ms", {})
    missing = [name for name in ("core_parse", "core_encode", "host_copy") if name not in durations]
    if missing:
        raise ValueError(f"launch trace missing durations: {missing}")
    if any(durations[name] < 0 for name in ("core_parse", "core_encode", "host_copy")):
        raise ValueError("negative core timing")
    return {name: (marks[name] - before) * 1000 / row["qpc_frequency"] for name in TRACE_MARKS}


def ui_cpu_ms(row: dict) -> dict[str, float]:
    """UI-thread CPU per interval from the marking thread's TSC cycle counter."""
    trace = row["trace"]
    rate = trace.get("cycles_per_ms")
    cycles = trace.get("thread_cycles", {})
    if type(rate) not in (int, float) or not math.isfinite(rate) or rate <= 0:
        raise ValueError("launch trace has no cycle calibration")
    out = {}
    for start, end in UI_CPU_INTERVALS:
        if start not in cycles or end not in cycles or cycles[end] < cycles[start]:
            raise ValueError(f"launch trace has invalid UI cycles for {start}->{end}")
        out[f"{start}->{end}"] = (cycles[end] - cycles[start]) / rate
    return out


def validate_window_row(row: dict, mode: str, launch_target: int = 0) -> None:
    """Require observed viewport/target evidence before aggregating frame proxies."""
    count = row.get("fragments")
    if type(count) is not int or count < 1:
        raise ValueError("window probe has no fragments")

    def viewport(evidence: dict, expected: int) -> None:
        expected_chars = evidence.get("expected_text_characters")
        observed_chars = evidence.get("observed_text_characters")
        first, last = evidence.get("visible_first_index"), evidence.get("visible_last_index")
        if (type(evidence.get("target_index")) is not int or evidence["target_index"] != expected or
                type(first) is not int or type(last) is not int or not 0 <= first <= expected <= last or
                type(expected_chars) is not int or expected_chars < 1 or
                type(observed_chars) is not int or observed_chars != expected_chars or
                evidence.get("row_bound") is not True or
                evidence.get("correct") is not True or
                evidence.get("visible") is not True or
                evidence.get("text_matches") is not True):
            raise ValueError(f"window probe did not verify visible text for fragment {expected}")

    launch = row.get("launch_viewport", {})
    viewport(launch, launch_target)
    if mode in RESTORE_MODES and launch.get("visible_first_index") != launch_target:
        raise ValueError(f"restored session did not present fragment {launch_target} as its top row")
    launch_io = row.get("launch_io", {})
    if any(type(launch_io.get(name)) is not int or launch_io[name] < 0
           for name in ("hard_faults", "read_bytes", "read_operations")):
        raise ValueError("window probe has no launch storage-read evidence")
    if mode == "jump-frame":
        jumps = row.get("jumps", [])
        targets = (("end", count - 1), ("start", 0), ("middle", count // 2))
        if len(jumps) != len(targets):
            raise ValueError("jump probe must report end/start/middle targets")
        for jump, (name, index) in zip(jumps, targets):
            if jump.get("name") != name or jump.get("offscreen_before") is not True:
                raise ValueError(f"jump probe did not start off-screen for {name}")
            viewport(jump, index)
            value = jump.get("elapsed_ms")
            if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
                raise ValueError(f"jump probe has invalid elapsed_ms for {name}")


WINDOW_MODES = ("window-launch", "window-launch-trace", "external-launch", "external-launch-trace", "jump-frame")
# These probes inject page and wheel input into the real WinUI window.  They are
# intentionally separate from launch probes: their frame intervals describe the
# compositor-side scrolling proxy, not launch-to-present time.
SCROLL_MODES = ("scroll-page", "scroll-wheel")


def _finite_number(value: object) -> bool:
    return type(value) in (int, float) and math.isfinite(value)


def validate_scroll_row(row: dict, mode: str) -> None:
    """Reject a pacing row unless real injected input caused verified movement.

    CompositionTarget turns are a useful local proxy only when they were sampled
    while the viewport moved.  In particular, an idle window can keep rendering
    and otherwise make a stalled scroll look healthy.
    """
    if mode not in SCROLL_MODES or row.get("mode") != mode:
        raise ValueError("scroll row has the wrong mode")
    scroll = row.get("scroll")
    if not isinstance(scroll, dict):
        raise ValueError("scroll row has no scroll evidence")
    expected_input = "page" if mode == "scroll-page" else "wheel"
    if scroll.get("input_kind") != expected_input:
        raise ValueError("scroll row has the wrong input kind")
    target, start, end, elapsed = (scroll.get(name) for name in
                                   ("target_distance_dip", "start_offset_dip", "end_offset_dip", "elapsed_ms"))
    if (not all(_finite_number(value) for value in (target, start, end, elapsed)) or
            target <= 0 or elapsed <= 0 or end < start or end - start < target - 1):
        raise ValueError("scroll row did not reach its target distance")
    events = scroll.get("input_events")
    if type(events) is not int or events < 1:
        raise ValueError("scroll row has no injected input events")
    received = scroll.get("received_input_events")
    if expected_input == "wheel" and (type(received) is not int or received < 1):
        raise ValueError("scroll row has no received wheel input events")
    # Permit at most 10% coalescing/loss; an effectively different input rate
    # cannot silently enter the same pacing distribution. Named-host runs deliver 100%.
    if expected_input == "wheel" and received < events * 0.9:
        raise ValueError("scroll row received fewer than 90% of wheel input events")
    intervals, offsets = scroll.get("rendering_intervals_ms"), scroll.get("offset_samples_dip")
    if (not isinstance(intervals, list) or not isinstance(offsets, list) or len(offsets) < 2 or
            len(intervals) != len(offsets) - 1 or
            any(not _finite_number(value) or value <= 0 for value in intervals) or
            any(not _finite_number(value) for value in offsets) or
            abs(offsets[0] - start) > 1 or abs(offsets[-1] - end) > 1 or
            any(next_offset + 0.5 < offset for offset, next_offset in zip(offsets, offsets[1:]))):
        raise ValueError("scroll row has invalid rendering samples")
    first, last = scroll.get("first_visible_start"), scroll.get("first_visible_end")
    if (type(first) is not int or type(last) is not int or last <= first or
            scroll.get("final_viewport_verified") is not True):
        raise ValueError("scroll row did not verify its final viewport")
    for name in ("realized_peak", "rows_bound", "rows_unbound"):
        value = scroll.get(name)
        if type(value) is not int or value < 0:
            raise ValueError(f"scroll row has invalid {name}")
    if scroll["rows_bound"] + scroll["rows_unbound"] < 1:
        raise ValueError("scroll row has no realized-row churn")
    dwm = scroll.get("dwm")
    if not isinstance(dwm, dict) or type(dwm.get("available")) is not bool or type(dwm.get("hresult")) is not int:
        raise ValueError("scroll row has invalid DWM evidence")
    if dwm["available"] != (dwm["hresult"] == 0):
        raise ValueError("scroll row has inconsistent DWM status")
    if (dwm["hresult"] & 0xFFFFFFFF) in (0x88980090, 0x80070057):
        raise ValueError("scroll row has invalid DWM timing ABI")
    if dwm["available"]:
        if (not _finite_number(dwm.get("refresh_hz")) or dwm["refresh_hz"] <= 0 or
                any(type(dwm.get(name)) is not int or dwm[name] < 1 for name in ("composed_frames", "refreshes"))):
            raise ValueError("scroll row has incomplete DWM timing")


def percentile(values: list[float], fraction: float) -> float:
    """Linear percentile, deterministic for the five-run release series."""
    ordered = sorted(values)
    position = (len(ordered) - 1) * fraction
    lower, upper = math.floor(position), math.ceil(position)
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)


def pacing_summary(values: list[float]) -> dict:
    return {"p50_ms": round(percentile(values, .50), 2), "p95_ms": round(percentile(values, .95), 2),
            "p99_ms": round(percentile(values, .99), 2), "max_ms": round(max(values), 2),
            "over_16_7_ms": sum(value > 16.7 for value in values),
            "over_33_3_ms": sum(value > 33.3 for value in values), "frames": len(values)}


def scroll_summary(profile: str, mode: str, rows: list[dict]) -> dict:
    """Keep raw valid rows alongside per-run and pooled pacing distributions."""
    per_run = [pacing_summary(row["scroll"]["rendering_intervals_ms"]) for row in rows]
    pooled = [interval for row in rows for interval in row["scroll"]["rendering_intervals_ms"]]
    return {
        "profile": profile, "mode": mode, "runs": len(rows),
        "input_kind": rows[0]["scroll"]["input_kind"],
        "cache": "one warmup; warm filesystem caches; no cold-cache claim",
        "proxy": "CompositionTarget.Rendering intervals while verified injected scrolling; not physical display pacing",
        "per_run_frame_ms": per_run, "pooled_frame_ms": pacing_summary(pooled),
        "movement_dip": [{"start": row["scroll"]["start_offset_dip"], "end": row["scroll"]["end_offset_dip"],
                            "target": row["scroll"]["target_distance_dip"], "elapsed_ms": row["scroll"]["elapsed_ms"],
                            "input_events": row["scroll"]["input_events"]} for row in rows],
        "realized_row_churn": [{name: row["scroll"][name] for name in ("realized_peak", "rows_bound", "rows_unbound")}
                                 for row in rows],
        "dwm": [row["scroll"]["dwm"] for row in rows],
        "raw_rows": rows,
    }
# Relaunch with no document argument from a seeded restoration state (WIN-003K).
RESTORE_MODES = ("restore-launch", "restore-launch-trace")
RESTORE_POSITIONS = ("start", "deep")


# Whole-window retained memory (WIN-003L). Sampled at an idle point after forced collection.
MEMORY_METRICS = ("private_bytes", "working_set_bytes", "gc_heap_bytes", "gc_committed_bytes",
                  "handles", "gdi_objects", "user_objects")
MEMORY_RELEASE = ("window_collected", "reader_collected", "loader_collected")
MEMORY_CORE = ("core_sessions", "core_jobs", "core_snapshots")
MEMORY_MIN_CYCLES, MEMORY_WARMUP = 20, 5
# Least-squares growth per cycle after warm-up that counts as a leak. Working set and committed
# GC memory follow trimming and GC segment policy, so they are reported without a verdict.
MEMORY_SLOPE_LIMITS = {"private_bytes": 64 * 1024, "gc_heap_bytes": 8 * 1024,
                       "handles": 0.5, "gdi_objects": 0.25, "user_objects": 0.25}


def validate_memory_row(row: dict, cycles: int) -> None:
    """Every idle point must have only the anchor window, no live core handles and every
    closed window collected; each document cycle must have opened and reloaded."""
    if row.get("mode") != "window-memory" or row.get("cycles") != cycles:
        raise ValueError("window-memory row does not match the requested cycles")
    if type(row.get("fragments")) is not int or row["fragments"] < 1:
        raise ValueError("window-memory row has no fragments")

    def sample(entry: dict, label: str, cycle: int, released: bool) -> None:
        if entry.get("cycle") != cycle or entry.get("windows") != 1:
            raise ValueError(f"{label}: idle point is not cycle {cycle} with only the anchor window")
        if any(type(entry.get(name)) is not int or entry[name] < 0 for name in MEMORY_METRICS):
            raise ValueError(f"{label}: missing or invalid memory counters")
        if any(entry.get(name) != 0 for name in MEMORY_CORE):
            raise ValueError(f"{label}: live core handles at an idle point")
        if released and any(entry.get(name) is not True for name in MEMORY_RELEASE):
            raise ValueError(f"{label}: a closed window was not collected")

    sample(row.get("baseline", {}), "baseline", 0, released=False)
    for series in ("document_cycles", "window_cycles"):
        entries = row.get(series, [])
        if len(entries) != cycles:
            raise ValueError(f"{series}: expected {cycles} idle samples")
        for cycle, entry in enumerate(entries, start=1):
            sample(entry, f"{series} {cycle}", cycle, released=True)
            if series == "document_cycles":
                opened, reloaded = entry.get("open_generation"), entry.get("reload_generation")
                if type(opened) is not int or type(reloaded) is not int or not 1 <= opened <= reloaded:
                    raise ValueError(f"{series} {cycle}: no opened and reloaded generation")


def slope(values: list[float]) -> float:
    """Least-squares growth per cycle."""
    n = len(values)
    if n < 2:
        raise ValueError("a slope needs at least two samples")
    mean_x, mean_y = (n - 1) / 2, statistics.fmean(values)
    return (sum((x - mean_x) * (y - mean_y) for x, y in enumerate(values)) /
            sum((x - mean_x) ** 2 for x in range(n)))


def memory_series(baseline: dict, entries: list[dict], warmup: int = MEMORY_WARMUP) -> dict:
    """Baseline, first, final and slopes per metric. Growing: both the post-warm-up and the
    second-half slope exceed the limit. Step: only the post-warm-up slope does, as a one-time
    rise to a new high-water level does."""
    if len(entries) < warmup + 2:
        raise ValueError(f"need more than {warmup + 1} cycles for a post-warm-up slope")
    out = {}
    for name in MEMORY_METRICS:
        values = [entry[name] for entry in entries]
        growth, late = slope(values[warmup:]), slope(values[len(values) // 2:])
        metric = {"baseline": baseline[name], "first": values[0], "after_warmup": values[warmup],
                  "final": values[-1], "max": max(values), "slope_per_cycle": round(growth, 2),
                  "second_half_slope_per_cycle": round(late, 2)}
        if name in MEMORY_SLOPE_LIMITS:
            limit = MEMORY_SLOPE_LIMITS[name]
            metric["limit_per_cycle"] = limit
            metric["growing"] = growth > limit and late > limit
            metric["step"] = growth > limit and late <= limit
        out[name] = metric
    return out


def memory_summary(profile: str, row: dict) -> dict:
    series = {name: memory_series(row["baseline"], row[name]) for name in ("document_cycles", "window_cycles")}
    return {
        "profile": profile, "mode": "window-memory", "cycles": row["cycles"], "fragments": row["fragments"],
        "warmup_cycles": MEMORY_WARMUP, "idle_point": row["idle_point"],
        "closed_windows_collected": True, "live_core_handles_at_idle": 0,
        "document_cycle_ms": spread([entry["cycle_ms"] for entry in row["document_cycles"]]),
        "growing": sorted({name for summary in series.values() for name, metric in summary.items()
                           if metric.get("growing")}),
        "steps": sorted({name for summary in series.values() for name, metric in summary.items()
                         if metric.get("step")}),
        **series,
    }


def app_binary(configuration: str) -> Path:
    path = REPO_ROOT / "build" / "windows" / configuration / "Markdown.Windows.exe"
    if not path.exists():
        raise SystemExit(f"{path} is missing; publish the app first")
    return path


def profile_path(name: str) -> Path:
    path = REPO_ROOT / "build" / "fixtures" / "performance" / f"{name}.md"
    if not path.exists():
        raise SystemExit(f"{path} is missing; run tools/generate_performance_fixtures.py")
    return path


def run_measure(binary: Path, mode: str, doc_path: Path | str, *, extra: tuple[str, ...] = (),
                restoration: str | None = None, timeout: int = 120) -> dict:
    """One app process with isolated preferences, recents and restoration state.

    `restoration` seeds the restoration file before launch; a `restore-seed` row returns
    the file it saved as `restoration`.
    """
    cmd = [str(binary), "--measure", mode, str(doc_path), *extra]
    with tempfile.TemporaryDirectory(prefix="markdown-window-measure-") as directory:
        env = dict(os.environ)
        for key in ("PREFERENCES", "RESTORATION", "RECENTS"):
            env[f"MARKDOWN_{key}_PATH"] = str(Path(directory) / f"{key.lower()}.json")
        env["MARKDOWN_INSTANCE_KEY"] = f"measure-{uuid.uuid4().hex}"
        restoration_path = Path(env["MARKDOWN_RESTORATION_PATH"])
        if restoration is not None:
            restoration_path.write_text(restoration, encoding="utf-8")
        before = ctypes.c_longlong()
        ctypes.windll.kernel32.QueryPerformanceCounter(ctypes.byref(before))
        result = subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=timeout, env=env)
        saved = restoration_path.read_text(encoding="utf-8") if mode == "restore-seed" else None
    lines = [line for line in result.stdout.splitlines() if line.strip()]
    if not lines:
        raise SystemExit(f"No output from: {' '.join(cmd)}")
    text = "\n".join(lines)
    row = json.loads(text)
    if mode == "restore-seed":
        row["restoration"] = validate_seed(row, saved, Path(doc_path), extra[0])
        return row
    if mode == "window-memory":
        validate_memory_row(row, int(extra[0]))
        return row
    if mode in WINDOW_MODES:
        validate_window_row(row, mode)
    if mode in SCROLL_MODES:
        validate_scroll_row(row, mode)
    if mode in RESTORE_MODES:
        validate_window_row(row, mode, int(doc_path))
    if "presented_qpc" in row:
        row["launch_to_frame_ms"] = (row["presented_qpc"] - before.value) * 1000 / row["qpc_frequency"]
    if mode in TRACE_ORDERS:
        row["stages_ms"] = trace_offsets(row, before.value, mode)
        row["ui_cpu_ms"] = ui_cpu_ms(row)
    return row


def validate_seed(row: dict, saved: str | None, doc: Path, position: str) -> str:
    """The seed must report its top fragment and leave one saved window for that document."""
    top, count = row.get("top_index"), row.get("fragments")
    if (row.get("position") != position or type(count) is not int or type(top) is not int or
            not 0 <= top < count or (position == "deep" and top < count // 2)):
        raise ValueError(f"restore seed reported no valid {position} top fragment")
    seed = row.get("seed_viewport", {})
    if seed.get("target_index") != top or seed.get("visible_first_index") != top or seed.get("correct") is not True:
        raise ValueError("restore seed did not verify its top fragment before saving")
    if saved is None:
        raise ValueError("restore seed saved no restoration state")
    windows = json.loads(saved).get("windows", [])
    if (len(windows) != 1 or not windows[0].get("top_anchor") or
            os.path.normcase(windows[0].get("file_path", "")) != os.path.normcase(str(doc.resolve()))):
        raise ValueError("restore seed did not save one window for the document with a reading position")
    return saved


GENERIC_READ, FILE_WRITE_DATA = 0x80000000, 0x2
FILE_SHARE_ALL, OPEN_EXISTING, FILE_FLAG_NO_BUFFERING = 7, 3, 0x20000000
# SYSTEM_PERFORMANCE_INFORMATION byte offsets of PageReadCount and PageReadIoCount.
PAGE_READ_OFFSET, PAGE_READ_IO_OFFSET = 80, 84
COLD_LIMITS = ("Application-cold: the app's build directory and fixture are evicted before each run without "
               "privilege; shared system DLLs mapped by other processes stay resident. Not a post-boot or "
               "system-wide cold-cache result (owner series in WIN-003N).")


def launch_file_set(binary: Path, doc: Path) -> list[Path]:
    """Executable, core DLL, App SDK/runtime files and resources in the build directory, plus the fixture."""
    return sorted(path for path in binary.parent.rglob("*") if path.is_file()) + [doc]


def _open_close(path: Path, access: int, flags: int) -> None:
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateFileW.restype = ctypes.c_void_p
    kernel32.CreateFileW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p,
                                     ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p]
    handle = kernel32.CreateFileW(str(path), access, FILE_SHARE_ALL, None, OPEN_EXISTING, flags, None)
    if handle in (None, ctypes.c_void_p(-1).value):
        raise OSError(ctypes.get_last_error(), f"cannot evict {path}")
    kernel32.CloseHandle(ctypes.c_void_p(handle))


def evict(paths: list[Path]) -> None:
    """Purge each file's cached pages without privilege (WIN-003J).

    Opening for write access, without writing, purges an unmapped image section; a
    non-cached open purges the data section. Either alone leaves the launch warm. A file
    still mapped by a running process fails with a sharing violation rather than
    staying cached unnoticed.
    """
    for path in paths:
        _open_close(path, FILE_WRITE_DATA, 0)
        _open_close(path, GENERIC_READ, FILE_FLAG_NO_BUFFERING)


def system_page_reads() -> tuple[int, int]:
    """System-wide pages read from storage and the paging read operations that read them."""
    buffer = ctypes.create_string_buffer(512)
    returned = ctypes.c_ulong()
    status = ctypes.WinDLL("ntdll").NtQuerySystemInformation(2, buffer, len(buffer), ctypes.byref(returned))
    if status != 0:
        raise OSError(f"NtQuerySystemInformation failed: {status & 0xFFFFFFFF:#x}")
    word = lambda offset: int.from_bytes(buffer.raw[offset:offset + 4], "little")
    return word(PAGE_READ_OFFSET), word(PAGE_READ_IO_OFFSET)


def measured_launch(binary: Path, mode: str, doc: Path) -> dict:
    """One window launch with its own and the system's storage reads."""
    pages, ios = system_page_reads()
    row = run_measure(binary, mode, doc)
    after_pages, after_ios = system_page_reads()
    row["system_page_reads"] = (after_pages - pages) & 0xFFFFFFFF
    row["system_page_read_ios"] = (after_ios - ios) & 0xFFFFFFFF
    return row


def launch_series(rows: list[dict]) -> dict:
    """Every sample, with spreads, of a launch series and its storage-read evidence."""
    samples = [r["launch_to_frame_ms"] for r in rows]
    return {
        "launch_to_frame_ms": spread(samples),
        "samples_ms": [round(value, 2) for value in samples],
        "hard_faults": [r["launch_io"]["hard_faults"] for r in rows],
        "system_page_reads": [r["system_page_reads"] for r in rows],
        "system_page_read_ios": [r["system_page_read_ios"] for r in rows],
        "read_bytes": [r["launch_io"]["read_bytes"] for r in rows],
        "peak_rss_mib": spread([r["peak_rss_mib"] for r in rows]),
    }


def cold_fault_floor(warm: list[dict]) -> int:
    """Hard faults a cold run must exceed: ten times the warm maximum, and at least 100."""
    return max(10 * max(r["launch_io"]["hard_faults"] for r in warm), 100)


def cold_launch(binary: Path, mode: str, profile: str, doc: Path, runs: int) -> dict:
    """Application-cold series (no warm-up) beside a warm series of the same build (WIN-003J)."""
    files = launch_file_set(binary, doc)
    cold = []
    for _ in range(runs):
        evict(files)
        cold.append(measured_launch(binary, mode, doc))
    _ = measured_launch(binary, mode, doc)
    warm = [measured_launch(binary, mode, doc) for _ in range(runs)]
    # A cold run must fault far above the warm series of the same build, not merely above
    # zero: a partly failed purge would still fault on a few files (PR #123 review).
    floor = cold_fault_floor(warm)
    unproven = [i for i, r in enumerate(cold)
                if r["launch_io"]["hard_faults"] <= floor or r["system_page_read_ios"] < 1]
    if unproven:
        raise SystemExit(f"{profile}: eviction forced no storage reads in cold runs {unproven}; "
                         "do not report these as cold")
    cold_series = launch_series(cold)
    return {
        "profile": profile, "mode": mode, "runs": runs, "proxy": cold[0]["proxy"],
        "cache": "application-cold: build directory and fixture evicted before each run; no warm-up",
        "evicted_files": len(files),
        "evicted_bytes": sum(path.stat().st_size for path in files),
        "cold_hard_fault_floor": floor,
        "cold": cold_series,
        "warm": launch_series(warm),
        "warm_cache": "one warm-up, then the same build and fixture with nothing evicted",
        "launch_viewport_verified": True,
        "cold_launch_target_ms": COLD_LAUNCH,
        "frame_proxy_within_cold_target": cold_series["launch_to_frame_ms"]["max"] <= COLD_LAUNCH,
        "meets_target": None,
        "target_note": "Validated viewport text plus frame/compositor proxy; physical presentation remains "
                       "unverified, so meets_target stays null",
        "limits": COLD_LIMITS,
    }


def restore_launch(binary: Path, mode: str, profile: str, doc: Path, position: str, runs: int) -> dict:
    """Warm relaunch of a restored session beside external-launch of the same build (WIN-003K)."""
    seed = run_measure(binary, "restore-seed", doc, extra=(position,))
    top, state = seed["top_index"], seed["restoration"]
    _ = run_measure(binary, mode, str(top), restoration=state)
    rows = [run_measure(binary, mode, str(top), restoration=state) for _ in range(runs)]
    _ = run_measure(binary, "external-launch", doc)
    external = [run_measure(binary, "external-launch", doc) for _ in range(runs)]
    samples = [r["launch_to_frame_ms"] for r in rows]
    out = {
        "profile": profile, "mode": mode, "position": position, "runs": runs,
        "fragments": seed["fragments"], "restored_top_index": top,
        "launch_to_frame_ms": spread(samples),
        "samples_ms": [round(value, 2) for value in samples],
        "peak_rss_mib": spread([r["peak_rss_mib"] for r in rows]),
        "realized_rows": [r["realized_rows"] for r in rows], "proxy": rows[0]["proxy"],
        "cache": "one warm-up; warm filesystem caches; no cold-cache claim",
        "restored_top_verified": True,
        "external_launch_ms": spread([r["launch_to_frame_ms"] for r in external]),
        "external_samples_ms": [round(r["launch_to_frame_ms"], 2) for r in external],
        "warm_launch_target_ms": WARM_LAUNCH,
        "frame_proxy_within_warm_target": max(samples) <= WARM_LAUNCH,
        "external_within_warm_target": max(r["launch_to_frame_ms"] for r in external) <= WARM_LAUNCH,
        "meets_target": None,
        "target_note": "Restored top fragment verified as the first visible row plus frame/compositor proxy; "
                       "physical presentation remains unverified, so meets_target stays null",
    }
    if mode in TRACE_ORDERS:
        out["stages_ms"] = {name: spread([r["stages_ms"][name] for r in rows]) for name in TRACE_MARKS}
        out["ui_cpu_ms"] = {name: spread([r["ui_cpu_ms"][name] for r in rows]) for name in rows[0]["ui_cpu_ms"]}
        out["core_timings_ms"] = {name: spread([r["trace"]["durations_ms"][name] for r in rows])
                                  for name in ("core_parse", "core_encode", "host_copy")}
    return out


def spread(values: list[float]) -> dict:
    return {
        "min": round(min(values), 2),
        "median": round(statistics.median(values), 2),
        "max": round(max(values), 2),
    }


def check_window_probes(binary: Path) -> None:
    """Exercise real-window success and failure paths in each development package."""
    for profile in PROFILES:
        check_profile_probes(binary, profile, profile_path(profile))


def check_profile_probes(binary: Path, profile: str, doc: Path) -> None:
    label = f"{binary.parent.name}: {profile} ({doc.stat().st_size} bytes)"
    for mode in (*WINDOW_MODES, *SCROLL_MODES):
        print(f"{label} {mode}", flush=True)
        try:
            run_measure(binary, mode, doc)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
            stderr = error.stderr.decode(errors="replace") if isinstance(error.stderr, bytes) else error.stderr
            print(stderr or "", file=sys.stderr, flush=True)
            raise
    for mode, marker in (("jump-wrong-target", "wrong target"),
                         ("scroll-stalled", "stalled before reaching fixed distance"),
                         ("viewport-timeout", "viewport timeout")):
        try:
            run_measure(binary, mode, doc)
        except subprocess.CalledProcessError as error:
            if error.returncode != 1 or marker not in error.stderr.lower():
                raise RuntimeError(f"{profile}: {mode} failed for an unexpected reason: {error.stderr}") from error
            if error.stdout.strip():
                raise RuntimeError(f"{profile}: {mode} published a success row") from error
        else:
            raise RuntimeError(f"{profile}: {mode} incorrectly succeeded")
    check_restore_probes(binary, profile, doc)
    # Regression guard: every closed window, with its reader and loader, must be collected.
    # Python's timeout leaves headroom over the app's 120 s watchdog, so its own diagnostic wins.
    run_measure(binary, "window-memory", doc, extra=("3",), timeout=60 + 30 * 3)
    print(f"{label} launch/trace/distant jumps, restored session, closed-window release and negative probes passed",
          flush=True)


def check_restore_probes(binary: Path, profile: str, doc: Path) -> None:
    """A deep restored session relaunches to its saved top row; the wrong top row is refused."""
    seed = run_measure(binary, "restore-seed", doc, extra=("deep",))
    top, state = seed["top_index"], seed["restoration"]
    for mode in RESTORE_MODES:
        run_measure(binary, mode, str(top), restoration=state)
    try:
        run_measure(binary, "restore-launch", "0", restoration=state)
    except subprocess.CalledProcessError as error:
        if error.returncode != 1 or "launch viewport: timed out" not in error.stderr:
            raise RuntimeError(f"{profile}: wrong restored top failed for an unexpected reason: {error.stderr}") from error
        if error.stdout.strip():
            raise RuntimeError(f"{profile}: wrong restored top published a success row") from error
    else:
        raise RuntimeError(f"{profile}: restore-launch accepted fragment 0 for a deep session")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("mode", choices=["launch", "plan", "repeated", "interaction", "refresh", *WINDOW_MODES, *SCROLL_MODES,
                                         *RESTORE_MODES, "window-memory"])
    parser.add_argument("--configuration", choices=["Debug", "Release"], default="Release")
    parser.add_argument("--binary", type=Path, help="measure this Markdown.Windows.exe instead of the configuration's build")
    parser.add_argument("--profile", action="append", choices=PROFILES)
    parser.add_argument("--runs", type=int, default=5, help="launches per profile")
    parser.add_argument("--count", type=int, default=20,
                        help="repeated loads or refreshes, or window-memory cycles of each kind (at least 20)")
    parser.add_argument("--position", action="append", choices=RESTORE_POSITIONS,
                        help="restored reading position for restore-launch (default: both)")
    parser.add_argument("--cache", choices=["warm", "cold"], default="warm",
                        help="cold: evict the app's file set before each launch, beside a warm series (WIN-003J)")
    args = parser.parse_args()
    if args.runs < 1 or args.count < 1:
        parser.error("--runs and --count must be positive")
    if args.cache == "cold" and args.mode not in ("window-launch", "external-launch"):
        parser.error("--cache cold applies to window-launch and external-launch")
    if args.mode == "window-memory" and args.count < MEMORY_MIN_CYCLES:
        parser.error(f"window-memory needs --count of at least {MEMORY_MIN_CYCLES}")
    if args.position and args.mode not in RESTORE_MODES:
        parser.error("--position applies to restore-launch and restore-launch-trace")

    binary = args.binary or app_binary(args.configuration)
    profiles = args.profile or PROFILES

    for name in profiles:
        doc = profile_path(name)
        if args.mode == "window-memory":
            row = run_measure(binary, "window-memory", doc, extra=(str(args.count),), timeout=60 + 30 * args.count)
            out = memory_summary(name, row)
            out["configuration"] = args.configuration
            out["samples"] = {"baseline": row["baseline"], "document_cycles": row["document_cycles"],
                              "window_cycles": row["window_cycles"]}
            print(json.dumps(out, indent=2))
        elif args.mode in RESTORE_MODES:
            for position in args.position or RESTORE_POSITIONS:
                print(json.dumps(restore_launch(binary, args.mode, name, doc, position, args.runs), indent=2))
        elif args.cache == "cold":
            print(json.dumps(cold_launch(binary, args.mode, name, doc, args.runs), indent=2))
        elif args.mode in SCROLL_MODES:
            _ = run_measure(binary, args.mode, doc)
            rows = [run_measure(binary, args.mode, doc) for _ in range(args.runs)]
            print(json.dumps(scroll_summary(name, args.mode, rows), indent=2))
        elif args.mode in WINDOW_MODES:
            _ = run_measure(binary, args.mode, doc)
            rows = [run_measure(binary, args.mode, doc) for _ in range(args.runs)]
            out = {"profile": name, "mode": args.mode, "runs": args.runs,
                   "launch_to_frame_ms": spread([r["launch_to_frame_ms"] for r in rows]),
                   "peak_rss_mib": spread([r["peak_rss_mib"] for r in rows]),
                   "realized_rows": [r["realized_rows"] for r in rows], "proxy": rows[0]["proxy"],
                   "cache": "one warmup; warm filesystem caches; no cold-cache claim"}
            out["launch_viewport_verified"] = True
            out["warm_launch_target_ms"] = WARM_LAUNCH
            out["frame_proxy_within_warm_target"] = max(r["launch_to_frame_ms"] for r in rows) <= WARM_LAUNCH
            out["target_note"] = "Validated viewport text plus frame/compositor proxy; physical presentation remains unverified"
            if args.mode in TRACE_ORDERS:
                out["stages_ms"] = {name: spread([r["stages_ms"][name] for r in rows]) for name in TRACE_MARKS}
                out["ui_cpu_ms"] = {name: spread([r["ui_cpu_ms"][name] for r in rows]) for name in rows[0]["ui_cpu_ms"]}
                out["core_timings_ms"] = {name: spread([r["trace"]["durations_ms"][name] for r in rows])
                                          for name in ("core_parse", "core_encode", "host_copy")}
            if args.mode == "jump-frame":
                out["jump_target_ms"] = JUMP
                out["jumps"] = {
                    target: {
                        "elapsed_ms": spread([r["jumps"][i]["elapsed_ms"] for r in rows]),
                        "fragment_indices": [r["jumps"][i]["target_index"] for r in rows],
                        "offscreen_and_viewport_verified": True,
                        "frame_proxy_within_target": max(r["jumps"][i]["elapsed_ms"] for r in rows) <= JUMP,
                    } for i, target in enumerate(("end", "start", "middle"))
                }
            print(json.dumps(out, indent=2))
        elif args.mode == "launch":
            # Warm up cache once
            _ = run_measure(binary, "launch", doc)
            rows = [run_measure(binary, "launch", doc) for _ in range(args.runs)]
            pipeline = [r["pipeline_ms"] for r in rows]
            parse = [r["parse_ms"] for r in rows]
            plan = [r["plan_ms"] for r in rows]
            target = WARM_LAUNCH
            target_note = "In-process pipeline comparison only; not process launch or presented content"
            out = {
                "profile": name,
                "configuration": args.configuration,
                "runs": args.runs,
                "pipeline_ms": spread(pipeline),
                "parse_ms": spread(parse),
                "plan_ms": spread(plan),
                "target_ms": target,
                "pipeline_within_warm_target": max(pipeline) <= WARM_LAUNCH,
                "presentation_measured": False,
                "target_note": target_note,
                "peak_rss_kib": spread([float(r["peak_rss_kib"]) for r in rows]),
            }
            print(json.dumps(out, indent=2))
        elif args.mode == "plan":
            # First render-plan build in each fresh process; the parse is outside the timing.
            _ = run_measure(binary, "plan", doc)
            rows = [run_measure(binary, "plan", doc) for _ in range(args.runs)]
            digests = {r["plan_sha256"] for r in rows}
            if len(digests) != 1:
                raise SystemExit(f"{name}: plan digest changed between runs")
            out = {
                "profile": name,
                "configuration": args.configuration,
                "runs": args.runs,
                "plan_ms": spread([r["plan_ms"] for r in rows]),
                "allocated_mib": spread([r["allocated_bytes"] / (1024 * 1024) for r in rows]),
                "gc_pause_ms": spread([r["gc_pause_ms"] for r in rows]),
                "gc_collections": [[r["gc_gen0"], r["gc_gen1"], r["gc_gen2"]] for r in rows],
                "fragments": rows[0]["fragments"],
                "runs_in_plan": rows[0]["runs"],
                "accounted_bytes": rows[0]["accounted_bytes"],
                "plan_sha256": digests.pop(),
                "target_note": "Plan construction only; not process launch or presented content",
            }
            print(json.dumps(out, indent=2))
        elif args.mode == "repeated":
            res = run_measure(binary, f"repeated={args.count}", doc)
            loads = res.get("loads_data", [])
            times = [l["elapsed_ms"] for l in loads]
            rss = [l["retained_rss_mib"] for l in loads]
            out = {
                "profile": name,
                "configuration": args.configuration,
                "loads": res["loads"],
                "baseline_rss_mib": res["baseline_rss_mib"],
                "final_rss_mib": res["final_rss_mib"],
                "elapsed_ms": spread(times),
                "retained_rss_mib": spread(rss),
            }
            print(json.dumps(out, indent=2))
        elif args.mode == "interaction":
            res = run_measure(binary, "interaction", doc)
            out = {
                "profile": name,
                "configuration": args.configuration,
                "target_resolution_ms": res["target_resolution_ms"],
                "meets_target_resolution_150ms": res["meets_target_resolution_150ms"],
                "copy_slice_ms": res["copy_slice_ms"],
                "clipboard_write_ms": res["clipboard_write_ms"],
                "plain_chars": res["plain_chars"],
                "markdown_bytes": res["markdown_bytes"],
                "markdown_equals_source": res["markdown_equals_source"],
                "readback_plain_equals_model": res["readback_plain_equals_model"],
                "readback_markdown_equals_source": res["readback_markdown_equals_source"],
            }
            print(json.dumps(out, indent=2))
        elif args.mode == "refresh":
            with tempfile.TemporaryDirectory(prefix="markdown-refresh-") as directory:
                copy = Path(directory) / doc.name
                copy.write_bytes(doc.read_bytes())
                res = run_measure(binary, f"refresh={args.count}", copy)
            refreshes = res.get("refreshes_data", [])
            times = [r["refresh_ms"] for r in refreshes]
            rss = [r["footprint_mib"] for r in refreshes]
            out = {
                "profile": name,
                "configuration": args.configuration,
                "refreshes": len(refreshes),
                "refresh_ms": spread(times),
                "kept_place": all(r["kept_place"] for r in refreshes),
                "baseline_footprint_mib": res["baseline_footprint_mib"],
                "footprint_mib": spread(rss),
                "footprint_by_refresh": [round(v, 1) for v in rss],
            }
            print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
