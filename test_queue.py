import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fleet.queue import Queue


class LeaseTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.now = 1
        self.q = Queue(Path(temp.name) / "q", ttl=3, attempts=2, clock=lambda: self.now)
        self.q.submit("r", {"a": ["test.py::a"]})

    def test_only_one_winner(self):
        with ThreadPoolExecutor(8) as pool:
            jobs = list(pool.map(lambda i: self.q.claim("r", str(i)), range(8)))
        self.assertEqual(sum(j["state"] == "leased" for j in jobs), 1)

    def test_lease_fence(self):
        old = self.q.claim("r", "first")
        self.now = 4
        new = self.q.claim("r", "second")
        result = dict(status="passed", elapsed=1, xml="<testsuite/>")
        self.assertFalse(self.q.update("r", old["token"], result))
        self.assertTrue(self.q.update("r", new["token"], result))
        self.assertFalse(self.q.update("r", new["token"], result))
        self.assertTrue(self.q.report("r")["passed"])

    def test_heartbeat(self):
        lease = self.q.claim("r", "first")
        self.now = 3
        self.assertTrue(self.q.update("r", lease["token"]))
        self.now = 5
        self.assertEqual(self.q.claim("r", "second")["state"], "wait")

    def test_exhaustion(self):
        for t in (1, 4, 7):
            self.now = t
            self.q.claim("r", "bad")
        self.assertEqual(self.q.report("r")["jobs"][0]["status"], "exhausted")

    def test_bad_inputs(self):
        for mapping in ({}, {"a": []}, {"a": ["x"], "b": ["x"]}):
            with self.assertRaises(ValueError):
                self.q.submit("bad", mapping)
        with self.assertRaises(ValueError):
            self.q.submit("r", {"b": ["b"]})

    def test_history(self):
        self.q.submit("r2", {"a": ["x"], "b": ["y", "z"]})
        self.assertEqual(self.q.claim("r2", "a")["name"], "b")

    def test_mixed_history(self):
        self.q.submit("other", {"a": ["test.py::a"]})
        for run, state in (("r", "passed"), ("other", "failed")):
            lease = self.q.claim(run, "w")
            self.q.update(run, lease["token"], dict(status=state, xml="", elapsed=5))
        self.assertEqual(self.q.unstable()[0]["failures"], 1)
