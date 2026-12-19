"""Compare full pytest subprocess wall times with identical test selection."""

import csv
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from history import assign

PYTEST = [
    sys.executable,
    "-m",
    "pytest",
    "-q",
    "-p",
    "xdist.plugin",
    "-p",
    "no:cacheprovider",
]
NAMES = [f"test_roundtrip[{i}]" for i in range(32)]


def run():
    env = dict(os.environ, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", OFFSET="0")
    with (
        tempfile.TemporaryDirectory() as tmp,
        open("results/runs.csv", "w", newline="") as file,
    ):
        writer = csv.writer(file)
        writer.writerow(
            ["repeat", "offset", "workers", "method", "wall_s", "allocated_worker_s"]
        )
        reports = []
        for i in range(3):
            report = Path(tmp) / f"{i}.xml"
            subprocess.run(
                PYTEST + ["workload.py", f"--junitxml={report}"], env=env, check=True
            )
            reports.append(report)
        for repeat in range(5):
            for workers in (2, 4, 8):
                for offset in (0, 1):
                    env["OFFSET"] = str(offset)
                    methods = ["round_robin", "shardplan", "xdist"]
                    for i in range(3):
                        method = methods[(repeat + i) % 3]
                        start = time.perf_counter()
                        if method == "xdist":
                            commands = [["-n", str(workers), "workload.py"]]
                        else:
                            groups = (
                                assign(reports, NAMES, workers)
                                if method == "shardplan"
                                else [NAMES[j::workers] for j in range(workers)]
                            )
                            assert sorted(sum(groups, [])) == sorted(NAMES)
                            commands = [
                                ["workload.py::" + n for n in group] for group in groups
                            ]
                        processes = [
                            subprocess.Popen(
                                PYTEST + cmd, env=env, stdout=subprocess.DEVNULL
                            )
                            for cmd in commands
                        ]
                        if any([p.wait() for p in processes]):
                            raise RuntimeError(commands)
                        elapsed = time.perf_counter() - start
                        writer.writerow(
                            [
                                repeat + 1,
                                offset,
                                workers,
                                method,
                                round(elapsed, 5),
                                round(workers * elapsed, 5),
                            ]
                        )
                        file.flush()


if __name__ == "__main__":
    run()
