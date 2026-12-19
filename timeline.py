"""Render the committed event log without JavaScript or external assets."""

import html
import json
from pathlib import Path

data = json.loads(Path("results/recovery/run.json").read_text())
events = data["events"]
workers = sorted({e["worker"] for e in events})
start = events[0]["at"]


def x(at):
    return 138 + 147 * (at - start)


def y(worker):
    return 85 + 52 * workers.index(worker)


def text(left, top, label, color="#cbd5e1", size=14):
    return f'<text x="{left}" y="{top}" fill="{color}" font-family="monospace" font-size="{size}">{html.escape(label)}</text>'


parts = [
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 940 288" role="img"><title>Lease recovery timeline from coordinator events</title><rect width="940" height="288" rx="12" fill="#0f172a"/>',
    text(22, 33, "SHARDPLAN   /   32 groups completed", size=18),
]
for i in range(6):
    left = x(start + i)
    parts.extend(
        [text(left, 62, f"{i}s"), f'<path d="M{left} 68v153" stroke="#334155"/>']
    )
for worker in workers:
    parts.append(text(22, y(worker) + 17, worker))
active = {}
for e in events:
    job = e["name"]
    if job in active:
        prev = active.pop(job)
        color = (
            "#fb7185"
            if e["kind"] == "reclaim"
            else "#fbbf24"
            if prev["kind"] == "reclaim"
            else "#2dd4bf"
        )
        length = max(1, x(e["at"]) - x(prev["at"]) - 1)
        parts.append(
            f'<rect x="{x(prev["at"])}" y="{y(prev["worker"])}" width="{length}" height="24" rx="3" fill="{color}"><title>{html.escape(job)}</title></rect>'
        )
    if e["kind"] in {"claim", "reclaim"}:
        active[job] = e
assert not active and data["passed"]
parts.extend(
    [
        text(22, 258, "Abandoned lease until reassigned", "#fb7185"),
        text(350, 258, "Completed", "#2dd4bf"),
        text(520, 258, "Recovered group", "#fbbf24"),
        "</svg>",
    ]
)
Path("results/recovery/timeline.svg").write_text("\n".join(parts))
