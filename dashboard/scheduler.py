"""Background scheduler for periodic data refresh.

Runs independently of the Streamlit app to periodically check
NISR and BNR for new data publications and update the local database.

Usage:
    python -m dashboard.scheduler

Or run alongside the dashboard:
    python -m dashboard.scheduler &
    streamlit run dashboard/app.py
"""

import sys
import logging
from pathlib import Path

# Ensure project root is in path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.interval import IntervalTrigger

from dashboard.data.database import DatabaseManager
from dashboard.scrapers.bnr_scraper import BNRScraper
from dashboard.scrapers.nisr_scraper import NISRScraper
from dashboard.config import SCRAPE_INTERVAL_MINUTES

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def refresh_all():
    """Run all scrapers and update the database."""
    logger.info("Starting scheduled data refresh...")

    db = DatabaseManager()
    nisr = NISRScraper(db)
    bnr = BNRScraper(db)

    try:
        nisr_results = nisr.scrape_all()
        logger.info(f"NISR scrape results: {nisr_results}")
    except Exception as e:
        logger.error(f"NISR scrape failed: {e}")
        db.log_scrape("NISR", "all", "error", str(e))

    try:
        bnr_results = bnr.scrape_all()
        logger.info(f"BNR scrape results: {bnr_results}")
    except Exception as e:
        logger.error(f"BNR scrape failed: {e}")
        db.log_scrape("BNR", "all", "error", str(e))

    logger.info("Scheduled data refresh complete.")


def main():
    """Start the background scheduler."""
    logger.info(
        f"Starting data refresh scheduler (interval: {SCRAPE_INTERVAL_MINUTES} minutes)"
    )

    # Run immediately on startup
    refresh_all()

    # Schedule periodic runs
    scheduler = BlockingScheduler()
    scheduler.add_job(
        refresh_all,
        trigger=IntervalTrigger(minutes=SCRAPE_INTERVAL_MINUTES),
        id="refresh_all",
        name="Refresh macroeconomic data",
        replace_existing=True,
    )

    try:
        logger.info("Scheduler started. Press Ctrl+C to exit.")
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Scheduler stopped.")
        scheduler.shutdown()


if __name__ == "__main__":
    main()
