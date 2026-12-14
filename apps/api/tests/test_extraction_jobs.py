import asyncio
from uuid import uuid4
import pytest
from fastapi import HTTPException
from sqlmodel import Session

from app import main, plan_api
from app.extraction_jobs import enqueue, process_one
from app.models import ExtractionJob
from app.plan_model import PlanModel
from test_plan_api import client, plan


@pytest.mark.asyncio
async def test_lost_waiter_restart_and_replay(client, monkeypatch):
    _, bid = client
    key = uuid4()
    calls = []

    async def worker(*args, **kwargs):
        calls.append(bid)
        return PlanModel.model_validate(plan())

    monkeypatch.setattr(plan_api, "run_worker", worker)
    waiter = asyncio.create_task(enqueue(bid, key, 0, None))
    await asyncio.sleep(0)
    waiter.cancel()
    with pytest.raises(asyncio.CancelledError):
        await waiter
    with Session(main.engine) as session:
        session.get(ExtractionJob, str(key)).status = "running"
        session.commit()
    assert await process_one()
    assert not await process_one()
    assert (await enqueue(bid, key, 0, None))["revision"] == 1
    assert calls == [bid]


@pytest.mark.asyncio
async def test_stale_job_preserves_newer_edits(client):
    c, bid = client
    key = uuid4()
    with Session(main.engine) as session:
        session.add(ExtractionJob(id=str(key), blueprint_id=bid, expected_revision=0, options={}))
        session.commit()
    assert c.put(f"/blueprints/{bid}/plan", json={"expectedRevision": 0, "model": plan()}).is_success
    assert await process_one()
    with pytest.raises(HTTPException) as error:
        await enqueue(bid, key, 0, None)
    assert error.value.status_code == 409
    assert c.get(f"/blueprints/{bid}/plan").json()["revision"] == 1

    assert c.get("/health/jobs").json() == {"extraction": {"failed": 1}, "render": {}}
