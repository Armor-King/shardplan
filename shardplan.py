"""Plan independent CI jobs from historical runtime estimates."""

import argparse
import csv
import heapq
import json
import sys


def plan(jobs, workers):
    if workers < 1 or not jobs:
        raise ValueError("Supply at least one worker and one job")
    names = set()
    for name, seconds in jobs:
        if not name.strip() or name in names or seconds <= 0:
            raise ValueError("Expected unique nonempty names and positive durations")
        names.add(name)

    # Index breaks ties deterministically, including on idle workers.
    count = min(workers, len(jobs))
    queue = [(0, i) for i in range(count)]
    shards = [[] for _ in queue]
    baseline = [0] * count
    for i, (_, seconds) in enumerate(jobs):
        baseline[i % count] += seconds
    for name, seconds in sorted(jobs, key=lambda job: (-job[1], job[0])):
        elapsed, index = queue[0]
        shards[index].append(name)
        heapq.heapreplace(queue, (elapsed + seconds, index))

    strategy = "longest-first"
    if max(baseline) < max(queue)[0]:
        strategy = "round-robin"
        shards = [sorted(name for name, _ in jobs[i::count]) for i in range(count)]
        queue = [(elapsed, i) for i, elapsed in enumerate(baseline)]
    bound = max(max(s for _, s in jobs), (sum(baseline) + count - 1) // count)
    return dict(
        strategy=strategy,
        round_robin_seconds=max(baseline),
        planned_seconds=max(queue)[0],
        lower_bound_seconds=bound,
        shards=[
            dict(worker=i, seconds=s, jobs=shards[i])
            for s, i in sorted(queue, key=lambda pair: pair[1])
        ],
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("history")
    parser.add_argument("--workers", type=int, required=True)
    args = parser.parse_args()
    try:
        with open(args.history, newline="", encoding="utf-8") as source:
            rows = csv.reader(source, strict=True)
            if next(rows, None) != ["job", "seconds"]:
                raise ValueError("Expected header job,seconds")
            jobs = [(name.strip(), int(seconds)) for name, seconds in rows]
        json.dump(plan(jobs, args.workers), sys.stdout, indent=2)
        print()
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
