import itertools
import unittest

from shardplan import plan


class PlannerTests(unittest.TestCase):
    def test_balanced_fixture(self):
        result = plan([("a", 6), ("b", 2), ("c", 4)], 2)
        self.assertEqual(result["round_robin_seconds"], 10)
        self.assertEqual(result["planned_seconds"], 6)

    def test_invalid_inputs(self):
        for jobs, workers in [
            ([], 1),
            ([("a", 1)], 0),
            ([("", 1)], 2),
            ([("a", 0)], 1),
            ([("a", 1)] * 2, 1),
        ]:
            with self.assertRaises(ValueError):
                plan(jobs, workers)

    def test_small_instances_against_exhaustive_optimum(self):
        for times in itertools.product(range(1, 5), repeat=5):
            jobs = list(zip("abcde", times))
            result = plan(jobs, 2)
            optimum = min(
                max(left, sum(times) - left)
                for size in range(6)
                for left in map(sum, itertools.combinations(times, size))
            )
            self.assertLessEqual(result["lower_bound_seconds"], optimum)
            self.assertGreaterEqual(result["planned_seconds"], optimum)
            shards = result["shards"]
            self.assertCountEqual([j for s in shards for j in s["jobs"]], "abcde")
            for shard in shards:
                self.assertEqual(
                    shard["seconds"], sum(dict(jobs)[j] for j in shard["jobs"])
                )
            self.assertEqual(shards, plan(jobs[::-1], 2)["shards"])

    def test_greedy_can_miss_optimum(self):
        result = plan(list(zip("abcde", [3, 2, 3, 2, 2])), 2)
        self.assertEqual(result["planned_seconds"], 7)
        self.assertEqual(result["lower_bound_seconds"], 6)


class Fallback(unittest.TestCase):
    def test_choose_cheaper_baseline(self):
        result = plan(list(zip("abcde", [2, 3, 2, 3, 2])), 2)
        self.assertEqual(result["strategy"], "round-robin")
        self.assertEqual(result["planned_seconds"], 6)
