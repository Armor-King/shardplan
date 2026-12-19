"""Import trusted pytest XML for flat functions in one module."""

import statistics
import xml.etree.ElementTree as ET
from collections import defaultdict

from shardplan import plan


def estimates(files, names):
    samples = defaultdict(list)
    for path in files:
        seen = set()
        for case in ET.parse(path).iter("testcase"):
            name = case.attrib["name"]
            if name in seen:
                raise ValueError("Ambiguous test name")
            seen.add(name)
            if not any(
                case.find(k) is not None for k in ("skipped", "failure", "error")
            ):
                samples[name].append(max(1, round(float(case.attrib["time"]) * 1000)))
    if not samples:
        raise ValueError("No passing timings")
    values = {k: round(statistics.median(v[-5:])) for k, v in samples.items()}
    fallback = round(statistics.median(values.values()))
    return [(name, values.get(name, fallback)) for name in names]


def assign(files, names, workers):
    # plan uses whole seconds. Scale milliseconds as integer ticks and
    # return only job names so no duration fields escape with incorrect units.
    return [s["jobs"] for s in plan(estimates(files, names), workers)["shards"]]


if __name__ == "__main__":
    import argparse
    import json

    parser = argparse.ArgumentParser()
    parser.add_argument("workers", type=int)
    parser.add_argument("reports", nargs="+")
    args = parser.parse_args()
    names = [c.attrib["name"] for c in ET.parse(args.reports[-1]).iter("testcase")]
    print(json.dumps(assign(args.reports, names, args.workers), indent=2))
