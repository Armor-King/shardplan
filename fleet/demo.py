"""Run separate coordinator and workers with a controlled process death."""

import argparse
import json
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import httpx

from fleet.worker import client


def demo(target, output, workers, crash):
    output.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "manifest.json"
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "--collect-only",
                "-q",
                target,
                f"--shard-manifest={path}",
            ],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        manifest = json.loads(path.read_text())
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        url = f"http://127.0.0.1:{port}"
        os.environ.update(
            FLEET_DB=str(Path(temp) / "jobs.db"),
            FLEET_TOKEN=secrets.token_hex(),
            TTL="3",
        )
        server = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "fleet.server:app",
                "--port",
                str(port),
                "--log-level",
                "warning",
            ]
        )
        processes = []
        try:
            with client(url) as api:
                for _ in range(100):
                    try:
                        api.get("/demo").raise_for_status()
                        break
                    except httpx.ConnectError:
                        time.sleep(0.1)
                api.post("/demo/submit", json=manifest).raise_for_status()
                start = time.monotonic()
                for index in range(workers):
                    proc = subprocess.Popen(
                        [
                            sys.executable,
                            "-m",
                            "fleet.worker",
                            url,
                            "demo",
                            str(path),
                            "--name",
                            f"worker-{index}",
                        ]
                    )
                    processes.append(proc)
                    if index == 0 and crash:
                        while not api.get("/demo").json()["events"]:
                            if time.monotonic() - start > 15:
                                raise TimeoutError()
                            time.sleep(0.01)
                        proc.kill()
                        proc.wait()
                for proc in processes[int(crash) :]:
                    if proc.wait(timeout=300):
                        raise RuntimeError("Worker failed")
                data = api.get("/demo").raise_for_status().json()
                data["elapsed_s"] = round(time.monotonic() - start, 3)
                root = ET.Element("testsuites")
                for job in data["jobs"]:
                    xml = job.pop("xml")
                    if xml:
                        root.extend(ET.fromstring(xml))
                ET.ElementTree(root).write(output / "suite.xml")
                (output / "run.json").write_text(json.dumps(data, indent=2))
                (output / "dashboard.html").write_text(api.get("/demo/dashboard").text)
                print(len(data["jobs"]), data["elapsed_s"], data["passed"])
                if not data["passed"] or (
                    crash and not any(e["kind"] == "reclaim" for e in data["events"])
                ):
                    raise SystemExit(1)
        finally:
            for proc in processes + [server]:
                if proc.poll() is None:
                    proc.terminate()
                    proc.wait()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("target")
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--crash", action="store_true")
    demo(**vars(parser.parse_args()))
