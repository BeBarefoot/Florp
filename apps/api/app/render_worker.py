"""Dispatch authorized waiting jobs once; resume receipt polling without resubmission."""
import asyncio
import logging
from fastapi import HTTPException
from sqlalchemy import update
from sqlmodel import Session, select
from .models import SceneRenderJob
from .plan_api import get_engine

ACTIVE = ('submitting', 'queued', 'running')


async def reconcile_once(after_id=''):
    from .scene_api import poll
    with Session(get_engine()) as session:
        rows = session.exec(select(SceneRenderJob).where(
            SceneRenderJob.status.in_(ACTIVE), SceneRenderJob.id > after_id
        ).order_by(SceneRenderJob.id).limit(20)).all()
        jobs = [(row.blueprint_id, row.id) for row in rows]
    gate = asyncio.Semaphore(4)

    async def check(bid, jid):
        async with gate:
            try:
                await asyncio.wait_for(poll(bid, jid), timeout=45)
            except HTTPException as exc:
                if exc.status_code != 404:
                    logging.getLogger(__name__).warning('Render reconciliation deferred: %s', jid)
            except Exception:
                # Log IDs only: provider exceptions can contain signed URLs.
                logging.getLogger(__name__).warning('Render reconciliation deferred: %s', jid)
    await asyncio.gather(*(check(*job) for job in jobs))
    return jobs[-1][1] if jobs else ''


async def dispatch_once():
    from .scene_api import dispatch
    with Session(get_engine()) as session:
        job = session.exec(select(SceneRenderJob).where(
            SceneRenderJob.status == "waiting"
        ).order_by(SceneRenderJob.created_at, SceneRenderJob.id).limit(1)).first()
        if not job:
            return
        bid, jid = job.blueprint_id, job.id
        claim = session.exec(update(SceneRenderJob).where(
            SceneRenderJob.id == jid, SceneRenderJob.status == "waiting"
        ).values(status="submitting"))
        session.commit()
        if claim.rowcount != 1:
            return
    # A crash after this point is ambiguous. Never requeue a submitting job.
    return await dispatch(bid, jid)


async def run():
    cursor = ''
    while True:
        try:
            await dispatch_once()
            cursor = await reconcile_once(cursor)
        except Exception:
            logging.getLogger(__name__).warning('Render reconciliation scan deferred')
        await asyncio.sleep(5)
