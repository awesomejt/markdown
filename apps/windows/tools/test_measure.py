"""Launch trace rejection checks; no Windows UI or build is needed."""
import copy
import io
import json
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import measure
from measure import LOAD_MARKS, STARTUP_MARKS, TRACE_MARKS, trace_offsets, ui_cpu_ms, validate_window_row

# Root Loaded, then open (WIN-003A proxy).
WINDOW_ORDER = STARTUP_MARKS + ("on_launched_returned", "root_size_changed", "root_loaded") + LOAD_MARKS + ("first_rendering",)


def trace_row(marks: dict[str, int]) -> dict:
    return {
        "trace": {"marks_qpc": marks,
                  "mark_hits": {name: 1 for name in TRACE_MARKS},
                  "durations_ms": {"core_parse": 1, "core_encode": 2, "host_copy": 3}},
        "qpc_frequency": 1000, "presented_qpc": 150,
    }


def external_marks() -> dict[str, int]:
    """Production path: loading starts after core validation, before the window exists."""
    marks = {name: 100 + i for i, name in enumerate(STARTUP_MARKS)}  # window_activated = 108
    marks.update({name: 103 + i for i, name in enumerate(LOAD_MARKS[:7])})  # plan_finished = 109
    marks.update(install_started=115, install_finished=116, on_launched_returned=110,
                 root_size_changed=111, root_loaded=112, first_rendering=113)
    return marks


class TraceTests(unittest.TestCase):
    def setUp(self):
        self.row = trace_row({name: 100 + i for i, name in enumerate(WINDOW_ORDER)})

    def test_offsets_use_parent_spawn_clock(self):
        self.assertEqual(trace_offsets(self.row, 90)["main"], 10)
        self.assertEqual(trace_offsets(self.row, 90)["install_finished"], 30)

    def test_external_path_may_load_alongside_window_startup(self):
        row = trace_row(external_marks())
        self.assertEqual(trace_offsets(row, 90, "external-launch-trace")["read_started"], 14)
        # The Loaded-first proxy order does not accept an open before root Loaded.
        with self.assertRaisesRegex(ValueError, "causal order"):
            trace_offsets(row, 90)

    def test_external_load_cannot_precede_validation_or_install_before_window(self):
        for name, value in (("open_requested", 101), ("install_started", 107)):
            marks = external_marks()
            marks[name] = value
            with self.assertRaisesRegex(ValueError, "causal order"):
                trace_offsets(trace_row(marks), 90, "external-launch-trace")

    def test_first_frame_marks_must_follow_activation_and_return(self):
        for name, value in (("first_rendering", 107), ("root_size_changed", 151)):
            marks = external_marks()
            marks[name] = value
            with self.assertRaisesRegex(ValueError, "first-frame marks"):
                trace_offsets(trace_row(marks), 90, "external-launch-trace")
        marks = external_marks()
        marks["on_launched_returned"] = 114
        with self.assertRaisesRegex(ValueError, "preceded the return"):
            trace_offsets(trace_row(marks), 90, "external-launch-trace")

    def test_ui_cpu_uses_marking_thread_cycles_and_calibration(self):
        self.row["trace"]["thread_cycles"] = {name: 1000 * i for i, name in enumerate(WINDOW_ORDER)}
        self.row["trace"]["cycles_per_ms"] = 500
        cpu = ui_cpu_ms(self.row)
        self.assertEqual(len(cpu), len(measure.UI_CPU_INTERVALS))
        self.assertEqual(cpu["main->com_initialized"], 6)
        self.assertEqual(cpu["window_activated->on_launched_returned"], 2)
        self.row["trace"]["cycles_per_ms"] = 0
        with self.assertRaisesRegex(ValueError, "calibration"):
            ui_cpu_ms(self.row)
        self.row["trace"]["cycles_per_ms"] = 500
        del self.row["trace"]["thread_cycles"]["root_loaded"]
        with self.assertRaisesRegex(ValueError, "invalid UI cycles"):
            ui_cpu_ms(self.row)

    def test_incomplete_trace_is_rejected(self):
        del self.row["trace"]["marks_qpc"]["core_callback"]
        with self.assertRaisesRegex(ValueError, "missing marks.*core_callback"):
            trace_offsets(self.row, 90)

    def test_missing_duration_has_an_actionable_error(self):
        del self.row["trace"]["durations_ms"]["core_encode"]
        with self.assertRaisesRegex(ValueError, "missing durations.*core_encode"):
            trace_offsets(self.row, 90)

    def test_duplicate_or_missing_hit_counts_are_rejected(self):
        self.row["trace"]["mark_hits"]["core_callback"] = 2
        with self.assertRaisesRegex(ValueError, "exactly once.*core_callback"):
            trace_offsets(self.row, 90)
        del self.row["trace"]["mark_hits"]["core_callback"]
        with self.assertRaisesRegex(ValueError, "exactly once.*core_callback"):
            trace_offsets(self.row, 90)

    def test_invalid_clock_order_is_rejected(self):
        for name, value in (("read_started", 1), ("install_finished", 200)):
            row = copy.deepcopy(self.row)
            row["trace"]["marks_qpc"][name] = value
            with self.assertRaises(ValueError):
                trace_offsets(row, 90)
        with self.assertRaises(ValueError):
            trace_offsets(self.row, 110)

    def test_invalid_frequency_or_duration_is_rejected(self):
        self.row["qpc_frequency"] = 0
        with self.assertRaises(ValueError):
            trace_offsets(self.row, 90)
        self.row["qpc_frequency"] = 1000
        self.row["trace"]["durations_ms"]["core_parse"] = -1
        with self.assertRaises(ValueError):
            trace_offsets(self.row, 90)


class ViewportTests(unittest.TestCase):
    def setUp(self):
        self.row = {
            "fragments": 100,
            "launch_viewport": self.viewport(0),
            "launch_io": {"hard_faults": 0, "read_bytes": 4096, "read_operations": 2},
            "jumps": [dict(self.viewport(index), name=name,
                           offscreen_before=True, elapsed_ms=35)
                      for name, index in (("end", 99), ("start", 0), ("middle", 50))],
        }

    @staticmethod
    def viewport(index):
        return {"target_index": index, "visible_first_index": max(0, index - 2),
                "visible_last_index": index + 2, "row_bound": True,
                "expected_text_characters": 10, "observed_text_characters": 10,
                "correct": True, "visible": True, "text_matches": True}

    def test_verified_targets_are_accepted(self):
        validate_window_row(self.row, "jump-frame")
        validate_window_row(self.row, "window-launch")

    def test_missing_or_invalid_launch_io_is_rejected(self):
        for value in (None, {"hard_faults": -1, "read_bytes": 0, "read_operations": 0},
                      {"hard_faults": 1.5, "read_bytes": 0, "read_operations": 0}):
            row = copy.deepcopy(self.row)
            if value is None:
                del row["launch_io"]
            else:
                row["launch_io"] = value
            with self.assertRaisesRegex(ValueError, "storage-read evidence"):
                validate_window_row(row, "external-launch")

    def test_bound_rows_alone_do_not_prove_viewport(self):
        del self.row["launch_viewport"]
        self.row["realized_rows"] = 100
        with self.assertRaisesRegex(ValueError, "visible text"):
            validate_window_row(self.row, "window-launch")

    def test_stale_wrong_or_invisible_text_is_rejected(self):
        # A viewport range that excludes the target is the independent wrong-target signal.
        for key, value in (("visible_first_index", 1), ("visible_last_index", -1),
                           ("visible_first_index", -1), ("text_matches", False),
                           ("visible", False), ("row_bound", False), ("correct", False),
                           ("expected_text_characters", 0), ("observed_text_characters", 9),
                           ("expected_text_characters", True), ("visible_first_index", False),
                           ("visible_last_index", 2.0), ("target_index", False)):
            row = copy.deepcopy(self.row)
            row["launch_viewport"][key] = value
            with self.assertRaisesRegex(ValueError, "visible text"):
                validate_window_row(row, "window-launch")

    def test_all_named_distant_targets_are_required(self):
        for index in range(3):
            for key, value in (("name", "other"), ("offscreen_before", False),
                               ("visible_first_index", 100), ("target_index", -1),
                               ("text_matches", False), ("visible", False)):
                row = copy.deepcopy(self.row)
                row["jumps"][index][key] = value
                with self.assertRaises(ValueError):
                    validate_window_row(row, "jump-frame")
        self.row["jumps"].pop()
        with self.assertRaisesRegex(ValueError, "end/start/middle"):
            validate_window_row(self.row, "jump-frame")

    def test_invalid_jump_timings_are_rejected(self):
        for value in (-1, float("nan"), float("inf"), None, True):
            row = copy.deepcopy(self.row)
            row["jumps"][0]["elapsed_ms"] = value
            with self.assertRaisesRegex(ValueError, "elapsed_ms"):
                validate_window_row(row, "jump-frame")


def scroll_row(mode="scroll-page"):
    kind = "page" if mode == "scroll-page" else "wheel"
    return {"mode": mode, "scroll": {
        "input_kind": kind, "target_distance_dip": 6000, "start_offset_dip": 12,
        "end_offset_dip": 6012, "elapsed_ms": 122, "input_events": 8,
        "received_input_events": 8 if kind == "wheel" else None,
        "rendering_intervals_ms": [16.0, 17.0, 34.0], "offset_samples_dip": [12, 1800, 4200, 6012],
        "first_visible_start": 0, "first_visible_end": 44, "final_viewport_verified": True,
        "realized_peak": 22, "rows_bound": 30, "rows_unbound": 17,
        "dwm": {"available": True, "hresult": 0, "refresh_hz": 60, "composed_frames": 7, "refreshes": 8},
    }}


class ScrollPacingTests(unittest.TestCase):
    def test_mostly_dropped_wheel_runs_are_rejected(self):
        for received in (1, 89, 90, 100):
            row = scroll_row("scroll-wheel")
            row["scroll"]["input_events"] = 100
            row["scroll"]["received_input_events"] = received
            if received < 90:
                with self.assertRaisesRegex(ValueError, "fewer than 90%"):
                    measure.validate_scroll_row(row, "scroll-wheel")
            else:
                measure.validate_scroll_row(row, "scroll-wheel")

    def test_missing_received_wheel_events_and_invalid_dwm_status_are_rejected(self):
        for received in (None, 0):
            row = scroll_row("scroll-wheel")
            row["scroll"]["received_input_events"] = received
            with self.assertRaisesRegex(ValueError, "received wheel"):
                measure.validate_scroll_row(row, "scroll-wheel")
        for evidence in ({"available": False, "hresult": 0},
                         {"available": False, "hresult": 0x88980090 - 0x100000000},
                         {"available": False, "hresult": 0x80070057 - 0x100000000},
                         {"available": True, "hresult": -1},
                         {"available": True, "hresult": 0, "refresh_hz": 60, "composed_frames": 0, "refreshes": 0}):
            row = scroll_row()
            row["scroll"]["dwm"] = evidence
            with self.assertRaisesRegex(ValueError, "DWM"):
                measure.validate_scroll_row(row, "scroll-page")

    def test_valid_page_and_wheel_rows_are_accepted(self):
        measure.validate_scroll_row(scroll_row(), "scroll-page")
        measure.validate_scroll_row(scroll_row("scroll-wheel"), "scroll-wheel")

    def test_stalled_or_malformed_scrolls_are_rejected(self):
        bad = [
            ("end_offset_dip", 5000, "target distance"),
            ("input_events", 0, "input events"),
            ("offset_samples_dip", [12, 1800, 1700, 6012], "rendering samples"),
            ("offset_samples_dip", [99, 1800, 4200, 6012], "rendering samples"),
            ("rendering_intervals_ms", [16, 0, 34], "rendering samples"),
            ("first_visible_end", 0, "final viewport"),
            ("final_viewport_verified", False, "final viewport"),
            ("rows_bound", 0, None),
        ]
        for key, value, error in bad:
            row = scroll_row()
            row["scroll"][key] = value
            if key == "rows_bound":
                row["scroll"]["rows_unbound"] = 0
                error = "churn"
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, error):
                measure.validate_scroll_row(row, "scroll-page")
        row = scroll_row()
        row["scroll"]["dwm"] = {"available": True, "hresult": 0}
        with self.assertRaisesRegex(ValueError, "DWM"):
            measure.validate_scroll_row(row, "scroll-page")
        # Timing counters are unavailable on some composition paths.  The HRESULT
        # still records that fact, without fabricating a zero-frame measurement.
        row = scroll_row()
        row["scroll"]["dwm"] = {"available": False, "hresult": -1}
        measure.validate_scroll_row(row, "scroll-page")

    def test_summary_contains_per_run_pooled_and_raw_evidence(self):
        first, second = scroll_row(), scroll_row()
        second["scroll"]["rendering_intervals_ms"] = [10, 20]
        second["scroll"]["offset_samples_dip"] = [12, 3000, 6012]
        summary = measure.scroll_summary("prose-1mib", "scroll-page", [first, second])
        self.assertEqual(summary["per_run_frame_ms"][0]["over_16_7_ms"], 2)
        self.assertEqual(summary["pooled_frame_ms"]["frames"], 5)
        self.assertEqual(summary["pooled_frame_ms"]["over_33_3_ms"], 1)
        self.assertEqual(summary["raw_rows"], [first, second])

    def test_main_warms_once_then_collects_five_scroll_runs(self):
        calls, output = [], io.StringIO()
        def sample(*args):
            calls.append(args[1])
            return scroll_row(args[1])
        with patch("sys.argv", ["measure.py", "scroll-wheel", "--profile", "prose-1mib"]), \
                patch.object(measure, "app_binary"), patch.object(measure, "profile_path"), \
                patch.object(measure, "run_measure", side_effect=sample), redirect_stdout(output):
            measure.main()
        row = json.loads(output.getvalue())
        self.assertEqual(calls, ["scroll-wheel"] * 6)
        self.assertEqual(row["runs"], 5)
        self.assertEqual(row["input_kind"], "wheel")


class ReportingTests(unittest.TestCase):
    def test_each_profile_and_jump_uses_maximum_against_its_own_target(self):
        calls = 0

        def sample(*args):
            nonlocal calls
            calls += 1
            # Every third row is over budget; a median-only check would miss it.
            slow = calls % 3 == 0
            return {"launch_to_frame_ms": 401 if slow else 390, "peak_rss_mib": 100,
                    "realized_rows": 20, "proxy": "frame proxy",
                    "jumps": [{"target_index": index, "elapsed_ms": value}
                              for index, value in ((99, 151 if slow else 140), (0, 40), (50, 60))]}

        output = io.StringIO()
        with patch("sys.argv", ["measure.py", "jump-frame", "--runs", "2"]), \
                patch.object(measure, "app_binary"), patch.object(measure, "profile_path"), \
                patch.object(measure, "run_measure", side_effect=sample), redirect_stdout(output):
            measure.main()
        decoder = json.JSONDecoder()
        remaining = output.getvalue().strip()
        rows = []
        while remaining:
            row, end = decoder.raw_decode(remaining)
            rows.append(row)
            remaining = remaining[end:].lstrip()
        self.assertEqual([row["profile"] for row in rows], measure.PROFILES)
        for row in rows:
            self.assertEqual(row["warm_launch_target_ms"], 400)
            self.assertFalse(row["frame_proxy_within_warm_target"])
            self.assertEqual(row["jump_target_ms"], 150)
            self.assertFalse(row["jumps"]["end"]["frame_proxy_within_target"])
            self.assertTrue(row["jumps"]["start"]["frame_proxy_within_target"])
            self.assertTrue(row["jumps"]["middle"]["frame_proxy_within_target"])

    def test_pipeline_comparison_does_not_claim_presentation(self):
        sample = {"pipeline_ms": 100, "parse_ms": 70, "plan_ms": 30, "peak_rss_kib": 1000}
        output = io.StringIO()
        with patch("sys.argv", ["measure.py", "launch", "--profile", "prose-5mib", "--runs", "1"]), \
                patch.object(measure, "app_binary"), patch.object(measure, "profile_path"), \
                patch.object(measure, "run_measure", return_value=sample), redirect_stdout(output):
            measure.main()
        row = json.loads(output.getvalue())
        self.assertEqual(row["target_ms"], 400)
        self.assertTrue(row["pipeline_within_warm_target"])
        self.assertFalse(row["presentation_measured"])
        self.assertNotIn("meets_target", row)

    def plan_rows(self, digests):
        rows = iter(digests)

        def sample(*args):
            return {"plan_ms": 130, "allocated_bytes": 64 * 1024 * 1024, "gc_pause_ms": 40,
                    "gc_gen0": 4, "gc_gen1": 3, "gc_gen2": 1, "fragments": 10, "runs": 20,
                    "accounted_bytes": 1000, "plan_sha256": next(rows)}

        output = io.StringIO()
        with patch("sys.argv", ["measure.py", "plan", "--profile", "prose-5mib", "--runs", "2"]),                 patch.object(measure, "app_binary"), patch.object(measure, "profile_path"),                 patch.object(measure, "run_measure", side_effect=sample), redirect_stdout(output):
            measure.main()
        return output.getvalue()

    def test_plan_summary_reports_allocation_and_one_digest(self):
        row = json.loads(self.plan_rows(["warmup", "a", "a"]))
        self.assertEqual(row["plan_ms"]["median"], 130)
        self.assertEqual(row["allocated_mib"]["max"], 64)
        self.assertEqual(row["gc_collections"], [[4, 3, 1], [4, 3, 1]])
        self.assertEqual(row["plan_sha256"], "a")
        self.assertIn("not process launch", row["target_note"])

    def test_plan_digest_change_between_runs_is_rejected(self):
        with self.assertRaises(SystemExit):
            self.plan_rows(["warmup", "a", "b"])

    def test_binary_override_skips_configuration_build(self):
        sample = {"pipeline_ms": 100, "parse_ms": 70, "plan_ms": 30, "peak_rss_kib": 1000}
        with patch("sys.argv", ["measure.py", "launch", "--profile", "prose-5mib", "--runs", "1",
                                "--binary", "other.exe"]),                 patch.object(measure, "app_binary") as configured, patch.object(measure, "profile_path"),                 patch.object(measure, "run_measure", return_value=sample) as run, redirect_stdout(io.StringIO()):
            measure.main()
        configured.assert_not_called()
        self.assertEqual(run.call_args.args[0], Path("other.exe"))


class ColdLaunchTests(unittest.TestCase):
    """WIN-003J application-cold series: eviction before every run and proof that it read storage."""

    def run_cold(self, cold_faults, argv=("external-launch", "--profile", "prose-1mib", "--runs", "2"),
                 warm_faults=(0, 0, 0)):
        events = []
        faults = iter(list(cold_faults) + list(warm_faults))
        page_reads = iter(range(0, 10_000, 100))

        def sample(binary, mode, doc):
            events.append(("launch", mode))
            return {"launch_to_frame_ms": 650 + len(events), "peak_rss_mib": 160, "proxy": "frame proxy",
                    "launch_io": {"hard_faults": next(faults), "read_bytes": 4096, "read_operations": 2}}

        def pages():
            value = next(page_reads)
            return value, value // 10

        output = io.StringIO()
        with patch("sys.argv", ["measure.py", *argv, "--cache", "cold"]), \
                patch.object(measure, "app_binary"), patch.object(measure, "profile_path"), \
                patch.object(measure, "launch_file_set", return_value=[]), \
                patch.object(measure, "evict", side_effect=lambda files: events.append(("evict",))), \
                patch.object(measure, "system_page_reads", side_effect=pages), \
                patch.object(measure, "run_measure", side_effect=sample), redirect_stdout(output):
            measure.main()
        return events, json.loads(output.getvalue())

    def test_every_cold_run_is_evicted_without_warmup_then_warm_series_follows(self):
        events, row = self.run_cold([1700, 1690])
        self.assertEqual(events, [("evict",), ("launch", "external-launch")] * 2 +
                         [("launch", "external-launch")] * 3)
        self.assertEqual(row["cold"]["samples_ms"], [652, 654])
        self.assertEqual(row["cold"]["hard_faults"], [1700, 1690])
        self.assertEqual(row["cold"]["system_page_reads"], [100, 100])
        self.assertEqual(row["warm"]["samples_ms"], [656, 657])
        self.assertEqual(row["warm"]["hard_faults"], [0, 0])
        self.assertEqual(row["cold_launch_target_ms"], 700)
        self.assertTrue(row["frame_proxy_within_cold_target"])
        self.assertIsNone(row["meets_target"])
        self.assertEqual(row["cold_hard_fault_floor"], 100)
        self.assertIn("not a post-boot", row["limits"].lower())

    def test_a_cold_run_without_storage_reads_is_not_reported(self):
        with self.assertRaises(SystemExit) as raised:
            self.run_cold([1700, 0])
        self.assertIn("do not report these as cold", str(raised.exception))

    def test_cold_runs_must_fault_far_above_the_warm_series(self):
        # A partly failed purge still faults on a few files; that is not a cold launch.
        for cold, warm in (([1700, 100], (0, 0, 0)), ([1700, 40], (0, 4, 2)), ([1700, 300], (0, 30, 1))):
            with self.subTest(cold=cold, warm=warm), self.assertRaises(SystemExit) as raised:
                self.run_cold(cold, warm_faults=warm)
            self.assertIn("runs [1]", str(raised.exception))
        _, row = self.run_cold([1700, 301], warm_faults=(0, 30, 1))
        self.assertEqual(row["cold_hard_fault_floor"], 300)

    def test_cold_cache_applies_only_to_launch_modes(self):
        with self.assertRaises(SystemExit), redirect_stdout(io.StringIO()), \
                patch("sys.stderr", io.StringIO()):
            self.run_cold([1], argv=("jump-frame",))

    def test_eviction_purges_image_then_data_section(self):
        calls = []
        with patch.object(measure, "_open_close", side_effect=lambda *args: calls.append(args)):
            measure.evict([Path("a.dll"), Path("b.md")])
        self.assertEqual(calls, [(Path("a.dll"), measure.FILE_WRITE_DATA, 0),
                                 (Path("a.dll"), measure.GENERIC_READ, measure.FILE_FLAG_NO_BUFFERING),
                                 (Path("b.md"), measure.FILE_WRITE_DATA, 0),
                                 (Path("b.md"), measure.GENERIC_READ, measure.FILE_FLAG_NO_BUFFERING)])

    def test_file_set_is_the_build_directory_plus_fixture(self):
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "en-us").mkdir()
            for name in ("Markdown.Windows.exe", "markdown_ffi.dll", "en-us/Strings.mui"):
                (root / name).write_bytes(b"x")
            doc = Path("fixture.md")
            files = measure.launch_file_set(root / "Markdown.Windows.exe", doc)
        self.assertEqual({p.name for p in files[:-1]}, {"Markdown.Windows.exe", "Strings.mui", "markdown_ffi.dll"})
        self.assertEqual(files[-1], doc)


def restore_marks() -> dict[str, int]:
    """Restored session: the load starts in OnLaunched, after window activation."""
    marks = {name: 100 + i for i, name in enumerate(STARTUP_MARKS)}  # window_activated = 108
    marks.update({name: 109 + i for i, name in enumerate(LOAD_MARKS)})  # install_finished = 117
    marks.update(on_launched_returned=110, root_size_changed=111, root_loaded=112, first_rendering=113)
    return marks


class RestoreLaunchTests(unittest.TestCase):
    """WIN-003K restored-session relaunch: seeded state, verified top row and paired reporting."""

    def setUp(self):
        self.doc = Path("fixture.md").resolve()
        self.state = json.dumps({"version": 3, "windows": [{"file_path": str(self.doc), "top_anchor": "AAE="}]})
        self.seed = {"mode": "restore-seed", "position": "deep", "fragments": 1000, "top_index": 900,
                     "seed_viewport": dict(ViewportTests.viewport(900), visible_first_index=900)}

    def test_restored_load_follows_window_activation(self):
        row = trace_row(restore_marks())
        self.assertEqual(trace_offsets(row, 90, "restore-launch-trace")["read_started"], 20)
        for name, value in (("open_requested", 107), ("read_started", 108)):
            marks = restore_marks()
            marks[name] = value
            with self.assertRaisesRegex(ValueError, "causal order"):
                trace_offsets(trace_row(marks), 90, "restore-launch-trace")

    def test_restored_top_fragment_must_be_the_first_visible_row(self):
        row = {"fragments": 1000, "launch_viewport": dict(ViewportTests.viewport(900), visible_first_index=900),
               "launch_io": {"hard_faults": 0, "read_bytes": 0, "read_operations": 0}}
        validate_window_row(row, "restore-launch", 900)
        row["launch_viewport"]["visible_first_index"] = 899
        with self.assertRaisesRegex(ValueError, "top row"):
            validate_window_row(row, "restore-launch", 900)
        # Visible but not at the top is enough for a fresh launch only.
        row["launch_viewport"] = ViewportTests.viewport(0)
        with self.assertRaisesRegex(ValueError, "fragment 900"):
            validate_window_row(row, "restore-launch", 900)

    def test_seed_must_verify_and_save_one_window_for_the_document(self):
        self.assertEqual(measure.validate_seed(self.seed, self.state, self.doc, "deep"), self.state)
        bad_rows = [dict(self.seed, top_index=100), dict(self.seed, position="start"),
                    dict(self.seed, top_index=1000),
                    dict(self.seed, seed_viewport=dict(self.seed["seed_viewport"], visible_first_index=899))]
        for row in bad_rows:
            with self.subTest(row=row), self.assertRaises(ValueError):
                measure.validate_seed(row, self.state, self.doc, "deep")
        other = json.dumps({"windows": [{"file_path": str(Path("other.md").resolve()), "top_anchor": "AAE="}]})
        for saved in (None, other, json.dumps({"windows": [{"file_path": str(self.doc), "top_anchor": ""}]}),
                      json.dumps({"windows": []})):
            with self.subTest(saved=saved), self.assertRaises(ValueError):
                measure.validate_seed(self.seed, saved, self.doc, "deep")

    def run_restore(self, argv):
        calls = []

        def sample(binary, mode, arg, *, extra=(), restoration=None):
            calls.append((mode, str(arg), extra, restoration))
            if mode == "restore-seed":
                return dict(self.seed, position=extra[0], restoration=self.state)
            return {"launch_to_frame_ms": 300 + len(calls), "peak_rss_mib": 160, "realized_rows": 12,
                    "proxy": "frame proxy"}

        output = io.StringIO()
        with patch("sys.argv", ["measure.py", *argv]), patch.object(measure, "app_binary"),                 patch.object(measure, "profile_path", return_value=self.doc),                 patch.object(measure, "run_measure", side_effect=sample), redirect_stdout(output):
            measure.main()
        decoder, text, rows = json.JSONDecoder(), output.getvalue(), []
        while text.strip():
            row, end = decoder.raw_decode(text.lstrip())
            rows.append(row)
            text = text.lstrip()[end:]
        return calls, rows

    def test_seeded_relaunch_runs_beside_external_launch_without_a_document_argument(self):
        calls, rows = self.run_restore(["restore-launch", "--profile", "prose-1mib", "--runs", "2",
                                        "--position", "deep"])
        self.assertEqual(calls[0], ("restore-seed", str(self.doc), ("deep",), None))
        self.assertEqual(calls[1:4], [("restore-launch", "900", (), self.state)] * 3)
        self.assertEqual(calls[4:], [("external-launch", str(self.doc), (), None)] * 3)
        (row,) = rows
        self.assertEqual(row["restored_top_index"], 900)
        self.assertEqual(row["samples_ms"], [303, 304])
        self.assertEqual(row["external_samples_ms"], [306, 307])
        self.assertEqual(row["warm_launch_target_ms"], 400)
        self.assertTrue(row["frame_proxy_within_warm_target"])
        self.assertIsNone(row["meets_target"])

    def test_both_positions_are_measured_by_default(self):
        _, rows = self.run_restore(["restore-launch", "--profile", "prose-1mib", "--runs", "1"])
        self.assertEqual([row["position"] for row in rows], ["start", "deep"])

    def test_position_applies_only_to_restore_modes(self):
        with self.assertRaises(SystemExit), patch("sys.stderr", io.StringIO()):
            self.run_restore(["external-launch", "--position", "deep"])


def memory_sample(cycle: int, private: int = 100 << 20, heap: int = 1 << 20, handles: int = 1100,
                  released: bool = True) -> dict:
    entry = {"cycle": cycle, "windows": 1, "private_bytes": private, "working_set_bytes": private + (8 << 20),
             "gc_heap_bytes": heap, "gc_committed_bytes": heap + 4096, "handles": handles,
             "gdi_objects": 16, "user_objects": 46, "core_sessions": 0, "core_jobs": 0, "core_snapshots": 0}
    if cycle:
        entry.update(window_collected=released, reader_collected=released, loader_collected=released)
    return entry


def memory_row(cycles: int = 20, grow_private: int = 0) -> dict:
    document = [dict(memory_sample(i, private=(100 << 20) + i * grow_private), open_generation=1,
                     reload_generation=1, cycle_ms=450.0) for i in range(1, cycles + 1)]
    return {"mode": "window-memory", "cycles": cycles, "fragments": 42, "baseline": memory_sample(0),
            "document_cycles": document, "window_cycles": [memory_sample(i) for i in range(1, cycles + 1)],
            "idle_point": "forced"}


class WindowMemoryTests(unittest.TestCase):
    def test_valid_row_is_flat(self):
        row = memory_row()
        measure.validate_memory_row(row, 20)
        summary = measure.memory_summary("prose-1mib", row)
        self.assertEqual(summary["growing"], [])
        self.assertEqual(summary["document_cycles"]["private_bytes"]["slope_per_cycle"], 0)

    def test_growth_after_warmup_is_flagged(self):
        summary = measure.memory_summary("prose-1mib", memory_row(grow_private=5 << 20))
        self.assertEqual(summary["growing"], ["private_bytes"])
        self.assertEqual(summary["steps"], [])
        self.assertEqual(summary["document_cycles"]["private_bytes"]["slope_per_cycle"], 5 << 20)
        self.assertEqual(summary["document_cycles"]["private_bytes"]["second_half_slope_per_cycle"], 5 << 20)

    def test_second_half_slope_separates_a_step_from_growth(self):
        row = memory_row()
        for entry in row["document_cycles"][8:]:
            entry["private_bytes"] += 40 << 20
        summary = measure.memory_summary("prose-5mib", row)
        metric = summary["document_cycles"]["private_bytes"]
        self.assertFalse(metric["growing"])
        self.assertTrue(metric["step"])
        self.assertEqual(metric["second_half_slope_per_cycle"], 0)
        self.assertEqual((summary["growing"], summary["steps"]), ([], ["private_bytes"]))

    def test_warmup_growth_is_not_a_leak(self):
        row = memory_row()
        for entry in row["document_cycles"][:measure.MEMORY_WARMUP]:
            entry["private_bytes"] -= 20 << 20
        self.assertEqual(measure.memory_summary("prose-1mib", row)["growing"], [])

    def test_slope_is_least_squares(self):
        self.assertEqual(measure.slope([1, 3, 5, 7]), 2)
        self.assertEqual(measure.slope([4, 6, 4, 6]), 0.4)
        with self.assertRaises(ValueError):
            measure.slope([1])

    def test_rejects_uncollected_window(self):
        row = memory_row()
        row["window_cycles"][7]["reader_collected"] = False
        with self.assertRaisesRegex(ValueError, "not collected"):
            measure.validate_memory_row(row, 20)

    def test_rejects_live_core_handles_or_extra_windows(self):
        for name, value in (("core_snapshots", 1), ("windows", 2)):
            row = memory_row()
            row["document_cycles"][3][name] = value
            with self.assertRaises(ValueError):
                measure.validate_memory_row(row, 20)

    def test_rejects_missing_reload_or_short_series(self):
        row = memory_row()
        row["document_cycles"][0]["reload_generation"] = 0
        with self.assertRaisesRegex(ValueError, "reloaded"):
            measure.validate_memory_row(row, 20)
        row = memory_row()
        row["window_cycles"].pop()
        with self.assertRaisesRegex(ValueError, "expected 20"):
            measure.validate_memory_row(row, 20)
        with self.assertRaisesRegex(ValueError, "requested cycles"):
            measure.validate_memory_row(memory_row(), 21)

    def test_main_requires_twenty_cycles(self):
        with patch("sys.argv", ["measure.py", "window-memory", "--count", "19"]),                 redirect_stdout(io.StringIO()), self.assertRaises(SystemExit),                 patch("sys.stderr", io.StringIO()):
            measure.main()


if __name__ == "__main__":
    unittest.main()
