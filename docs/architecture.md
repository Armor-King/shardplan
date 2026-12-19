# ADR 1 · Lease groups through one coordinator

**Accepted for isolated CI workers.** A job is an ordered group of pytest node IDs from a trusted checkout. Reusing a group keeps the marked fixture in one subprocess. Separate groups sacrifice session-scoped sharing. The manifest must match each worker's checkout.

```mermaid
sequenceDiagram
    participant C as Coordinator
    participant S as SQLite
    participant W as Worker A
    participant R as Worker B
    W->>C: Claim largest estimated available group
    C->>S: BEGIN IMMEDIATE and persist token A
    C-->>W: Assignment and deadline
    W--xC: Heartbeats stop
    R->>C: Claim after expiry
    C->>S: Replace token A with B
    W->>C: Late result with A
    C-->>W: Rejected
    R->>C: Submit XML with B
    C->>S: Accept one terminal result
```

### Why leases

Preassigning static shards leaves a slow worker on the critical path. Workers here pull from a shared priority queue ordered by median elapsed milliseconds across the last five successful runs of identical groups. The cold-start estimate is one second per case. Free workers pick up unclaimed groups. This is central dynamic scheduling. Running groups cannot be split or stolen from another live worker.

Each claim increments an attempt counter. A heartbeat extends only a current token. Three lost leases exhaust the group on the next poll. A failed test is terminal, preventing a retry from masking a failure. A worker death can leave a subprocess running. Expect at-least-once execution and require idempotent fixtures. Only one result is accepted per group. An HTTP timeout can leave the caller uncertain, so inspect the run before replaying it.

### Limits and rollout

SQLite serializes writers. Keep one coordinator and mount durable storage before relying on run history. The demo uses temporary storage. A shared bearer credential and trusted runners are appropriate only on an isolated network. Mount the same immutable revision everywhere and never execute a stranger's test manifest. The service trusts authenticated worker evidence. Add per-worker identity and separate coordinator permissions before multi-tenant use.

Start in shadow mode alongside the existing queue. Compare p95 completion time, billed runner seconds, missing tests and duplicate execution. Abort adoption on a missing result. Roll back to the original CI matrix if representative workloads regress. Check the authenticated GET /history/unstable for mixed results across runs. Code changes and environment drift can also cause these flags.
