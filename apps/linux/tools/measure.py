#!/usr/bin/env python3
"""Measure the Linux GTK 4 app on generated performance profiles (LNX-001G).

Pipeline and GTK after-paint proxies, repeated-load memory, and interaction timings
from the app's own `--measure` modes. Rows hold counts, times, and memory only.
`--cold` evicts the app's own files from the page cache before each window
launch (LNX-003G); it needs no root and is not a system-wide cold cache.
Build the app first (apps/linux/tools/check.py) and generate the performance fixtures
(tools/generate_performance_fixtures.py).
"""
import argparse
import contextlib
import hashlib
import json
import os
from pathlib import Path
import stat
import statistics
import subprocess
import tempfile
import threading
import time

REPO_ROOT = Path(__file__).resolve().parents[3]
PROFILES = ["prose-1mib", "prose-5mib", "long-lines-1mib"]

# D-016 initial targets, in milliseconds.
WARM_LAUNCH, COLD_LAUNCH, JUMP = 400, 700, 150

# Places GTK, GLib, fontconfig and GPU drivers may read and close at startup,
# too briefly for the /proc poll to see. --cold evicts them all.
SHARED_DATA_DIRS = ("glib-2.0/schemas", "icons", "mime", "X11/xkb", "themes", "gtk-4.0", "fontconfig")
USER_CACHE_DIRS = ("fontconfig", "gtk-4.0", "mesa_shader_cache", "mesa_shader_cache_db", "nvidia")
SYSTEM_DIRS = ("/etc/fonts", "/var/cache/fontconfig", "/usr/lib/gio/modules", "/usr/lib/gtk-4.0",
               "/usr/lib/gdk-pixbuf-2.0", "/usr/lib64/gio/modules", "/usr/lib64/gtk-4.0",
               "/usr/lib64/gdk-pixbuf-2.0")
MAX_EVICTION_FILES = 250_000
INVENTORY_TIMEOUT_S = 120


def app_binary(configuration: str) -> Path:
    path = REPO_ROOT / "build" / "linux" / "target" / configuration.lower() / "markdown-linux"
    if not path.exists():
        raise SystemExit(f"{path} is missing; build the app first")
    return path


def profile_path(name: str) -> Path:
    path = REPO_ROOT / "build" / "fixtures" / "performance" / f"{name}.md"
    if not path.exists():
        raise SystemExit(f"{path} is missing; run tools/generate_performance_fixtures.py")
    return path


def run_measure(binary: Path, mode: str, doc_path: Path) -> dict:
    cmd = [str(binary), "--measure", mode, str(doc_path)]
    result = subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=120)
    lines = [line for line in result.stdout.splitlines() if line.strip()]
    if not lines:
        raise SystemExit(f"No output from: {' '.join(cmd)}")
    text = "\n".join(lines)
    return json.loads(text)


def run_measure_usage(binary: Path, mode: str, doc_path: Path) -> dict:
    """Run one measure process and add its own major faults and block reads.

    `wait4` reports the resource usage of that child alone, so warm and cold
    rows show whether a launch had to read its files from storage.
    """
    cmd = [str(binary), "--measure", mode, str(doc_path)]
    process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    timer = threading.Timer(120, process.kill)
    timer.start()
    try:
        stdout = process.stdout.read()
        _, status, usage = os.wait4(process.pid, 0)
    finally:
        timer.cancel()
        process.stdout.close()
    process.returncode = os.waitstatus_to_exitcode(status)
    if process.returncode != 0:
        raise subprocess.CalledProcessError(process.returncode, cmd, stdout)
    text = "\n".join(line for line in stdout.decode().splitlines() if line.strip())
    if not text:
        raise SystemExit(f"No output from: {' '.join(cmd)}")
    row = json.loads(text)
    row["major_faults"] = usage.ru_majflt
    row["block_input_ops"] = usage.ru_inblock
    return row


def inventory_files(binary: Path, mode: str, doc: Path, passes: int = 3) -> list[Path]:
    """Collect regular files that launches of this build map or hold open.

    Polls /proc/<pid>/maps and /proc/<pid>/fd every 2 ms over several warm
    launches and keeps the union. Short-lived reads between polls can be
    missed; the binary and fixture are always included.
    """
    seen: set[str] = set()
    for _ in range(passes):
        process = subprocess.Popen([str(binary), "--measure", mode, str(doc)],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        proc = Path("/proc") / str(process.pid)
        deadline = time.monotonic() + INVENTORY_TIMEOUT_S
        while process.poll() is None:
            if time.monotonic() > deadline:
                process.kill()
                process.wait()
                raise SystemExit(f"inventory launch did not exit within {INVENTORY_TIMEOUT_S} s")
            try:
                for line in (proc / "maps").read_text().splitlines():
                    fields = line.split(None, 5)
                    if len(fields) == 6 and fields[5].startswith("/"):
                        seen.add(fields[5])
                for fd in (proc / "fd").iterdir():
                    with contextlib.suppress(OSError):
                        seen.add(os.readlink(fd))
            except OSError:
                pass  # the process exited between polls
            time.sleep(0.002)
        if process.returncode != 0:
            raise SystemExit(f"inventory launch failed with exit status {process.returncode}")
    return regular_files(seen | {str(binary.resolve()), str(doc.resolve())})


def eviction_set(observed: list[Path]) -> list[Path]:
    """Widen the observed files to cover reads the poll can miss.

    Adds every regular file beside an observed file, and everything under the
    data, cache and module directories GTK, GLib, fontconfig and GPU drivers
    read at startup. Evicting more than the launch needs only makes the cold
    result harsher.
    """
    names = {str(path) for path in observed}
    for parent in {path.parent for path in observed}:
        with contextlib.suppress(OSError):
            names.update(entry.path for entry in os.scandir(parent))
    home = Path.home()
    data_dirs = [Path(d) for d in os.environ.get("XDG_DATA_DIRS", "/usr/local/share:/usr/share").split(":") if d]
    data_dirs.append(Path(os.environ.get("XDG_DATA_HOME") or home / ".local/share"))
    cache_home = Path(os.environ.get("XDG_CACHE_HOME") or home / ".cache")
    roots = [*(d / sub for d in data_dirs for sub in SHARED_DATA_DIRS),
             *(cache_home / sub for sub in USER_CACHE_DIRS), *map(Path, SYSTEM_DIRS)]
    for root in roots:
        for directory, _, filenames in os.walk(root):
            names.update(os.path.join(directory, name) for name in filenames)
            if len(names) > MAX_EVICTION_FILES:
                raise SystemExit(f"eviction set exceeds {MAX_EVICTION_FILES} files")
    return regular_files(names)


def total_bytes(files: list[Path]) -> int:
    size = 0
    for path in files:
        with contextlib.suppress(OSError):
            size += path.stat().st_size
    return size


def regular_files(paths) -> list[Path]:
    files = set()
    for name in paths:
        if not name.startswith("/") or name.endswith(" (deleted)"):
            continue
        with contextlib.suppress(OSError):
            if stat.S_ISREG(os.stat(name).st_mode):
                files.add(Path(name))
    return sorted(files)


def evict_files(files: list[Path]) -> dict:
    """Drop clean, unmapped page-cache pages of each file without root."""
    evicted = failed = size = 0
    for path in files:
        try:
            fd = os.open(path, os.O_RDONLY)
        except OSError:
            failed += 1
            continue
        try:
            os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)
            size += os.fstat(fd).st_size
            evicted += 1
        except OSError:
            failed += 1
        finally:
            os.close(fd)
    return {"files": evicted, "failed": failed, "bytes": size}


def spread(values: list[float]) -> dict:
    if not values:
        return {"min": 0.0, "median": 0.0, "max": 0.0}
    return {
        "min": round(min(values), 2),
        "median": round(statistics.median(values), 2),
        "max": round(max(values), 2),
    }


def target_report(mode: str, profile: str, values: list[float], cold: bool = False) -> dict:
    """Compare proxies with D-016 references without asserting compliance.

    All three accepted profiles include the 5 MiB prose fixture. No current
    mode verifies presentation; launch is an in-process pipeline, window-launch
    uses warm caches, and jump-frame does not verify an off-screen destination.
    """
    if profile not in PROFILES:
        raise ValueError(f"Unknown D-016 profile: {profile}")
    if cold and mode != "window-launch":
        raise ValueError(f"Cold reporting covers window-launch only, not {mode}")
    target = JUMP if mode == "jump-frame" else COLD_LAUNCH if cold else WARM_LAUNCH
    relaunch = mode == "window-relaunch"
    notes = {
        "launch": "File read through core session and render-plan build; excludes process startup and presentation. No warm or cold launch verdict.",
        "window-launch": "Process spawn through GTK after-paint after source publication; content realization and compositor presentation unverified. Warm cache, not cold launch.",
        "jump-frame": "Last outline activation through GTK after-paint; target visibility and off-screen movement unverified.",
        "window-relaunch": "Process spawn with a saved mid-document position through GTK after-paint; the restored top fragment and selection are checked at that paint. Compositor presentation unverified. Warm cache, not cold launch.",
    }
    if cold:
        notes[mode] = ("Process spawn through GTK after-paint after evicting the app's own file set "
                       "with posix_fadvise(DONTNEED) before each run, with no warm-up. Pages that other "
                       "processes map stay resident; this is application-cold, not a system-wide "
                       "cold cache. Content realization and compositor presentation unverified.")
    if mode == "jump-frame" and profile == "long-lines-1mib":
        notes[mode] += " This fixture has one heading at byte zero; activation is not an off-screen jump."
    comparable = mode in ("window-launch", "window-relaunch") or (mode == "jump-frame" and profile != "long-lines-1mib")
    return {
        "metric_kind": "application_cold_launch_frame_proxy" if cold else {
                        "launch": "in_process_pipeline", "window-launch": "warm_launch_frame_proxy",
                        "window-relaunch": "warm_relaunch_frame_proxy",
                        "jump-frame": "outline_activation_frame_proxy"}[mode],
        "d016_profile": profile,
        "target_ms": target if mode != "launch" else None,
        "reference_warm_launch_target_ms": WARM_LAUNCH,
        "reference_cold_launch_target_ms": COLD_LAUNCH,
        "meets_target": None,
        "proxy_within_target": max(values) <= target if comparable else None,
        "target_note": notes[mode],
    }


def prepare_relaunch(binary: Path, doc: Path) -> None:
    """Save a mid-document position for window-relaunch runs.

    Uses MARKDOWN_RESTORATION_PATH when set; otherwise a temporary store that
    keeps the user's own restoration file untouched. The relaunch probe reads
    it and keeps its own saves in memory, so every run restores the same place.
    """
    if "MARKDOWN_RESTORATION_PATH" not in os.environ:
        store = Path(tempfile.mkdtemp(prefix="markdown-relaunch-")) / "restoration.json"
        os.environ["MARKDOWN_RESTORATION_PATH"] = str(store)
    run_measure(binary, "relaunch-prepare", doc)


def verified_jump_sample(row: dict) -> None:
    """Fail the whole series if any process lacks faithful off-screen movement."""
    fields = ("initial_text_matches_plan", "target_after_visible", "long_line_after_visible",
              "target_text_matches_plan", "long_line_text_matches_plan", "selection_preserved")
    if not (all(row.get(key) is True for key in fields)
            and row.get("target_before_visible") is False
            and row.get("long_line_before_visible") is False
            and row.get("initial_visible_text_rows", 0) > 0
            and row.get("initial_bound_text_rows", 0) >= row["initial_visible_text_rows"]
            and row.get("target_fragment", 0) > 0
            and row.get("long_line_fragment") == row["target_fragment"] + 1
            and isinstance(row.get("jump_verified_ms"), (float, int))
            and 0 <= row["jump_verified_ms"] < 15_000):
        raise SystemExit("jump-verified sample lacks verified off-screen long-line movement")


def measure_verified_jump(binary: Path, doc: Path, configuration: str) -> dict:
    original = doc.read_bytes()
    with tempfile.TemporaryDirectory(prefix="markdown-jump-verified-") as directory:
        derived = Path(directory) / "long-lines-derived-offscreen.md"
        derived.write_bytes(original + b"\n\n## Distant target\n\n" + b"y" * 131071 + b"\n")
        fixture_hash = hashlib.sha256(derived.read_bytes()).hexdigest()
        rows = []
        for _ in range(5):
            row = run_measure(binary, "jump-verified", derived)
            verified_jump_sample(row)
            rows.append(row)
    values = [row["jump_verified_ms"] for row in rows]
    return {
        "profile": "long-lines-derived-offscreen",
        "source_profile": "long-lines-1mib",
        "configuration": configuration,
        "runs": 5,
        "metric_kind": "verified_offscreen_long_line_frame_proxy",
        "d016_profile": None,
        "meets_target": None,
        "reference_jump_target_ms": JUMP,
        "proxy_within_reference": max(values) <= JUMP,
        "jump_verified_ms": spread(values),
        "binary_sha256": hashlib.sha256(binary.read_bytes()).hexdigest(),
        "source_fixture_sha256": hashlib.sha256(original).hexdigest(),
        "fixture_sha256": fixture_hash,
        "samples": rows,
        "target_note": "Derived fixture; outline activation through GTK after-paint with mapped matching heading and long-line text. Compositor presentation unverified; no D-016 compliance verdict.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "mode",
        choices=["launch", "window-launch", "window-launch-trace", "window-relaunch",
                 "window-relaunch-trace", "jump-frame", "jump-verified", "repeated", "interaction", "refresh"],
    )
    parser.add_argument("--configuration", choices=["debug", "release", "Debug", "Release"], default="release")
    parser.add_argument("--profile", action="append", choices=PROFILES)
    parser.add_argument("--runs", type=int, default=5, help="launches per profile")
    parser.add_argument("--count", type=int, default=20, help="repeated loads")
    parser.add_argument("--cold", action="store_true",
                        help="evict the app's own files from the page cache before each launch (no root)")
    args = parser.parse_args()
    if args.runs < 1 or args.count < 1:
        parser.error("--runs and --count must be positive")
    if args.cold and args.mode not in ("window-launch", "window-launch-trace"):
        parser.error("--cold supports only window-launch and window-launch-trace")

    if args.mode == "jump-verified":
        if args.profile and args.profile != ["long-lines-1mib"]:
            parser.error("jump-verified supports only --profile long-lines-1mib")
        if args.runs != 5:
            parser.error("jump-verified requires five fresh processes (--runs 5)")
        binary = app_binary(args.configuration)
        print(json.dumps(measure_verified_jump(binary, profile_path("long-lines-1mib"), args.configuration), indent=2))
        return
    binary = app_binary(args.configuration)
    profiles = args.profile or PROFILES

    for name in profiles:
        doc = profile_path(name)
        if args.mode == "launch":
            # Warm up cache once
            _ = run_measure(binary, "launch", doc)
            rows = [run_measure(binary, "launch", doc) for _ in range(args.runs)]
            pipeline = [r["pipeline_ms"] for r in rows]
            parse = [r["parse_ms"] for r in rows]
            plan = [r["plan_ms"] for r in rows]
            out = {
                "profile": name,
                "configuration": args.configuration,
                "runs": args.runs,
                "pipeline_ms": spread(pipeline),
                "parse_ms": spread(parse),
                "plan_ms": spread(plan),
                **target_report("launch", name, pipeline),
                "peak_rss_kib": spread([float(r["peak_rss_kib"]) for r in rows]),
            }
            print(json.dumps(out, indent=2))
        elif args.mode in ("window-launch", "window-launch-trace",
                           "window-relaunch", "window-relaunch-trace"):
            relaunch = args.mode.startswith("window-relaunch")
            traced = args.mode.endswith("-trace")
            if relaunch:
                prepare_relaunch(binary, doc)
            if args.cold:
                # The inventory launches also warm everything; each run evicts first.
                observed = inventory_files(binary, args.mode, doc)
                files = eviction_set(observed)
            else:
                _ = run_measure_usage(binary, args.mode, doc)
            rows, evictions = [], []
            for _ in range(args.runs):
                if args.cold:
                    evictions.append(evict_files(files))
                t0 = time.clock_gettime(time.CLOCK_MONOTONIC)
                r = run_measure_usage(binary, args.mode, doc)
                r["spawn_to_after_paint_ms"] = (r["after_paint_monotonic_s"] - t0) * 1000.0
                if relaunch and r.get("restored_selection_matches") is not True:
                    raise SystemExit(f"{args.mode} first paint did not show the saved position")
                if traced:
                    # Rust milestones start inside the probe, after runtime/ABI startup.
                    # Add the external prefix to partition the full spawn-to-callback interval.
                    if not (r.get("visible_text_matches_plan") is True
                            and r.get("visible_text_rows", 0) > 0
                            and r.get("bound_text_rows", 0) >= r["visible_text_rows"]):
                        raise SystemExit("window-launch-trace frame has no verified matching viewport text")
                    stages = r["trace_stage_ms"]
                    prefix = r["spawn_to_after_paint_ms"] - sum(stages.values())
                    r["trace_stage_ms"] = {"spawn_to_probe": prefix, **stages}
                rows.append(r)
            frame_times = [r["spawn_to_after_paint_ms"] for r in rows]
            out = {
                "profile": name,
                "configuration": args.configuration,
                "runs": args.runs,
                "spawn_to_after_paint_ms": spread(frame_times),
                **target_report("window-relaunch" if relaunch else "window-launch", name, frame_times,
                                cold=args.cold),
                "peak_rss_kib": spread([float(r["peak_rss_kib"]) for r in rows]),
                "cache": "application-cold" if args.cold else "warm",
                "major_faults": [r["major_faults"] for r in rows],
                "block_input_ops": [r["block_input_ops"] for r in rows],
            }
            if args.cold:
                out["cache_treatment"] = {
                    "method": ("posix_fadvise(POSIX_FADV_DONTNEED) before each run on the files launches "
                               "were seen to map or hold open, their sibling files, and GTK/GLib/"
                               "fontconfig/GPU data, cache and module directories"),
                    "observed_files": len(observed),
                    "observed_bytes": total_bytes(observed),
                    "evicted_set_files": len(files),
                    "evicted_set_bytes": total_bytes(files),
                    "per_run": evictions,
                }
            if relaunch:
                out["restored_positions"] = [{key: r[key] for key in (
                    "restored_top_fragment", "saved_top_fragment", "restored_selection_matches")}
                                             for r in rows]
            if traced:
                out["target_note"] = (
                    f"{'Application-cold' if args.cold else 'Warm'} process spawn through GTK "
                    "after-paint; mapped viewport text is checked "
                    "after the timestamp. See per-run observations. Compositor presentation "
                    "is unverified; no D-012/D-016 compliance verdict.")
                if args.cold:
                    out["target_note"] += (" The app's own file set is evicted before each run; "
                                           "pages other processes map stay resident, so this is "
                                           "not a system-wide cold cache.")
                out.update({
                    "binary_sha256": hashlib.sha256(binary.read_bytes()).hexdigest(),
                    "fixture_sha256": hashlib.sha256(doc.read_bytes()).hexdigest(),
                    "trace_stage_ms": {key: spread([r["trace_stage_ms"][key] for r in rows])
                                       for key in rows[0]["trace_stage_ms"]},
                    "content_observations": [{key: r[key] for key in (
                        "bound_text_rows", "visible_text_rows", "visible_text_matches_plan")}
                                             for r in rows],
                    "samples": rows,
                })
            print(json.dumps(out, indent=2))
        elif args.mode == "jump-frame":
            rows = [run_measure(binary, "jump-frame", doc) for _ in range(args.runs)]
            jumps = [r["jump_frame_ms"] for r in rows]
            out = {
                "profile": name,
                "configuration": args.configuration,
                "runs": args.runs,
                "jump_frame_ms": spread(jumps),
                **target_report("jump-frame", name, jumps),
            }
            print(json.dumps(out, indent=2))
        elif args.mode == "repeated":
            res = run_measure(binary, f"repeated={args.count}", doc)
            loads = res.get("loads_data", [])
            times = [l["elapsed_ms"] for l in loads]
            rss = [l["retained_rss_mib"] for l in loads]
            trimmed = [l["trimmed_rss_mib"] for l in loads]
            out = {
                "profile": name,
                "configuration": args.configuration,
                "loads": res["loads"],
                "baseline_rss_mib": res["baseline_rss_mib"],
                "final_rss_mib": res["final_rss_mib"],
                "elapsed_ms": spread(times),
                "retained_rss_mib": spread(rss),
                "trimmed_rss_mib": spread(trimmed),
            }
            print(json.dumps(out, indent=2))
        elif args.mode == "interaction":
            res = run_measure(binary, "interaction", doc)
            out = {
                "profile": name,
                "configuration": args.configuration,
                "jump_targets": res["jump_targets"],
                "outline_resolve_times_ms": res.get("outline_resolve_times_ms", []),
                "outline_resolve_max_ms": res.get("outline_resolve_max_ms", 0.0),
                "copy_slice_ms": res["copy_slice_ms"],
                "clip_write_ms": res["clip_write_ms"],
                "copy_source_bytes": res["copy_source_bytes"],
                "copy_text_chars": res["copy_text_chars"],
                "clip_ok": res.get("clip_ok", True),
                "clipboard_skipped": res.get("clipboard_skipped", False),
                "copy_verified": res["copy_verified"],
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
