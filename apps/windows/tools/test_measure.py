"""Launch trace rejection checks; no Windows UI or build is needed."""
import copy
import unittest

from measure import TRACE_MARKS, trace_offsets


class TraceTests(unittest.TestCase):
    def setUp(self):
        self.row = {
            "trace": {"marks_qpc": {name: 100 + i for i, name in enumerate(TRACE_MARKS)},
                      "durations_ms": {"core_parse": 1, "core_encode": 2, "host_copy": 3}},
            "qpc_frequency": 1000, "presented_qpc": 150,
        }

    def test_offsets_use_parent_spawn_clock(self):
        self.assertEqual(trace_offsets(self.row, 90)["main"], 10)
        self.assertEqual(trace_offsets(self.row, 90)["install_finished"], 27)

    def test_incomplete_trace_is_rejected(self):
        del self.row["trace"]["marks_qpc"]["core_callback"]
        with self.assertRaises(KeyError):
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


if __name__ == "__main__":
    unittest.main()
