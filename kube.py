"""Run a fixed, local manifest in replaceable worker pods."""

import json
import subprocess
import sys
import time
from pathlib import Path

from fleet.worker import client, main

url = "http://scheduler:8000"
manifest = Path("/tmp/manifest.json")
subprocess.run(
    [
        sys.executable,
        "-m",
        "pytest",
        "-p",
        "no:cacheprovider",
        "--collect-only",
        "-q",
        "workload.py",
        f"--shard-manifest={manifest}",
    ],
    check=True,
    stdout=subprocess.DEVNULL,
)
if sys.argv[1] == "worker":
    sys.argv = ["shard-worker", url, "cluster", str(manifest)]
    main()
else:
    with client(url) as api:
        api.post(
            "/cluster/submit", json=json.loads(manifest.read_text())
        ).raise_for_status()
        for _ in range(180):
            data = api.get("/cluster").raise_for_status().json()
            if all(j["status"] != "pending" for j in data["jobs"]):
                for job in data["jobs"]:
                    job.pop("xml")
                print(json.dumps(data, indent=2))
                sys.exit(0 if data["passed"] else 1)
            time.sleep(1)
        sys.exit(2)
