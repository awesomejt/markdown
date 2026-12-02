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

TRACE_MARKS = (
    "main", "core_validation_started", "core_validated", "com_initialized",
    "application_start_callback", "app_constructed", "on_launched",
    "window_construction_started", "window_activated", "root_loaded",
    "read_started", "read_finished", "parse_submitted", "core_callback",
    "plan_started", "plan_finished", "install_started", "install_finished",
)


def trace_offsets(row: dict, before: int) -> dict[str, float]:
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
    ticks = [marks[name] for name in TRACE_MARKS]
    if row["qpc_frequency"] <= 0 or not before <= ticks[0] or ticks[-1] > row["presented_qpc"]:
        raise ValueError("launch trace falls outside the process/frame interval")
    if any(a > b for a, b in zip(ticks, ticks[1:])):
        raise ValueError("launch trace is out of causal order")
    durations = trace.get("durations_ms", {})
    missing = [name for name in ("core_parse", "core_encode", "host_copy") if name not in durations]
    if missing:
        raise ValueError(f"launch trace missing durations: {missing}")
    if any(durations[name] < 0 for name in ("core_parse", "core_encode", "host_copy")):
        raise ValueError("negative core timing")
    return {name: (marks[name] - before) * 1000 / row["qpc_frequency"] for name in TRACE_MARKS}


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
    if "presented_qpc" in row:
        row["launch_to_frame_ms"] = (row["presented_qpc"] - before.value) * 1000 / row["qpc_frequency"]
    if mode == "window-launch-trace":
        row["stages_ms"] = trace_offsets(row, before.value)
    return row


def spread(values: list[float]) -> dict:
    return {
        "min": round(min(values), 2),
        "median": round(statistics.median(values), 2),
        "max": round(max(values), 2),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("mode", choices=["launch", "repeated", "interaction", "refresh", "window-launch", "window-launch-trace", "jump-frame"])
    parser.add_argument("--configuration", choices=["Debug", "Release"], default="Release")
    parser.add_argument("--profile", action="append", choices=PROFILES)
    parser.add_argument("--runs", type=int, default=5, help="launches per profile")
    parser.add_argument("--count", type=int, default=20, help="repeated loads or refreshes")
    args = parser.parse_args()
    if args.runs < 1 or args.count < 1:
        parser.error("--runs and --count must be positive")

    binary = app_binary(args.configuration)
    profiles = args.profile or PROFILES

    for name in profiles:
        doc = profile_path(name)
        if args.mode in ("window-launch", "window-launch-trace", "jump-frame"):
            _ = run_measure(binary, args.mode, doc)
            rows = [run_measure(binary, args.mode, doc) for _ in range(args.runs)]
            out = {"profile": name, "mode": args.mode, "runs": args.runs,
                   "launch_to_frame_ms": spread([r["launch_to_frame_ms"] for r in rows]),
                   "peak_rss_mib": spread([r["peak_rss_mib"] for r in rows]),
                   "realized_rows": [r["realized_rows"] for r in rows], "proxy": rows[0]["proxy"],
                   "cache": "one warmup; warm filesystem caches; no cold-cache claim"}
            if args.mode == "window-launch-trace":
                out["stages_ms"] = {name: spread([r["stages_ms"][name] for r in rows]) for name in TRACE_MARKS}
                out["core_timings_ms"] = {name: spread([r["trace"]["durations_ms"][name] for r in rows])
                                          for name in ("core_parse", "core_encode", "host_copy")}
            if args.mode == "jump-frame":
                out["jump_ms"] = spread([v for r in rows for v in r["jump_ms"]])
            print(json.dumps(out, indent=2))
        elif args.mode == "launch":
            # Warm up cache once
            _ = run_measure(binary, "launch", doc)
            rows = [run_measure(binary, "launch", doc) for _ in range(args.runs)]
            pipeline = [r["pipeline_ms"] for r in rows]
            parse = [r["parse_ms"] for r in rows]
            plan = [r["plan_ms"] for r in rows]
            target = WARM_LAUNCH
            meets_target = (max(pipeline) <= WARM_LAUNCH) if target is not None else None
            target_note = "In-process pipeline comparison only; not process launch or presented content"
            out = {
                "profile": name,
                "configuration": args.configuration,
                "runs": args.runs,
                "pipeline_ms": spread(pipeline),
                "parse_ms": spread(parse),
                "plan_ms": spread(plan),
                "target_ms": target,
                "meets_target": meets_target,
                "target_note": target_note,
                "peak_rss_kib": spread([float(r["peak_rss_kib"]) for r in rows]),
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
