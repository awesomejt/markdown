#!/usr/bin/env python3
"""Regression checks for Linux measurement reporting (no graphical session needed)."""
import contextlib
import copy
import io
import json
import hashlib
import tempfile
import unittest
from unittest.mock import patch

import measure


def usage(rows):
    """Rows as run_measure_usage returns them, with the child's resource usage."""
    return [{"major_faults": 0, "block_input_ops": 0, **row} for row in rows]


class ReportingTests(unittest.TestCase):
    def report(self, mode, profile, values):
        rows = [
            {"pipeline_ms": value, "parse_ms": 1, "plan_ms": 1,
             "peak_rss_kib": 100, "after_paint_monotonic_s": value / 1000,
             "jump_frame_ms": value}
            for value in values
        ]
        # launch/window-launch warm once; jump-frame starts directly.
        if mode != "jump-frame":
            rows.insert(0, rows[0])
        output = io.StringIO()
        with (patch("sys.argv", ["measure.py", mode, "--profile", profile,
                                "--runs", str(len(values))]),
              patch.object(measure, "app_binary", return_value=measure.Path("binary")),
              patch.object(measure, "profile_path", return_value=measure.Path(profile)),
              patch.object(measure, "run_measure", side_effect=rows),
              patch.object(measure, "run_measure_usage", side_effect=usage(rows)),
              patch.object(measure.time, "clock_gettime", return_value=0),
              contextlib.redirect_stdout(output)):
            measure.main()
        return json.loads(output.getvalue())

    def test_profiles_and_modes_never_claim_presentation_compliance(self):
        for profile in measure.PROFILES:
            for mode in ("launch", "window-launch", "jump-frame"):
                with self.subTest(profile=profile, mode=mode):
                    report = self.report(mode, profile, [1, 2, 3, 4, 5])
                    self.assertEqual(report["d016_profile"], profile)
                    self.assertIsNone(report["meets_target"])
                    self.assertEqual(report["reference_warm_launch_target_ms"], 400)
                    self.assertEqual(report["reference_cold_launch_target_ms"], 700)
                    self.assertNotIn("presented_ms", report)
                    if mode == "launch":
                        self.assertIsNone(report["target_ms"])
                        self.assertIsNone(report["proxy_within_target"])
                        self.assertIn("No warm or cold launch verdict", report["target_note"])
                    else:
                        self.assertEqual(report["target_ms"], 150 if mode == "jump-frame" else 400)
                        invalid_jump = mode == "jump-frame" and profile == "long-lines-1mib"
                        self.assertIs(report["proxy_within_target"], None if invalid_jump else True)
                        if invalid_jump:
                            self.assertIn("not an off-screen jump", report["target_note"])

    def test_warm_launch_reports_usage_and_cache(self):
        report = self.report("window-launch", "prose-1mib", [1, 2, 3, 4, 5])
        self.assertEqual(report["cache"], "warm")
        self.assertEqual(report["major_faults"], [0] * 5)
        self.assertNotIn("cache_treatment", report)

    def test_outliers_are_retained_and_determine_proxy_comparison(self):
        for profile in measure.PROFILES:
            for mode, field, limit in (("window-launch", "spawn_to_after_paint_ms", 400),
                                       ("jump-frame", "jump_frame_ms", 150)):
                report = self.report(mode, profile, [1, 2, 3, 4, limit + 1])
                self.assertAlmostEqual(report[field]["max"], limit + 1)
                invalid_jump = mode == "jump-frame" and profile == "long-lines-1mib"
                self.assertIs(report["proxy_within_target"], None if invalid_jump else False)
                self.assertIsNone(report["meets_target"])
                if not invalid_jump:
                    report = self.report(mode, profile, [limit] * 5)
                    self.assertIs(report["proxy_within_target"], True)

    def test_trace_preserves_samples_visibility_and_external_prefix(self):
        rows = [{"after_paint_monotonic_s": v / 1000, "peak_rss_kib": 100,
                 "trace_stage_ms": {"activated": 2, "after_paint": 3},
                 "bound_text_rows": 205, "visible_text_rows": 17,
                 "visible_text_matches_plan": True} for v in (10, 11, 12, 13, 500)]
        output = io.StringIO()
        with tempfile.TemporaryDirectory() as directory:
            binary = measure.Path(directory) / "binary"
            binary.write_bytes(b"fixture binary")
            with (patch("sys.argv", ["measure.py", "window-launch-trace", "--profile", "prose-5mib"]),
                  patch.object(measure, "app_binary", return_value=binary),
                  patch.object(measure, "profile_path", return_value=binary),
                  patch.object(measure, "run_measure_usage", side_effect=usage([rows[0], *rows])),
                  patch.object(measure.time, "clock_gettime", return_value=0),
                  contextlib.redirect_stdout(output)):
                measure.main()
        report = json.loads(output.getvalue())
        self.assertEqual(report["trace_stage_ms"]["spawn_to_probe"],
                         {"min": 5, "median": 7, "max": 495})
        self.assertEqual(len(report["samples"]), 5)
        self.assertEqual(next(iter(report["trace_stage_ms"])), "spawn_to_probe")
        self.assertTrue(all(next(iter(r["trace_stage_ms"])) == "spawn_to_probe"
                            for r in report["samples"]))
        self.assertEqual(len(report["binary_sha256"]), 64)
        self.assertTrue(all(r["visible_text_matches_plan"] for r in report["content_observations"]))
        self.assertFalse(report["proxy_within_target"])
        self.assertIsNone(report["meets_target"])
        for row in report["samples"]:
            self.assertAlmostEqual(sum(row["trace_stage_ms"].values()), row["spawn_to_after_paint_ms"])

    def test_trace_rejects_bad_content_before_reporting_any_spread(self):
        good = {"after_paint_monotonic_s": 1, "peak_rss_kib": 100,
                "trace_stage_ms": {"activated": 2, "after_paint": 3},
                "bound_text_rows": 205, "visible_text_rows": 17,
                "visible_text_matches_plan": True}
        for changes in ({"visible_text_matches_plan": False}, {"visible_text_rows": 0},
                        {"bound_text_rows": 0}, {"visible_text_matches_plan": None}):
            output = io.StringIO()
            bad = {**good, **changes}
            # A bad final sample must reject the entire run, retaining no biased spread.
            with (self.subTest(changes=changes),
                  patch("sys.argv", ["measure.py", "window-launch-trace", "--profile", "prose-5mib"]),
                  patch.object(measure, "app_binary", return_value=measure.Path("binary")),
                  patch.object(measure, "profile_path", return_value=measure.Path("profile")),
                  patch.object(measure, "run_measure_usage", side_effect=usage(copy.deepcopy([good] * 5 + [bad]))),
                  patch.object(measure.time, "clock_gettime", return_value=0),
                  contextlib.redirect_stdout(output),
                  self.assertRaisesRegex(SystemExit, "no verified matching viewport text")):
                measure.main()
            self.assertEqual(output.getvalue(), "")

    def test_relaunch_prepares_isolated_store_and_requires_restored_position(self):
        restored = {"restored_top_fragment": 60681, "saved_top_fragment": 60681,
                    "restored_selection_matches": True}
        rows = [{"after_paint_monotonic_s": v / 1000, "peak_rss_kib": 100, **restored}
                for v in (10, 11, 12, 13, 14)]
        for final, error in ((rows[-1], None),
                             ({**rows[-1], "restored_selection_matches": False}, "saved position")):
            output = io.StringIO()
            calls = []

            def run(binary, mode, doc, final=final):
                calls.append((mode, measure.os.environ.get("MARKDOWN_RESTORATION_PATH")))
                if mode == "relaunch-prepare":
                    return {}
                return copy.deepcopy([rows[0], *rows[:-1], final][len(calls) - 2])

            with (self.subTest(error=error),
                  patch.dict(measure.os.environ, {}, clear=False),
                  patch("sys.argv", ["measure.py", "window-relaunch", "--profile", "prose-5mib"]),
                  patch.object(measure, "app_binary", return_value=measure.Path("binary")),
                  patch.object(measure, "profile_path", return_value=measure.Path("profile")),
                  patch.object(measure, "run_measure", side_effect=run),
                  patch.object(measure, "run_measure_usage",
                               side_effect=lambda *args: usage([run(*args)])[0]),
                  patch.object(measure.time, "clock_gettime", return_value=0),
                  contextlib.redirect_stdout(output)):
                measure.os.environ.pop("MARKDOWN_RESTORATION_PATH", None)
                if error:
                    with self.assertRaisesRegex(SystemExit, error):
                        measure.main()
                    self.assertEqual(output.getvalue(), "")
                    continue
                measure.main()
            # Prepare runs first, into a scratch store every later run shares.
            self.assertEqual(calls[0][0], "relaunch-prepare")
            self.assertTrue(calls[0][1].endswith("restoration.json"))
            self.assertEqual({store for _, store in calls}, {calls[0][1]})
            report = json.loads(output.getvalue())
            self.assertEqual(report["metric_kind"], "warm_relaunch_frame_proxy")
            self.assertEqual(report["restored_positions"], [restored] * 5)
            self.assertIs(report["proxy_within_target"], True)
            self.assertIsNone(report["meets_target"])

    def good_jump(self):
        return {"initial_text_matches_plan": True, "target_after_visible": True,
                "long_line_after_visible": True, "target_text_matches_plan": True,
                "long_line_text_matches_plan": True, "selection_preserved": True,
                "target_before_visible": False, "long_line_before_visible": False,
                "initial_visible_text_rows": 2, "initial_bound_text_rows": 10,
                "target_fragment": 8, "long_line_fragment": 9, "jump_verified_ms": 12}

    def test_verified_jump_derivation_samples_and_identity(self):
        original = b"# Original\n\n" + b"x" * 100
        expected = original + b"\n\n## Distant target\n\n" + b"y" * 131071 + b"\n"
        calls = []
        def run(binary, mode, doc):
            self.assertEqual(mode, "jump-verified")
            self.assertEqual(doc.name, "long-lines-derived-offscreen.md")
            self.assertEqual(doc.read_bytes(), expected)
            calls.append(doc)
            return {**self.good_jump(), "jump_verified_ms": len(calls) * 50}
        with tempfile.TemporaryDirectory() as directory:
            doc = measure.Path(directory) / "long-lines-1mib.md"
            binary = measure.Path(directory) / "binary"
            binary.write_bytes(b"binary identity")
            doc.write_bytes(original)
            with patch.object(measure, "run_measure", side_effect=run):
                report = measure.measure_verified_jump(binary, doc, "release")
            self.assertEqual(doc.read_bytes(), original)
        self.assertEqual(len(calls), 5)
        self.assertFalse(calls[0].exists())
        self.assertEqual(report["fixture_sha256"], hashlib.sha256(expected).hexdigest())
        self.assertEqual(report["source_fixture_sha256"], hashlib.sha256(original).hexdigest())
        self.assertEqual(report["binary_sha256"], hashlib.sha256(b"binary identity").hexdigest())
        self.assertEqual(report["jump_verified_ms"], {"min": 50, "median": 150, "max": 250})
        self.assertEqual(len(report["samples"]), 5)
        self.assertIsNone(report["meets_target"])
        self.assertIsNone(report["d016_profile"])
        self.assertFalse(report["proxy_within_reference"])
        self.assertEqual(report["reference_jump_target_ms"], 150)

    def test_verified_jump_rejects_invalid_final_sample_without_output(self):
        for changes in ({"target_before_visible": True}, {"target_after_visible": False},
                        {"long_line_after_visible": False}, {"selection_preserved": False},
                        {"initial_visible_text_rows": 0}, {"initial_text_matches_plan": False},
                        {"target_fragment": 0}, {"long_line_text_matches_plan": False},
                        {"target_text_matches_plan": False}, {"jump_verified_ms": 15000},
                        {"jump_verified_ms": float("nan")}):
            output = io.StringIO()
            with tempfile.TemporaryDirectory() as directory:
                doc = measure.Path(directory) / "fixture"
                doc.write_bytes(b"original")
                rows = [self.good_jump() for _ in range(4)] + [{**self.good_jump(), **changes}]
                with (self.subTest(changes=changes),
                      patch("sys.argv", ["measure.py", "jump-verified"]),
                      patch.object(measure, "app_binary", return_value=doc),
                      patch.object(measure, "profile_path", return_value=doc),
                      patch.object(measure, "run_measure", side_effect=rows),
                      contextlib.redirect_stdout(output),
                      self.assertRaisesRegex(SystemExit, "lacks verified off-screen")):
                    measure.main()
            self.assertEqual(output.getvalue(), "")

    def test_verified_jump_restricts_profile_and_run_count(self):
        for args in (["--profile", "prose-1mib"], ["--runs", "4"]):
            with (patch("sys.argv", ["measure.py", "jump-verified", *args]),
                  patch.object(measure, "app_binary") as binary,
                  contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit)):
                measure.main()
            binary.assert_not_called()

    def test_invalid_run_count_fails_before_running_binary(self):
        with (patch("sys.argv", ["measure.py", "launch", "--runs", "0"]),
              patch.object(measure, "app_binary") as binary,
              contextlib.redirect_stderr(io.StringIO()),
              self.assertRaises(SystemExit)):
            measure.main()
        binary.assert_not_called()


class ColdLaunchTests(unittest.TestCase):
    def cold_report(self, mode, values):
        events = []
        rows = usage([{"after_paint_monotonic_s": v / 1000, "peak_rss_kib": 100,
                       "trace_stage_ms": {"activated": 2, "after_paint": 3},
                       "bound_text_rows": 205, "visible_text_rows": 17,
                       "visible_text_matches_plan": True, "major_faults": 300 + i}
                      for i, v in enumerate(values)])

        def run(binary, run_mode, doc):
            events.append("run")
            return copy.deepcopy(rows[events.count("run") - 1])

        def evict(files):
            events.append("evict")
            return {"files": len(files), "failed": 0, "bytes": 7}

        output = io.StringIO()
        with tempfile.TemporaryDirectory() as directory:
            files = [measure.Path(directory) / name for name in ("a", "b")]
            for path in files:
                path.write_bytes(b"xyz")
            with (patch("sys.argv", ["measure.py", mode, "--cold", "--profile", "prose-5mib",
                                     "--runs", str(len(values))]),
                  patch.object(measure, "app_binary", return_value=files[0]),
                  patch.object(measure, "profile_path", return_value=files[1]),
                  patch.object(measure, "inventory_files", return_value=files[:1]) as inventory,
                  patch.object(measure, "eviction_set", return_value=files),
                  patch.object(measure, "evict_files", side_effect=evict),
                  patch.object(measure, "run_measure_usage", side_effect=run),
                  patch.object(measure, "run_measure") as plain,
                  patch.object(measure.time, "clock_gettime", return_value=0),
                  contextlib.redirect_stdout(output)):
                measure.main()
            inventory.assert_called_once()
            plain.assert_not_called()
        return json.loads(output.getvalue()), events

    def test_cold_evicts_before_every_run_without_warm_up(self):
        for mode in ("window-launch", "window-launch-trace"):
            with self.subTest(mode=mode):
                report, events = self.cold_report(mode, [600, 610, 620, 630, 699])
                self.assertEqual(events, ["evict", "run"] * 5)
                self.assertEqual(report["cache"], "application-cold")
                self.assertEqual(report["metric_kind"], "application_cold_launch_frame_proxy")
                self.assertEqual(report["target_ms"], 700)
                self.assertIs(report["proxy_within_target"], True)
                self.assertIsNone(report["meets_target"])
                self.assertEqual(report["major_faults"], [300, 301, 302, 303, 304])
                self.assertEqual(report["block_input_ops"], [0] * 5)
                treatment = report["cache_treatment"]
                self.assertEqual((treatment["observed_files"], treatment["observed_bytes"]), (1, 3))
                self.assertEqual((treatment["evicted_set_files"], treatment["evicted_set_bytes"]), (2, 6))
                self.assertEqual(len(treatment["per_run"]), 5)
                self.assertIn("not a system-wide cold cache", report["target_note"])
                self.assertNotIn("Warm", report["target_note"])

    def test_cold_outlier_is_retained_against_700_ms(self):
        report, _ = self.cold_report("window-launch", [600, 610, 620, 630, 701])
        self.assertEqual(report["spawn_to_after_paint_ms"]["max"], 701)
        self.assertIs(report["proxy_within_target"], False)

    def test_cold_is_rejected_for_other_modes(self):
        for mode in ("launch", "jump-frame", "window-relaunch", "jump-verified", "refresh"):
            with (self.subTest(mode=mode),
                  patch("sys.argv", ["measure.py", mode, "--cold"]),
                  patch.object(measure, "app_binary") as binary,
                  contextlib.redirect_stderr(io.StringIO()),
                  self.assertRaises(SystemExit)):
                measure.main()
            binary.assert_not_called()
        with self.assertRaises(ValueError):
            measure.target_report("jump-frame", "prose-1mib", [1], cold=True)

    def test_regular_files_keeps_only_existing_regular_absolute_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            regular = measure.Path(directory) / "lib.so"
            regular.write_bytes(b"x")
            names = [str(regular), str(regular), directory, "/dev/null", "relative/lib.so",
                     f"{regular} (deleted)", str(measure.Path(directory) / "missing"), "anon_inode:[x]"]
            self.assertEqual(measure.regular_files(names), [regular])

    def test_eviction_set_adds_siblings_and_startup_directories(self):
        with tempfile.TemporaryDirectory() as directory:
            root = measure.Path(directory)
            for name in ("lib/used.so", "lib/sibling.so", "lib/nested/skip.so",
                         "share/icons/hicolor/index.theme", "share/glib-2.0/schemas/gschemas.compiled",
                         "share/unrelated/file", "cache/nvidia/GLCache/x.bin", "cache/other/y"):
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_bytes(b"x")
            environment = {"XDG_DATA_DIRS": str(root / "share"), "XDG_DATA_HOME": str(root / "home"),
                           "XDG_CACHE_HOME": str(root / "cache")}
            with (patch.dict(measure.os.environ, environment),
                  patch.object(measure, "SYSTEM_DIRS", ())):
                files = measure.eviction_set([root / "lib/used.so"])
            self.assertEqual({str(path.relative_to(root)) for path in files},
                             {"lib/used.so", "lib/sibling.so", "share/icons/hicolor/index.theme",
                              "share/glib-2.0/schemas/gschemas.compiled", "cache/nvidia/GLCache/x.bin"})
            self.assertEqual(measure.total_bytes([*files, root / "missing"]), 5)

    def test_inventory_launch_that_hangs_is_killed(self):
        with tempfile.TemporaryDirectory() as directory:
            script = measure.Path(directory) / "hanging-app"
            script.write_text("#!/bin/sh\nexec sleep 30\n")
            script.chmod(0o755)
            started = measure.time.monotonic()
            with (patch.object(measure, "INVENTORY_TIMEOUT_S", 0.2),
                  self.assertRaisesRegex(SystemExit, "did not exit")):
                measure.inventory_files(script, "window-launch", script, passes=1)
            self.assertLess(measure.time.monotonic() - started, 10)

    def test_evict_files_counts_bytes_and_failures(self):
        with tempfile.TemporaryDirectory() as directory:
            files = [measure.Path(directory) / name for name in ("a", "b")]
            files[0].write_bytes(b"12345")
            files[1].write_bytes(b"678")
            result = measure.evict_files([*files, measure.Path(directory) / "gone"])
        self.assertEqual(result, {"files": 2, "failed": 1, "bytes": 8})

    def test_run_measure_usage_reads_child_usage_and_rejects_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            script = measure.Path(directory) / "fake-app"
            script.write_text('#!/bin/sh\n[ "$3" = fail ] && exit 3\nprintf \'\\n{"ok": "%s"}\\n\' "$2"\n')
            script.chmod(0o755)
            row = measure.run_measure_usage(script, "window-launch", measure.Path("doc"))
            self.assertEqual(row["ok"], "window-launch")
            self.assertIsInstance(row["major_faults"], int)
            self.assertIsInstance(row["block_input_ops"], int)
            with self.assertRaises(measure.subprocess.CalledProcessError):
                measure.run_measure_usage(script, "window-launch", measure.Path("fail"))


if __name__ == "__main__":
    unittest.main()
