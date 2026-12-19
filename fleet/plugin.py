"""Export collected node IDs and optional fixture affinity."""

import json
from pathlib import Path


def pytest_addoption(parser):
    parser.addoption("--shard-manifest", help="Export selected tests as JSON")


def pytest_configure(config):
    config.addinivalue_line("markers", "affinity(name): run these tests in one process")


def pytest_collection_finish(session):
    target = session.config.getoption("--shard-manifest")
    if target:
        groups = {}
        for item in session.items:
            marker = item.get_closest_marker("affinity")
            key = str(marker.args[0]) if marker else item.nodeid
            groups.setdefault(key, []).append(item.nodeid)
        Path(target).write_text(json.dumps(groups, indent=2))
