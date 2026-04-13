"""
Daily Streak Notification Scheduler

Sends notifications to users who haven't opened the app today
"""

import asyncio
from datetime import datetime, date
from motor.motor_asyncio import AsyncIOMotorClient
from typing import List, Dict, Any
import logging
from app.core.config import settings
from app.services.realtime_notification_service import RealtimeNotificationService

logger = logging.getLogger(__name__)


class DailyStreakScheduler:
    """Scheduler for sending daily streak reminder notifications"""
    
    def __init__(self, mongodb_url: str, database_name: str):
        self.mongodb_url = mongodb_url
        self.database_name = database_name
        self.client = None
        self.db = None
    
    async def connect(self):
        """Connect to MongoDB"""
        try:
            self.client = AsyncIOMotorClient(self.mongodb_url)
            self.db = self.client[self.database_name]
            logger.info("✅ Daily Streak Scheduler connected to MongoDB")
        except Exception as e:
            logger.error(f"❌ Failed to connect to MongoDB: {e}")
            raise
    
    async def disconnect(self):
        """Disconnect from MongoDB"""
        if self.client:
            self.client.close()
            logger.info("✅ Daily Streak Scheduler disconnected from MongoDB")
    
    async def get_inactive_users_today(self) -> List[Dict[str, Any]]:
        """
        Get all users who haven't opened the app today
        
        Returns:
            List of user documents who need streak reminder
        """
        try:
            today = date.today().isoformat()  # YYYY-MM-DD format
            
            # Find users where last_streak_date is not today
            # This means they haven't called top-matches API today
            query = {
                "is_active": True,  # Only active users
                "$or": [
                    {"last_streak_date": {"$ne": today}},  # Last streak date is not today
                    {"last_streak_date": None}  # Never opened app
                ]
            }
            
            users_collection = self.db.users
            cursor = users_collection.find(
                query,
                {
                    "_id": 1,
                    "name": 1,
                    "username": 1,
                    "daily_streak_count": 1,
                    "last_streak_date": 1,
                    "devices": 1  # Need devices for FCM tokens
                }
            )
            
            users = await cursor.to_list(length=None)
            logger.info(f"Found {len(users)} users who haven't opened app today")
            
            return users
        except Exception as e:
            logger.error(f"Error getting inactive users: {e}")
            return []
    
    async def send_streak_reminder(self, user: Dict[str, Any]):
        """
        Send streak reminder notification to a single user
        
        Args:
            user: User document
        """
        try:
            user_id = str(user["_id"])
            user_name = user.get("name", "there")
            current_streak = user.get("daily_streak_count", 0)
            
            # Create notification service
            notification_service = RealtimeNotificationService(self.db)
            
            # Prepare notification data
            title = "Don't break your streak! 🔥"
            
            if current_streak > 0:
                subtitle = f"You're on a {current_streak}-day streak! Open the app to keep it going."
            else:
                subtitle = "Start your daily streak today and earn rewards points!"
            
            # Send notification
            await notification_service.send_daily_reward_notification(
                user_id=user_id,
                title=title,
                subtitle=subtitle
            )
            
            logger.info(f"✅ Sent streak reminder to user {user_id} (streak: {current_streak})")
            
        except Exception as e:
            logger.error(f"Error sending streak reminder to user {user.get('_id')}: {e}")
    
    async def run_daily_check(self):
        """
        Run the daily check and send notifications to inactive users
        
        This should be called once per day (e.g., at 6 PM)
        """
        try:
            logger.info("🔔 Starting daily streak check...")
            start_time = datetime.utcnow()
            
            # Get users who haven't opened app today
            inactive_users = await self.get_inactive_users_today()
            
            if not inactive_users:
                logger.info("No inactive users found. All users are active today! 🎉")
                return
            
            # Send notifications to all inactive users
            logger.info(f"Sending streak reminders to {len(inactive_users)} users...")
            
            # Send notifications in batches to avoid overwhelming the system
            batch_size = 50
            for i in range(0, len(inactive_users), batch_size):
                batch = inactive_users[i:i + batch_size]
                tasks = [self.send_streak_reminder(user) for user in batch]
                await asyncio.gather(*tasks, return_exceptions=True)
                
                # Small delay between batches
                if i + batch_size < len(inactive_users):
                    await asyncio.sleep(1)
            
            end_time = datetime.utcnow()
            duration = (end_time - start_time).total_seconds()
            
            logger.info(f"✅ Daily streak check completed in {duration:.2f}s")
            logger.info(f"📊 Sent {len(inactive_users)} notifications")
            
        except Exception as e:
            logger.error(f"❌ Error in daily streak check: {e}")
            import traceback
            traceback.print_exc()

