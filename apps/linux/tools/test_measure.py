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


if __name__ == "__main__":
    unittest.main()
