"""SQLite is owned by one coordinator. Workers share no filesystem state."""

import json
import sqlite3
import time
import uuid
from contextlib import contextmanager
from statistics import median


class Queue:
    def __init__(self, path, ttl=15, attempts=3, clock=time.time):
        if ttl <= 0 or attempts < 1:
            raise ValueError("Invalid lease policy")
        self.path, self.ttl, self.attempts, self.clock = path, ttl, attempts, clock
        with self.transaction() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS jobs(
                run TEXT, name TEXT, nodes TEXT, cost INTEGER, token TEXT,
                deadline REAL DEFAULT 0, tries INTEGER DEFAULT 0, worker TEXT,
                status TEXT DEFAULT 'pending', xml TEXT, elapsed INTEGER,
                PRIMARY KEY(run,name));
            CREATE INDEX IF NOT EXISTS schedule ON jobs(run,status,cost DESC);
            CREATE TABLE IF NOT EXISTS events(run TEXT, at REAL, name TEXT, kind TEXT, worker TEXT);
            """)

    @contextmanager
    def transaction(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            with db:
                db.execute("BEGIN IMMEDIATE")
                yield db
        finally:
            db.close()

    def submit(self, run, groups):
        if not groups or not run:
            raise ValueError("Missing manifest")
        seen = set()
        with self.transaction() as db:
            if db.execute("SELECT 1 FROM jobs WHERE run=?", (run,)).fetchone():
                raise ValueError("Duplicate run")
            for name, nodes in groups.items():
                if (
                    not nodes
                    or len(set(nodes)) != len(nodes)
                    or seen.intersection(nodes)
                ):
                    raise ValueError("Empty or overlapping groups")
                seen.update(nodes)
                encoded = json.dumps(nodes)
                history = db.execute(
                    "SELECT elapsed FROM jobs WHERE nodes=? AND status='passed' ORDER BY rowid DESC LIMIT 5",
                    (encoded,),
                ).fetchall()
                cost = (
                    round(median([r[0] for r in history]))
                    if history
                    else 1000 * len(nodes)
                )
                db.execute(
                    "INSERT INTO jobs(run,name,nodes,cost) VALUES (?,?,?,?)",
                    (run, name, encoded, cost),
                )

    def claim(self, run, worker):
        with self.transaction() as db:
            now = self.clock()
            db.execute(
                "UPDATE jobs SET status='exhausted' WHERE run=? AND status='pending' AND deadline<=? AND tries>=?",
                (run, now, self.attempts),
            )
            row = db.execute(
                "SELECT * FROM jobs WHERE run=? AND status='pending' AND deadline<=? ORDER BY cost DESC,name LIMIT 1",
                (run, now),
            ).fetchone()
            if row is None:
                pending = db.execute(
                    "SELECT count(*) FROM jobs WHERE run=? AND status='pending'", (run,)
                ).fetchone()[0]
                return {"state": "wait" if pending else "done"}
            token = uuid.uuid4().hex
            db.execute(
                "UPDATE jobs SET token=?,deadline=?,worker=?,tries=tries+1 WHERE run=? AND name=?",
                (token, now + self.ttl, worker, run, row["name"]),
            )
            db.execute(
                "INSERT INTO events VALUES(?,?,?,?,?)",
                (run, now, row["name"], "reclaim" if row["tries"] else "claim", worker),
            )
            return dict(
                state="leased",
                name=row["name"],
                nodes=json.loads(row["nodes"]),
                token=token,
                ttl=self.ttl,
            )

    def update(self, run, token, result=None):
        with self.transaction() as db:
            now = self.clock()
            row = db.execute(
                "SELECT * FROM jobs WHERE run=? AND token=? AND deadline>? AND status='pending'",
                (run, token, now),
            ).fetchone()
            if not row:
                return False
            if result is None:
                db.execute(
                    "UPDATE jobs SET deadline=? WHERE run=? AND token=?",
                    (now + self.ttl, run, token),
                )
            else:
                db.execute(
                    "UPDATE jobs SET status=?,xml=?,elapsed=? WHERE run=? AND token=?",
                    (result["status"], result["xml"], result["elapsed"], run, token),
                )
                db.execute(
                    "INSERT INTO events VALUES(?,?,?,?,?)",
                    (run, now, row["name"], result["status"], row["worker"]),
                )
            return True

    def report(self, run):
        with self.transaction() as db:
            rows = [
                dict(r)
                for r in db.execute(
                    "SELECT name,status,worker,tries,elapsed,xml FROM jobs WHERE run=? ORDER BY name",
                    (run,),
                )
            ]
            events = [
                dict(r)
                for r in db.execute(
                    "SELECT * FROM events WHERE run=? ORDER BY rowid", (run,)
                )
            ]
            return dict(
                jobs=rows,
                events=events,
                passed=bool(rows) and all(r["status"] == "passed" for r in rows),
            )

    def unstable(self):
        """Flag mixed results for an identical group. Changes between commits may explain them."""
        with self.transaction() as db:
            return [
                dict(row)
                for row in db.execute("""
                SELECT nodes, count(*) AS observations, sum(status='failed') AS failures
                FROM jobs WHERE status IN ('passed','failed') GROUP BY nodes
                HAVING count(DISTINCT status)>1 ORDER BY failures DESC""")
            ]
