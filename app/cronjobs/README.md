# Cronjobs

This folder contains all scheduled tasks (cronjobs) for the application.

## Overview

Cronjobs are managed using **APScheduler** (Advanced Python Scheduler), which runs tasks in the background at specified times.

## Current Cronjobs

### 1. Profile Tips Notification
**File:** `profile_tips_notification.py`
**Schedule:** Daily at 12:00 PM UTC
**Purpose:** Send profile completion and verification reminders to users

**Logic:**
- **Case 1:** Users with profile >= 80% but not verified
  - Sends: "Verify Your Profile" notification
  - Message: "Please verify your identity to start matching with others."

- **Case 2:** Users with profile < 80%
  - Sends: "Complete your profile" notification
  - Message: "You are {X%} there! Complete your profile to boost your profile more."

**Notification Type:** `profile_tips`

---

### 2. Security Alerts
**File:** `security_alerts.py`
**Schedule:** Daily at 2:00 AM UTC
**Purpose:** Detect unusual login activity and send security alerts

**Logic:**
- Finds users with 3+ devices from 2+ different locations
- Sends: "Security Alert" notification
- Message: "We noticed unusual activity on your account. Tap to secure your profile."

**Notification Type:** `login_alerts`

---

## Real-time Login Detection

### New Device Login Detection
**Location:** `app/services/device_service.py`
**Trigger:** Real-time during login
**Purpose:** Notify users immediately when a new device is detected

**How it works:**
1. When a user logs in, the system checks if the device_id exists
2. If it's a new device, a notification is sent immediately
3. Notification includes device name and location (if available)

**Notification Details:**
- **Title:** "New Login Detected"
- **Subtitle:** "Your account was accessed on [Device Name] from [Location]."
- **Notification Type:** `login_alerts`
- **Redirection:** `device_management`

**Example:**
```
Title: New Login Detected
Subtitle: Your account was accessed on iPhone 14 Pro from Mumbai, India.
```

---

## Scheduler

**File:** `scheduler.py`

The scheduler manages all cronjobs and provides:
- Job scheduling with cron triggers
- Job execution monitoring
- Error handling and logging
- Job pause/resume functionality

### Key Functions

```python
init_scheduler()        # Initialize and start the scheduler
shutdown_scheduler()    # Gracefully shutdown the scheduler
print_scheduled_jobs()  # Print all scheduled jobs
pause_job(job_id)      # Pause a specific job
resume_job(job_id)     # Resume a paused job
```

---

## Adding a New Cronjob

### Step 1: Create the Cronjob File

Create a new file in `app/cronjobs/` (e.g., `my_cronjob.py`):

```python
"""
My Cronjob Description
"""
import asyncio
import logging
from app.core.database import get_database

logger = logging.getLogger(__name__)


async def my_async_task():
    """
    Your async task logic here
    """
    try:
        logger.info("[MY CRONJOB] Starting...")
        db = get_database()
        
        # Your logic here
        
        logger.info("[MY CRONJOB] Completed successfully")
    except Exception as e:
        logger.error(f"[MY CRONJOB] Error: {str(e)}")


def run_my_cronjob():
    """
    Synchronous wrapper for APScheduler
    """
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(my_async_task())
        loop.close()
    except Exception as e:
        logger.error(f"[MY CRONJOB] Error: {str(e)}")
```

### Step 2: Register in Scheduler

Edit `scheduler.py` and add:

```python
from app.cronjobs.my_cronjob import run_my_cronjob

# In init_scheduler() function:
scheduler.add_job(
    func=run_my_cronjob,
    trigger=CronTrigger(hour=14, minute=30),  # 2:30 PM UTC daily
    id='my_cronjob',
    name='My Cronjob',
    replace_existing=True
)
logger.info("✅ Scheduled: My Cronjob - Daily at 2:30 PM UTC")
```

### Step 3: Test

The cronjob will automatically start when the application starts.

---

## Cron Trigger Examples

```python
# Every day at 12:00 PM
CronTrigger(hour=12, minute=0)

# Every Monday at 9:00 AM
CronTrigger(day_of_week='mon', hour=9, minute=0)

# Every hour
CronTrigger(minute=0)

# Every 30 minutes
CronTrigger(minute='*/30')

# First day of every month at midnight
CronTrigger(day=1, hour=0, minute=0)

# Every weekday at 8:00 AM
CronTrigger(day_of_week='mon-fri', hour=8, minute=0)
```

---

## Monitoring

### View Scheduled Jobs

Jobs are logged on application startup:

```
================================================================================
Scheduled Cronjobs:
================================================================================
  📅 Profile Tips Notification
     ID: profile_tips_notification
     Next run: 2025-01-11 12:00:00+00:00
     Trigger: cron[hour='12', minute='0']
================================================================================
```

### Job Execution Logs

```
✅ Cronjob profile_tips_notification executed successfully
```

Or on error:

```
❌ Cronjob profile_tips_notification failed with exception: ...
```

---

## Configuration

### Timezone

All cronjobs run in **UTC** timezone by default.

To change timezone, edit `scheduler.py`:

```python
scheduler = BackgroundScheduler(
    timezone='Asia/Kolkata',  # Change to your timezone
    ...
)
```

### Job Defaults

```python
job_defaults={
    'coalesce': True,           # Combine missed executions
    'max_instances': 1,         # One instance at a time
    'misfire_grace_time': 300   # 5 minutes grace time
}
```

---

## Troubleshooting

### Cronjob Not Running

1. Check if scheduler is initialized:
   ```
   ✅ Cronjob scheduler initialized
   ```

2. Check scheduled jobs list in logs

3. Verify cron trigger syntax

### Database Connection Issues

Cronjobs use `get_database()` which may fail if MongoDB is not connected.

Always wrap database operations in try-except:

```python
try:
    db = get_database()
    # Your database operations
except Exception as e:
    logger.error(f"Database error: {e}")
```

---

## Best Practices

1. **Always use async/await** for database operations
2. **Add comprehensive logging** for debugging
3. **Handle exceptions gracefully** to prevent cronjob crashes
4. **Use meaningful job IDs** for easy identification
5. **Test cronjobs manually** before scheduling
6. **Monitor execution time** to avoid overlapping jobs
7. **Use UTC timezone** for consistency across servers

---

## Manual Testing

To test a cronjob manually without waiting for the schedule:

```python
# In Python shell or test script
from app.cronjobs.profile_tips_notification import run_profile_tips_cronjob

# Run the cronjob
run_profile_tips_cronjob()
```

---

## Dependencies

- **APScheduler** 3.10.4 - Task scheduling library
- **Motor** - Async MongoDB driver
- **FastAPI** - Web framework (for lifespan events)

---

## Notes

- Cronjobs run in background threads, not blocking the main application
- Each cronjob creates its own event loop for async operations
- Scheduler automatically handles missed jobs (coalesce mode)
- Jobs are persisted in memory (not in database)
- On application restart, jobs are rescheduled automatically

