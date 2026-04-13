"""
Cronjob Scheduler using APScheduler

Manages all scheduled tasks/cronjobs for the application.
"""
import logging
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.events import EVENT_JOB_EXECUTED, EVENT_JOB_ERROR
from datetime import datetime

from app.cronjobs.profile_tips_notification import run_profile_tips_cronjob
from app.cronjobs.security_alerts import run_security_alerts_cronjob

logger = logging.getLogger(__name__)

# Global scheduler instance
scheduler = None


def job_listener(event):
    """
    Listener for job execution events
    Logs job execution status
    """
    if event.exception:
        logger.error(f"❌ Cronjob {event.job_id} failed with exception: {event.exception}")
    else:
        logger.info(f"✅ Cronjob {event.job_id} executed successfully")


def init_scheduler():
    """
    Initialize and configure the APScheduler

    Scheduled Jobs:
    1. Profile Tips Notification - Daily at 12:00 PM UTC
    2. Security Alerts - Daily at 2:00 AM UTC
    """
    global scheduler
    
    if scheduler is not None:
        logger.warning("Scheduler already initialized")
        return scheduler
    
    logger.info("=" * 80)
    logger.info("Initializing Cronjob Scheduler...")
    logger.info("=" * 80)
    
    # Create scheduler with background thread
    scheduler = BackgroundScheduler(
        timezone='UTC',
        job_defaults={
            'coalesce': True,  # Combine multiple missed executions into one
            'max_instances': 1,  # Only one instance of each job at a time
            'misfire_grace_time': 300  # 5 minutes grace time for missed jobs
        }
    )
    
    # Add event listener
    scheduler.add_listener(job_listener, EVENT_JOB_EXECUTED | EVENT_JOB_ERROR)
    
    # ========== Job 1: Profile Tips Notification ==========
    # Runs daily at 12:00 PM UTC
    scheduler.add_job(
        func=run_profile_tips_cronjob,
        trigger=CronTrigger(hour=12, minute=0),  # 12:00 PM UTC daily
        id='profile_tips_notification',
        name='Profile Tips Notification',
        replace_existing=True
    )
    logger.info("✅ Scheduled: Profile Tips Notification - Daily at 12:00 PM UTC")

    # ========== Job 2: Security Alerts ==========
    # Runs daily at 2:00 AM UTC
    scheduler.add_job(
        func=run_security_alerts_cronjob,
        trigger=CronTrigger(hour=2, minute=0),  # 2:00 AM UTC daily
        id='security_alerts',
        name='Security Alerts',
        replace_existing=True
    )
    logger.info("✅ Scheduled: Security Alerts - Daily at 2:00 AM UTC")

    # Start the scheduler
    scheduler.start()
    logger.info("=" * 80)
    logger.info("✅ Cronjob Scheduler started successfully")
    logger.info(f"   Current time (UTC): {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("=" * 80)
    
    # Print all scheduled jobs
    print_scheduled_jobs()
    
    return scheduler


def print_scheduled_jobs():
    """
    Print all scheduled jobs with their next run times
    """
    if scheduler is None:
        logger.warning("Scheduler not initialized")
        return
    
    jobs = scheduler.get_jobs()
    
    if not jobs:
        logger.info("No jobs scheduled")
        return
    
    logger.info("\n" + "=" * 80)
    logger.info("Scheduled Cronjobs:")
    logger.info("=" * 80)
    
    for job in jobs:
        logger.info(f"  📅 {job.name}")
        logger.info(f"     ID: {job.id}")
        logger.info(f"     Next run: {job.next_run_time}")
        logger.info(f"     Trigger: {job.trigger}")
        logger.info("")
    
    logger.info("=" * 80)


def shutdown_scheduler():
    """
    Shutdown the scheduler gracefully
    """
    global scheduler
    
    if scheduler is None:
        logger.warning("Scheduler not initialized, nothing to shutdown")
        return
    
    logger.info("Shutting down cronjob scheduler...")
    scheduler.shutdown(wait=True)
    scheduler = None
    logger.info("✅ Cronjob scheduler shut down successfully")


def get_scheduler():
    """
    Get the scheduler instance
    
    Returns:
        BackgroundScheduler: The scheduler instance
    """
    return scheduler


def pause_job(job_id: str):
    """
    Pause a specific job
    
    Args:
        job_id: Job ID to pause
    """
    if scheduler is None:
        logger.error("Scheduler not initialized")
        return
    
    scheduler.pause_job(job_id)
    logger.info(f"⏸️  Paused job: {job_id}")


def resume_job(job_id: str):
    """
    Resume a paused job
    
    Args:
        job_id: Job ID to resume
    """
    if scheduler is None:
        logger.error("Scheduler not initialized")
        return
    
    scheduler.resume_job(job_id)
    logger.info(f"▶️  Resumed job: {job_id}")

