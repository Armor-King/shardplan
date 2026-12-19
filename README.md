# ShardPlan

[![Tests](https://github.com/Armor-King/shardplan/actions/workflows/tests.yml/badge.svg)](https://github.com/Armor-King/shardplan/actions/workflows/tests.yml) · [MIT](LICENSE) · [Changes](CHANGELOG.md)

Schedule pytest groups across workers, reclaim abandoned leases and aggregate JUnit evidence. A separate static planner compares longest-first with the input-order baseline.

**26,453 upstream cases per run · 6.85 s median with two static workers · 32 groups recovered after a worker loss**

[External benchmark](docs/experiment.md) · [Lease architecture](docs/architecture.md) · [Kubernetes trace](results/cluster.json) · [Integrated deployment](https://github.com/Armor-King/capacity-lab)

![A lost worker lease and its reassignment](results/recovery/timeline.svg)

The red bar measures time from the first claim to reassignment, including time spent waiting for an available worker. [Rebuild the timeline](timeline.py) from recorded events.

## Reproduce a worker loss

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install . -r dev.txt
make check
python -m fleet.demo workload.py recovery --workers 3 --crash
```

Open recovery/dashboard.html for assignment counts and recovery/run.json for the event timeline. The merged suite.xml feeds [Release Ledger](https://github.com/Armor-King/release-ledger). Group related cases with `@pytest.mark.affinity("database")`. The plugin writes a manifest when pytest receives `--shard-manifest=manifest.json`.

For a Kubernetes demo on a dedicated Colima VM with Docker and K3s sharing the image store, run `DOCKER_CONTEXT=colima-portfolio LAB_CONTEXT=colima-portfolio bash cluster.sh`. It creates and cleans up a temporary namespace. The [Jenkins pipeline](Jenkinsfile) exercises process recovery. The coordinator requires a trusted environment and a private FLEET_TOKEN.

**How many pytest workers should this suite use?** Four workers gave the fastest median here. Eight increased both latency and allocated worker time.

ShardPlan uses JUnit timing history to divide independent tests among workers. The scheduler runs on the Python standard library. The included experiment compares it with round robin and pytest-xdist.

## Original compression microbenchmark

Median wall time in milliseconds, five runs per cell with stable test sizes on an eight-logical-CPU Apple Silicon Mac.

| Workers | Round robin | ShardPlan | pytest-xdist |
|---:|---:|---:|---:|
| 2 | 396.9 | 337.3 | 591.6 |
| 4 | 403.8 | **324.9** | 671.2 |
| 8 | 515.7 | 454.9 | 904.3 |

The four-worker plan cut median elapsed time by 19.5% against round robin. For a cost-sensitive queue, two workers finished just 12.4 ms later and used about half the allocated worker seconds.

[All 90 runs](results/runs.csv) · [Shifted history, p95 and cost](results/comparison.md) · [Workload](workload.py)

## Architecture

```mermaid
flowchart LR
  A[Pytest JUnit reports] --> B[Median of last five passes]
  B --> C[Longest job first]
  D[CSV durations] --> C
  C --> E[Min-heap of worker loads]
  E --> F[JSON assignments]
  F --> G[Parallel pytest processes]
  G --> H[Measured wall time]
  I[Round robin and xdist] --> H
```

## Run locally

From this repository root with Python 3.12 or newer, start with the small CSV example. Its output is a prediction.

```sh
python3 shardplan.py history.csv --workers 3
python3 -m unittest -v
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest workload.py --junitxml=sample.xml
python history.py 4 sample.xml
python benchmark.py
python report.py
```

The CSV requires a header of `job,seconds`, unique names and positive whole seconds. For JUnit, pass reports oldest first. The last report supplies the test list. Use flat functions from a single module with unique names. Missing history falls back to the suite median. Only feed trusted reports to this local tool.

## Experimental design

Python 3.15.2 on macOS 26.5.1, arm64. Three initial serial runs trained the estimator. Each timed run executed 32 real zlib round trips on seeded bytes. Four 2 MB cases were spaced eight positions apart among 90 KB cases. This intentionally stresses round robin. The shifted workload moves heavy inputs by one index without retraining.

Timing includes process launch, collection and teardown. Static plans use one pytest process per worker. xdist also starts a controller, so startup costs dominate this small suite. Methods rotate order. Worker seconds equal allocated slots times wall time. Nearest-rank p95 is the maximum of only five samples. Use a longer suite before choosing a production runner. Benchmarks overwrite the local CSV.

## Design trade-offs

Assignment takes O(n log n) for sorting and O(n log k) for placement across k active workers. The planner chooses round robin when its predicted finish is earlier. Ties favor longest-first. A lower bound is the larger of the longest job and the rounded-up mean load.

For durations 3, 3, 2, 2, 2 two workers receive 7 and 5. Grouping the threes separately gives 6 and 6. The [tests](test_shardplan.py) exercise that counterexample and check bounds against exhaustive optima on 1,024 inputs.

Shared fixtures, unequal runners and sudden duration changes can invalidate the plan. Replay representative runs in shadow mode, track p95 and worker seconds, and retain the existing scheduler if either regresses beyond the team's agreed budget.
