# One worker dies. Which results survive?

In the [local run](../results/recovery/run.json), the harness killed worker 0 immediately after the coordinator recorded its claim. The surviving processes claimed the remaining groups, waited for the three-second lease to expire and reclaimed the abandoned work. All 32 groups passed in 5.197 seconds. Inspect the events array for claim, reclaim and completion times. The [cluster run](../results/cluster.json) separately exercised three worker pods in K3s without killing one.

This experiment tests a lost lease. It does not demonstrate that an external side effect, such as creating a shared test account, occurs only once. Use per-run namespaces or idempotency keys in fixtures. The [concurrency tests](../test_queue.py) race eight callers for a single claim and check stale completions.

## When startup dominates scheduling

For the compression microbenchmark, four static workers finished sooner than eight. The [external suite](../results/upstream.csv) gives a different comparison. Five rotated trials of six PyPA modules yielded these medians on one eight-logical-CPU Apple Silicon Mac.

| Method | Seconds | Worker slots |
|---|---:|---:|
| Serial | 10.334 | 1 |
| Round robin | 7.508 | 2 |
| ShardPlan | 6.848 | 2 |
| pytest-xdist | 10.572 | 2 plus controller |

We estimated each module once in a fresh process, then kept module boundaries for the static methods. The estimates exclude training from the reported run time. All methods include pytest startup and XML generation. xdist dispatches individual cases. The two-worker ShardPlan median beat round robin by 8.8% in this sample. One module was much slower than the rest. Parallelization cannot eliminate that critical path. Five repetitions and a concurrent local Kubernetes workload limit generalization.

### Reproduce

Use a clean Python 3.12 environment from the repository root. The Apache/BSD licensed [upstream checkout](https://github.com/pypa/packaging/tree/f58537628042c7f29780b9d33f31597e7fc9d664) stays outside this repository.

```sh
python -m pip install . pytest-xdist pretend==1.0.9 packaging==25.0
git clone --depth 1 --branch 25.0 https://github.com/pypa/packaging.git ../packaging
python upstream.py ../packaging
```

The script checks the checkout SHA and the 26,453 test count per invocation. See [assignment and module timings](../results/assignment.json). The suite covers six modules, not every upstream test.
