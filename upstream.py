"""Time a pinned external checkout, never redistributing the upstream sources."""

import argparse
import csv
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path

from shardplan import plan

modules = [
    f"tests/test_{n}.py"
    for n in ("version", "specifiers", "markers", "requirements", "utils", "licenses")
]
revision = "f58537628042c7f29780b9d33f31597e7fc9d664"


def run(root):
    if (
        subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=root, text=True
        ).strip()
        != revision
    ):
        raise ValueError("Expected packaging 25.0")
    with (
        tempfile.TemporaryDirectory() as tmp,
        open("results/upstream.csv", "w", newline="") as csvfile,
    ):
        writer = csv.writer(csvfile)
        writer.writerow(["trial", "method", "seconds", "cases"])

        def measure(groups, method, trial):
            start = time.perf_counter()
            paths = [Path(tmp) / f"{i}.xml" for i in range(len(groups))]
            processes = [
                subprocess.Popen(
                    [
                        sys.executable,
                        "-m",
                        "pytest",
                        "-o",
                        "addopts=",
                        "-q",
                        f"--junitxml={path}",
                        *group,
                    ],
                    cwd=root,
                    stdout=subprocess.DEVNULL,
                )
                for group, path in zip(groups, paths)
            ]
            if any([p.wait() for p in processes]):
                raise RuntimeError(method)
            seconds = time.perf_counter() - start
            count = sum(len(list(ET.parse(p).iter("testcase"))) for p in paths)
            writer.writerow([trial, method, round(seconds, 4), count])
            csvfile.flush()
            if count != 26453:
                raise ValueError(count)
            return paths

        costs = []
        for i, module in enumerate(modules):
            start = time.perf_counter()
            subprocess.run(
                [sys.executable, "-m", "pytest", "-o", "addopts=", "-q", module],
                cwd=root,
                check=True,
                stdout=subprocess.DEVNULL,
            )
            costs.append((module, round(1000 * (time.perf_counter() - start))))
        choices = {
            "serial": [modules],
            "round_robin": [modules[::2], modules[1::2]],
            "shardplan": [s["jobs"] for s in plan(costs, 2)["shards"]],
            "xdist": [["-n", "2", *modules]],
        }
        import json

        Path("results/assignment.json").write_text(
            json.dumps(dict(costs_ms=costs, groups=choices), indent=2)
        )
        for trial in range(5):
            for i in range(4):
                method = list(choices)[(i + trial) % 4]
                measure(choices[method], method, trial + 1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("checkout", type=Path)
    run(parser.parse_args().checkout)
