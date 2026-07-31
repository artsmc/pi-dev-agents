#!/usr/bin/env python3
"""Unit tests for on-graph-validate.py (stdlib only). Run: python3 test_on_graph_validate.py"""
import json
import os
import subprocess
import sys
import unittest

HOOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "on-graph-validate.py")


def run_hook(payload):
    proc = subprocess.run(
        [sys.executable, HOOK],
        input=json.dumps(payload),
        capture_output=True, text=True, timeout=30,
    )
    return json.loads(proc.stdout), proc


class TestGraphValidate(unittest.TestCase):

    def test_linear_chain_single_file_waves(self):
        out, _ = run_hook({"tasks": [
            {"key": "a", "writes": ["x"], "est_minutes": 2},
            {"key": "b", "depends_on": ["a"], "reads": ["x"], "writes": ["y"], "est_minutes": 3},
            {"key": "c", "depends_on": ["b"], "reads": ["y"], "est_minutes": 1},
        ]})
        self.assertEqual(out["status"], "ok")
        self.assertEqual(out["waves"], [["a"], ["b"], ["c"]])
        self.assertEqual(out["critical_path"]["keys"], ["a", "b", "c"])
        self.assertEqual(out["stats"]["speedup"], 1.0)  # a chain buys nothing

    def test_diamond_parallel_wave_and_speedup(self):
        out, _ = run_hook({"tasks": [
            {"key": "split", "writes": ["list"], "est_minutes": 1},
            {"key": "w1", "depends_on": ["split"], "reads": ["list"], "writes": ["o1"], "est_minutes": 10},
            {"key": "w2", "depends_on": ["split"], "reads": ["list"], "writes": ["o2"], "est_minutes": 10},
            {"key": "merge", "depends_on": ["w1", "w2"], "reads": ["o1", "o2"], "est_minutes": 2},
        ]})
        self.assertEqual(out["status"], "ok")
        self.assertEqual(out["waves"], [["split"], ["w1", "w2"], ["merge"]])
        self.assertEqual(out["stats"]["max_parallelism"], 2)
        self.assertEqual(out["stats"]["serial_minutes"], 23)
        self.assertEqual(out["stats"]["critical_minutes"], 13)
        self.assertGreater(out["stats"]["speedup"], 1.7)
        self.assertEqual(out["false_edges"], [])
        self.assertEqual(out["missing_edges"], [])

    def test_cycle_detected(self):
        out, _ = run_hook({"tasks": [
            {"key": "a", "depends_on": ["c"]},
            {"key": "b", "depends_on": ["a"]},
            {"key": "c", "depends_on": ["b"]},
        ]})
        self.assertEqual(out["status"], "cycle")
        self.assertEqual(len(out["cycles"]), 1)
        cyc = out["cycles"][0]
        self.assertEqual(cyc[0], cyc[-1])           # closed loop
        self.assertEqual(set(cyc), {"a", "b", "c"})  # all three participate

    def test_false_edge_and_then_is_not_an_edge(self):
        # "summarize the file AND THEN tell me the weather" — no data crosses.
        out, _ = run_hook({"tasks": [
            {"key": "summarize", "reads": ["doc.md"], "writes": ["summary.md"]},
            {"key": "weather", "depends_on": ["summarize"], "reads": ["api:weather"], "writes": ["wx.txt"]},
        ]})
        self.assertEqual(len(out["false_edges"]), 1)
        self.assertEqual(out["false_edges"][0]["from"], "summarize")
        self.assertEqual(out["false_edges"][0]["to"], "weather")

    def test_missing_edge_is_a_race(self):
        # b reads what a writes, but no dependency declared -> same wave -> race.
        out, _ = run_hook({"tasks": [
            {"key": "a", "writes": ["shared.json"]},
            {"key": "b", "reads": ["shared.json"]},
        ]})
        self.assertEqual(out["waves"], [["a", "b"]])
        self.assertEqual(len(out["missing_edges"]), 1)
        self.assertEqual(out["missing_edges"][0], {"from": "a", "to": "b", "files": ["shared.json"]})

    def test_no_missing_edge_when_transitive_path_exists(self):
        # a -> b -> c and c reads a's writes: path exists, no race.
        out, _ = run_hook({"tasks": [
            {"key": "a", "writes": ["x"]},
            {"key": "b", "depends_on": ["a"], "reads": ["x"], "writes": ["y"]},
            {"key": "c", "depends_on": ["b"], "reads": ["y", "x"]},
        ]})
        self.assertEqual(out["missing_edges"], [])

    def test_write_collision_same_wave_only(self):
        out, _ = run_hook({"tasks": [
            {"key": "w1", "writes": ["src/app.ts"]},
            {"key": "w2", "writes": ["src/app.ts", "src/db.ts"]},
            {"key": "w3", "depends_on": ["w1", "w2"], "writes": ["src/app.ts"]},  # later wave: no collision
        ]})
        self.assertEqual(len(out["write_collisions"]), 1)
        col = out["write_collisions"][0]
        self.assertEqual(col["tasks"], ["w1", "w2"])
        self.assertEqual(col["files"], ["src/app.ts"])
        self.assertEqual(col["wave"], 0)

    def test_unknown_dep_reported_not_fatal(self):
        out, _ = run_hook({"tasks": [
            {"key": "a", "depends_on": ["ghost"]},
        ]})
        self.assertEqual(out["status"], "ok")
        self.assertEqual(out["unknown_deps"], [{"task": "a", "dep": "ghost"}])
        self.assertEqual(out["waves"], [["a"]])

    def test_undeclared_io_never_flags_false_edges(self):
        # Tasks without reads/writes metadata: dependency is trusted as-is.
        out, _ = run_hook({"tasks": [
            {"key": "a"},
            {"key": "b", "depends_on": ["a"]},
        ]})
        self.assertEqual(out["false_edges"], [])
        self.assertEqual(out["waves"], [["a"], ["b"]])

    def test_bad_input_nonblocking(self):
        proc = subprocess.run([sys.executable, HOOK], input="not json",
                              capture_output=True, text=True, timeout=30)
        self.assertEqual(proc.returncode, 0)  # non-blocking like pm-db hooks
        out = json.loads(proc.stdout)
        self.assertEqual(out["status"], "error")

    def test_duplicate_key_rejected(self):
        out, proc = run_hook({"tasks": [{"key": "a"}, {"key": "a"}]})
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(out["status"], "error")


if __name__ == "__main__":
    unittest.main(verbosity=2)
