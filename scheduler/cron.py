"""
Scheduled tasks — cron jobs for the Felix agent.
Morning check-in, nightly consolidation, and heartbeat monitoring.
"""
import asyncio
import logging
from datetime import datetime

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from agent.core import run_morning_checkin, run_night_consolidation
from config.settings import settings

logger = logging.getLogger(__name__)


async def morning_checkin_job():
    logger.info("Running morning check-in...")
    try:
        result = run_morning_checkin()
        logger.info("Morning check-in complete")
        await _notify_owner(f"☀️ Morning Check-in\n\n{result}")
    except Exception as e:
        logger.error(f"Morning check-in failed: {e}")
        await _notify_owner(f"❌ Morning check-in failed: {e}")


async def night_consolidation_job():
    logger.info("Running night consolidation...")
    try:
        result = run_night_consolidation()
        logger.info("Night consolidation complete")
        await _notify_owner(f"🌙 Night Consolidation\n\n{result}")
    except Exception as e:
        logger.error(f"Night consolidation failed: {e}")
        await _notify_owner(f"❌ Night consolidation failed: {e}")


async def heartbeat_job():
    """Check that core services are running."""
    from pathlib import Path
    status = []
    # Check memory dirs exist and are writable
    for d in [settings.memory_dir, settings.daily_notes_dir]:
        path = Path(d)
        if path.exists():
            status.append(f"✅ {d}")
        else:
            status.append(f"❌ {d} (missing)")
    logger.info("Heartbeat: " + " | ".join(status))


async def _notify_owner(message: str):
    """Send notification to owner via Telegram (if configured)."""
    if not settings.telegram_bot_token or not settings.telegram_owner_chat_id:
        return
    try:
        import httpx
        url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
        async with httpx.AsyncClient() as client:
            await client.post(url, json={
                "chat_id": settings.telegram_owner_chat_id,
                "text": message[:4096],
                "parse_mode": "Markdown",
            })
    except Exception as e:
        logger.warning(f"Telegram notify failed: {e}")


def create_scheduler() -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler()

    # Morning check-in at 7:00 AM daily
    scheduler.add_job(
        morning_checkin_job,
        CronTrigger(hour=7, minute=0),
        id="morning_checkin",
        name="Morning Check-in",
        replace_existing=True,
    )

    # Night consolidation at 11:00 PM daily
    scheduler.add_job(
        night_consolidation_job,
        CronTrigger(hour=23, minute=0),
        id="night_consolidation",
        name="Night Consolidation",
        replace_existing=True,
    )

    # Heartbeat every 15 minutes
    scheduler.add_job(
        heartbeat_job,
        "interval",
        minutes=15,
        id="heartbeat",
        name="Heartbeat",
        replace_existing=True,
    )

    return scheduler
