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


def validate_window_row(row: dict, mode: str) -> None:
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

    viewport(row.get("launch_viewport", {}), 0)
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


def run_measure(binary: Path, mode: str, doc_path: Path) -> dict:
    cmd = [str(binary), "--measure", mode, str(doc_path)]
    with tempfile.TemporaryDirectory(prefix="markdown-window-measure-") as directory:
        env = dict(os.environ)
        for key in ("PREFERENCES", "RESTORATION", "RECENTS"):
            env[f"MARKDOWN_{key}_PATH"] = str(Path(directory) / f"{key.lower()}.json")
        env["MARKDOWN_INSTANCE_KEY"] = f"measure-{uuid.uuid4().hex}"
        before = ctypes.c_longlong()
        ctypes.windll.kernel32.QueryPerformanceCounter(ctypes.byref(before))
        result = subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=120, env=env)
    lines = [line for line in result.stdout.splitlines() if line.strip()]
    if not lines:
        raise SystemExit(f"No output from: {' '.join(cmd)}")
    text = "\n".join(lines)
    row = json.loads(text)
    if mode in WINDOW_MODES:
        validate_window_row(row, mode)
    if "presented_qpc" in row:
        row["launch_to_frame_ms"] = (row["presented_qpc"] - before.value) * 1000 / row["qpc_frequency"]
    if mode in TRACE_ORDERS:
        row["stages_ms"] = trace_offsets(row, before.value, mode)
        row["ui_cpu_ms"] = ui_cpu_ms(row)
    return row


def spread(values: list[float]) -> dict:
    return {
        "min": round(min(values), 2),
        "median": round(statistics.median(values), 2),
        "max": round(max(values), 2),
    }


def profile_prefix(source: Path, directory: Path, limit: int) -> Path:
    """Copy at most `limit` leading bytes of a profile, ending at a line break.

    Cut at the last line break in the second half of the slice; a profile whose
    lines are longer (long-lines) is cut inside the line, on a UTF-8 boundary.
    """
    data = source.read_bytes()[:limit]
    end = data.rfind(b"\n", limit // 2)
    if end >= 0:
        data = data[:end + 1]
    else:
        data = data[:limit - 1].decode("utf-8", errors="ignore").encode("utf-8") + b"\n"
    path = directory / source.name
    path.write_bytes(data)
    return path


def check_window_probes(binary: Path, prefix_bytes: int | None = None) -> None:
    """Exercise real-window success and failure paths in each development package.

    `prefix_bytes` probes a leading slice of each profile instead of the whole file.
    The Debug package uses it: Debug windows stall on larger documents (WIN-003E).
    """
    with tempfile.TemporaryDirectory(prefix="markdown-window-probes-") as directory:
        for profile in PROFILES:
            doc = profile_path(profile)
            if prefix_bytes is not None:
                doc = profile_prefix(doc, Path(directory), prefix_bytes)
            check_profile_probes(binary, profile, doc)


def check_profile_probes(binary: Path, profile: str, doc: Path) -> None:
    label = f"{binary.parent.name}: {profile} ({doc.stat().st_size} bytes)"
    for mode in WINDOW_MODES:
        print(f"{label} {mode}", flush=True)
        try:
            run_measure(binary, mode, doc)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
            stderr = error.stderr.decode(errors="replace") if isinstance(error.stderr, bytes) else error.stderr
            print(stderr or "", file=sys.stderr, flush=True)
            raise
    for mode, marker in (("jump-wrong-target", "wrong target"),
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
    print(f"{label} launch/trace/distant jumps and negative probes passed", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("mode", choices=["launch", "plan", "repeated", "interaction", "refresh", *WINDOW_MODES])
    parser.add_argument("--configuration", choices=["Debug", "Release"], default="Release")
    parser.add_argument("--binary", type=Path, help="measure this Markdown.Windows.exe instead of the configuration's build")
    parser.add_argument("--profile", action="append", choices=PROFILES)
    parser.add_argument("--runs", type=int, default=5, help="launches per profile")
    parser.add_argument("--count", type=int, default=20, help="repeated loads or refreshes")
    args = parser.parse_args()
    if args.runs < 1 or args.count < 1:
        parser.error("--runs and --count must be positive")

    binary = args.binary or app_binary(args.configuration)
    profiles = args.profile or PROFILES

    for name in profiles:
        doc = profile_path(name)
        if args.mode in WINDOW_MODES:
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
