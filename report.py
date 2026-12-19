import csv
import statistics
from collections import defaultdict

groups = defaultdict(list)
with open("results/runs.csv") as data:
    for row in csv.DictReader(data):
        groups[row["workers"], row["offset"], row["method"]].append(
            float(row["wall_s"])
        )
print("| Workers | History | Method | Median ms | p95 ms | Worker seconds |")
print("|---:|---|---|---:|---:|---:|")
for (workers, offset, method), values in sorted(groups.items()):
    assert len(values) == 5
    median = statistics.median(values)
    history = "stable" if offset == "0" else "shifted"
    print(
        f"| {workers} | {history} | {method} | {1000 * median:.1f} | {1000 * max(values):.1f} | {int(workers) * median:.2f} |"
    )
