"""Autonomous APScheduler daemon: 3x/day India peak-hour mood-matched schedule across IG accounts."""

from __future__ import annotations

import logging
from typing import Sequence
from zoneinfo import ZoneInfo

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

from insta_agent.config import Settings
from insta_agent.db import Database
from insta_agent.insights import run_insights_sync
from insta_agent.instagram import InstagramClient
from insta_agent.models import AccountKey, Pillar
from insta_agent.notifier import send_telegram_message
from insta_agent.pipeline import run_reel_pipeline
from insta_agent.trends import build_daily_trend_brief

logger = logging.getLogger(__name__)

# 3x/day peak-hour mood-matched slots (IST) covering all 6 weighted categories in ALL_PILLARS
DAILY_SLOT_SCHEDULE: tuple[tuple[int, int, str, tuple[Pillar, ...]], ...] = (
    (9, 0, "slot_morning", ("motivational", "travel", "peace")),
    (15, 0, "slot_afternoon", ("love", "nostalgia", "relatable", "sarcasm", "lyrics")),
    (21, 0, "slot_night", ("emotional", "heartbreak", "betrayal")),
)
FOUR_PILLAR_SCHEDULE = DAILY_SLOT_SCHEDULE


def start_daemon(
    settings: Settings,
    *,
    accounts: Sequence[AccountKey] = ("en", "hi"),
    dry_run: bool = False,
) -> None:
    """Run the 24/7 autonomous schedule for one or both Instagram accounts."""
    tz = ZoneInfo(settings.timezone)
    scheduler = BlockingScheduler(timezone=tz)

    for idx, acct in enumerate(accounts):
        acct_settings = settings.for_account(acct)
        acct_db = Database(acct_settings.db_path)
        stagger_min = idx * 15  # Stagger second account by +15m to avoid concurrent CPU spikes

        def _make_trends(s: Settings = acct_settings, d: Database = acct_db, a: str = acct):
            def _job() -> None:
                logger.info("[%s] Running daily Trend Radar...", a)
                build_daily_trend_brief(s, d, mock=False)
            return _job

        def _make_publish(s: Settings = acct_settings, d: Database = acct_db, a: str = acct):
            def _job(slot_name: str, allowed_pillars: tuple[Pillar, ...]) -> None:
                chosen_pillar = d.pick_weighted_pillar(allowed_pillars=allowed_pillars)
                logger.info(
                    "[%s] Running scheduled Reel job (%s -> %s from %s, dry_run=%s)...",
                    a,
                    slot_name,
                    chosen_pillar,
                    allowed_pillars,
                    dry_run,
                )
                try:
                    run_reel_pipeline(s, d, pillar=chosen_pillar, dry_run=dry_run, mock=False)
                except Exception as exc:
                    logger.exception("[%s] Scheduled Reel job failed (%s): %s", a, slot_name, exc)
            return _job

        def _make_insights(s: Settings = acct_settings, d: Database = acct_db, a: str = acct):
            def _job() -> None:
                logger.info("[%s] Running weekly Sunday Insights loop...", a)
                try:
                    summary = run_insights_sync(s, d)
                    send_telegram_message(s, f"[{a.upper()}] Weekly Insights synced: {summary['weights']}")
                except Exception as exc:
                    logger.exception("[%s] Weekly Insights failed: %s", a, exc)
                    send_telegram_message(s, f"[ALERT][{a.upper()}] Weekly Insights failed: {exc}")
            return _job

        def _make_token_check(s: Settings = acct_settings, d: Database = acct_db, a: str = acct):
            def _job() -> None:
                if not s.has_meta:
                    return
                ig_client = InstagramClient(s, db=d)
                try:
                    res = ig_client.check_or_refresh_token()
                    days_left = res.get("days_left")
                    if isinstance(days_left, (int, float)) and days_left < 10:
                        send_telegram_message(
                            s,
                            f"[WARNING][{a.upper()}] Meta access token expires in {days_left} days. Please renew.",
                        )
                    elif res.get("refreshed") and res.get("access_token"):
                        send_telegram_message(
                            s,
                            f"[{a.upper()}] Instagram Login token refreshed via API.",
                        )
                except Exception as exc:
                    logger.warning("[%s] Token health check failed: %s", a, exc)
                    send_telegram_message(s, f"[ALERT][{a.upper()}] Token health check failed: {exc}")
                finally:
                    ig_client.close()
            return _job

        scheduler.add_job(
            _make_token_check(),
            CronTrigger(hour=6, minute=idx * 5, timezone=tz),
            id=f"{acct}_token_check",
        )
        scheduler.add_job(
            _make_trends(),
            CronTrigger(hour=7, minute=30 + stagger_min, timezone=tz),
            id=f"{acct}_trend_radar",
        )
        pub_fn = _make_publish()
        for hour, minute, slot_name, allowed_pillars in DAILY_SLOT_SCHEDULE:
            scheduler.add_job(
                pub_fn,
                CronTrigger(hour=hour, minute=minute + stagger_min, timezone=tz),
                args=[slot_name, allowed_pillars],
                id=f"{acct}_reel_{slot_name}",
            )
        scheduler.add_job(
            _make_insights(),
            CronTrigger(day_of_week="sun", hour=23, minute=stagger_min, timezone=tz),
            id=f"{acct}_weekly_insights",
        )

    logger.info(
        "Scheduler started for accounts=%s (3x/day peak-hour mood-matched at 09:00/15:00/21:00, timezone=%s, dry_run=%s).",
        list(accounts),
        settings.timezone,
        dry_run,
    )
    scheduler.start()
