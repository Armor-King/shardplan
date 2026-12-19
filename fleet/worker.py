import argparse
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import httpx


def client(url):
    return httpx.Client(
        base_url=url,
        headers={"Authorization": "Bearer " + os.environ["FLEET_TOKEN"].strip()},
        timeout=15,
    )


def execute(api, run, job, timeout):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "results.xml"
        start = time.monotonic()
        proc = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "pytest",
                "-q",
                f"--junitxml={path}",
                "--",
                *job["nodes"],
            ],
            stdout=subprocess.DEVNULL,
        )
        try:
            while proc.poll() is None:
                try:
                    proc.wait(timeout=min(1, job["ttl"] / 3))
                except subprocess.TimeoutExpired:
                    if time.monotonic() - start > timeout:
                        proc.kill()
                        proc.wait()
                        break
                    if (
                        not api.post(
                            f"/{run}/heartbeat", headers={"lease": job["token"]}
                        )
                        .raise_for_status()
                        .json()
                    ):
                        return
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
        data = path.read_text() if path.exists() else ""
        ok = proc.returncode == 0 and bool(data)
        if ok:
            cases = list(ET.fromstring(data).iter("testcase"))
            ok = len(cases) == len(job["nodes"]) and all(
                not any(
                    c.find(tag) is not None for tag in ("skipped", "failure", "error")
                )
                for c in cases
            )
        result = dict(
            status="passed" if ok else "failed",
            elapsed=round((time.monotonic() - start) * 1000),
            xml=data,
        )
        api.post(
            f"/{run}/finish", headers={"lease": job["token"]}, json=result
        ).raise_for_status()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("url")
    parser.add_argument("run")
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--name", default=socket.gethostname())
    parser.add_argument("--timeout", type=int, default=300)
    args = parser.parse_args()
    allowed = json.loads(args.manifest.read_text())
    with client(args.url) as api:
        while True:
            job = (
                api.post(f"/{args.run}/claim", params={"worker": args.name})
                .raise_for_status()
                .json()
            )
            if job["state"] == "done":
                break
            if job["state"] == "wait":
                time.sleep(0.2)
                continue
            if allowed.get(job["name"]) != job["nodes"]:
                raise ValueError("Assignment differs from local manifest")
            execute(api, args.run, job, args.timeout)


if __name__ == "__main__":
    main()
