#!/usr/bin/env python3
"""Regression checks for Linux measurement reporting (no graphical session needed)."""
import contextlib
import copy
import io
import json
import tempfile
import unittest
from unittest.mock import patch

import measure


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
                  patch.object(measure, "run_measure", side_effect=[rows[0], *rows]),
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
                  patch.object(measure, "run_measure", side_effect=copy.deepcopy([good] * 5 + [bad])),
                  patch.object(measure.time, "clock_gettime", return_value=0),
                  contextlib.redirect_stdout(output),
                  self.assertRaisesRegex(SystemExit, "no verified matching viewport text")):
                measure.main()
            self.assertEqual(output.getvalue(), "")

    def test_invalid_run_count_fails_before_running_binary(self):
        with (patch("sys.argv", ["measure.py", "launch", "--runs", "0"]),
              patch.object(measure, "app_binary") as binary,
              contextlib.redirect_stderr(io.StringIO()),
              self.assertRaises(SystemExit)):
            measure.main()
        binary.assert_not_called()


if __name__ == "__main__":
    unittest.main()
