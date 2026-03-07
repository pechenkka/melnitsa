import logging
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

from app.background.sla_monitor import check_sla_breaches
from app.background.campaign_sender import process_scheduled_campaigns
from app.background.scheduled_publisher import (
    publish_scheduled_articles,
    unpublish_expired_articles,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

def create_scheduler() -> BlockingScheduler:
    scheduler = BlockingScheduler(timezone="UTC")


    scheduler.add_job(
        check_sla_breaches,
        CronTrigger(minute="*"),
        id="sla_monitor",
        name="SLA Breach Monitor",
        max_instances=1,
        replace_existing=True,
    )
    logger.info("Scheduled: SLA Monitor (every minute)")


    scheduler.add_job(
        process_scheduled_campaigns,
        CronTrigger(minute="*"),
        id="campaign_sender",
        name="Campaign Sender",
        max_instances=1,
        replace_existing=True,
    )
    logger.info("Scheduled: Campaign Sender (every minute)")


    scheduler.add_job(
        publish_scheduled_articles,
        CronTrigger(minute="*"),
        id="scheduled_publisher",
        name="Scheduled Publisher",
        max_instances=1,
        replace_existing=True,
    )
    logger.info("Scheduled: Scheduled Publisher (every minute)")


    scheduler.add_job(
        unpublish_expired_articles,
        CronTrigger(minute="5"),
        id="auto_unpublish",
        name="Auto-unpublish Expired Articles",
        max_instances=1,
        replace_existing=True,
    )
    logger.info("Scheduled: Auto-unpublish (every hour at :05)")

    return scheduler

def main():
    logger.info("=" * 60)
    logger.info("Alpha Terminal v1.2 Background Task Scheduler")
    logger.info("=" * 60)

    scheduler = create_scheduler()

    try:
        logger.info("Starting scheduler...")
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Shutting down scheduler...")
        scheduler.shutdown()
        logger.info("Scheduler stopped.")

if __name__ == "__main__":
    main()
