"""Background scheduler worker for queued TikTok video publishes."""

from __future__ import annotations

import asyncio
import logging
import time
from pathlib import Path

from .config import Settings
from .db import StudioDB
from .tiktok import TikTokApiError, TikTokClient

logger = logging.getLogger("shorts_studio_pro.scheduler")


async def execute_publish_job(db: StudioDB, tiktok: TikTokClient, job_id: str) -> dict:
    job = db.get_job(job_id)
    if not job:
        raise TikTokApiError(f"Job not found: {job_id}")

    video_path = Path(job["video_path"])
    db.update_job(job_id, status="uploading", error="")
    try:
        res = await tiktok.publish_video_file(
            open_id=job["open_id"],
            video_path=video_path,
            title=job["title"],
            privacy_level=job["privacy_level"],
            allow_comment=bool(job["allow_comment"]),
            allow_duet=bool(job["allow_duet"]),
            allow_stitch=bool(job["allow_stitch"]),
            brand_content_toggle=bool(job["brand_content_toggle"]),
            brand_organic_toggle=bool(job["brand_organic_toggle"]),
            mode=job["mode"],
        )
        publish_id = res["publish_id"]
        db.update_job(
            job_id,
            status="submitted",
            tiktok_publish_id=publish_id,
            tiktok_status="PROCESSING_UPLOAD",
            error="",
        )
        try:
            if video_path.is_file():
                video_path.unlink()
        except OSError:
            pass
        return db.get_job(job_id) or job
    except Exception as exc:
        logger.exception("Publish job %s failed", job_id)
        db.update_job(job_id, status="failed", error=str(exc))
        raise


async def scheduler_loop(settings: Settings, db: StudioDB, tiktok: TikTokClient, stop_event: asyncio.Event) -> None:
    while not stop_event.is_set():
        try:
            due = db.due_scheduled_jobs(int(time.time()))
            for job in due:
                if stop_event.is_set():
                    break
                try:
                    await execute_publish_job(db, tiktok, job["id"])
                except Exception:
                    continue
        except Exception:
            logger.exception("Scheduler loop tick failed")
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=settings.scheduler_poll_seconds)
        except asyncio.TimeoutError:
            pass
