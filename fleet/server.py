import os
import secrets
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from fleet.queue import Queue


def auth(authorization: str = Header()):
    if not secrets.compare_digest(
        authorization, "Bearer " + os.environ["FLEET_TOKEN"].strip()
    ):
        raise HTTPException(403)


app = FastAPI(dependencies=[Depends(auth)])
queue = Queue(os.getenv("FLEET_DB", "fleet.db"), float(os.getenv("TTL", "15")))


class Result(BaseModel):
    elapsed: int = Field(ge=0)
    status: Literal["passed", "failed"]
    xml: str = Field(max_length=4000000)


@app.post("/{run}/submit")
def submit(run: str, groups: dict[str, list[str]]):
    try:
        queue.submit(run, groups)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    return {"groups": len(groups)}


@app.post("/{run}/claim")
def claim(run: str, worker: str):
    return queue.claim(run, worker)


@app.post("/{run}/heartbeat")
def heartbeat(run: str, lease: str = Header()):
    return queue.update(run, lease)


@app.post("/{run}/finish")
def finish(run: str, result: Result, lease: str = Header()):
    return queue.update(run, lease, result.model_dump())


@app.get("/{run}")
def report(run: str):
    return queue.report(run)


@app.get("/{run}/dashboard", response_class=HTMLResponse)
def dashboard(run: str):
    import html

    rows = queue.report(run)["jobs"]
    return (
        "<h1>Worker assignments</h1><table><tr><th>Group<th>Worker<th>Tries<th>Result<th>ms</tr>"
        + "".join(
            "<tr>"
            + "".join(
                "<td>" + html.escape(str(r[k]))
                for k in ("name", "worker", "tries", "status", "elapsed")
            )
            + "</tr>"
            for r in rows
        )
        + "</table>"
    )


@app.get("/history/unstable")
def unstable():
    return queue.unstable()
