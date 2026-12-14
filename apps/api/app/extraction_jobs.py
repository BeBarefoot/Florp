"""Single local consumer. Revision checks protect edits across restart."""
import asyncio
import logging
from time import perf_counter
from uuid import UUID

from fastapi import HTTPException
from sqlmodel import Session, select
from .models import ExtractionJob, PlanRevision
from .plan_api import (EXTRACTION_VERSION, Extract, blueprint, get_engine, latest,
                       tracked_extract)


async def enqueue(bid, key, expected, body):
    options = body.model_dump(mode="json") if body else {}
    with Session(get_engine()) as session:
        blueprint(session, bid)
        job = session.get(ExtractionJob, str(key))
        if job:
            if (job.blueprint_id, job.expected_revision, job.options) != (bid, expected, options):
                raise HTTPException(409, "Extraction key already used for different inputs")
        else:
            row = latest(session, bid)
            if (row.revision if row else 0) != expected:
                raise HTTPException(409, "Plan changed before extraction")
            active = session.exec(select(ExtractionJob).where(
                ExtractionJob.blueprint_id == bid, ExtractionJob.status.in_(("waiting", "running"))
            )).first()
            if active:
                if (active.expected_revision, active.options) != (expected, options):
                    raise HTTPException(409, "Another extraction is active for this floor")
                key = active.id
            else:
                session.add(ExtractionJob(id=str(key), blueprint_id=bid,
                                          expected_revision=expected, options=options))
                session.commit()
    # Preserve the existing response contract. A disconnected client only loses
    # this waiter, never the independently scheduled worker.
    while True:
        await asyncio.sleep(.25)
        with Session(get_engine()) as session:
            job = session.get(ExtractionJob, str(key))
            if not job:
                raise HTTPException(404, "Extraction no longer exists")
            if job.status == "failed":
                raise HTTPException(job.code, job.error)
            if job.status == "complete":
                row = session.exec(select(PlanRevision).where(
                    PlanRevision.blueprint_id == bid, PlanRevision.revision == expected + 1
                )).first()
                if not row:
                    raise HTTPException(409, "Extraction revision no longer exists")
                return {"revision": row.revision, "model": row.model,
                        "latestExtractionVersion": EXTRACTION_VERSION}


async def process_one():
    # The workspace lock grants one consumer. Running rows from a previous
    # process have no committed result and are safe to recompute locally.
    with Session(get_engine()) as session:
        job = session.exec(select(ExtractionJob).where(
            ExtractionJob.status.in_(("waiting", "running"))
        ).order_by(ExtractionJob.created_at).limit(1)).first()
        if not job:
            return False
        jid, bid, expected, options = job.id, job.blueprint_id, job.expected_revision, job.options
        job.status = "running"
        session.commit()
    started = perf_counter()
    try:
        await tracked_extract(bid, expected, Extract.model_validate(options), UUID(jid), jid)
        logging.getLogger("uvicorn.error").info(
            "Extraction finished job=%s elapsed_ms=%d", jid, (perf_counter()-started)*1000)
        return True
    except HTTPException as exc:
        if asyncio.current_task().cancelling():
            raise asyncio.CancelledError()
        code, error = exc.status_code, str(exc.detail)[:600]
    except Exception:
        code, error = 500, "Could not finish extraction. Saved edits are unchanged."
    logging.getLogger("uvicorn.error").warning(
        "Extraction failed job=%s code=%d elapsed_ms=%d", jid, code, (perf_counter()-started)*1000)
    with Session(get_engine()) as session:
        job = session.get(ExtractionJob, jid)
        if job and job.status == "running":
            job.status, job.code, job.error = "failed", code, error
            session.commit()
    return True


async def process_queue():
    while True:
        try:
            if await process_one():
                continue
        except Exception:
            logging.getLogger(__name__).warning("Local extraction queue unavailable")
        await asyncio.sleep(.4)
