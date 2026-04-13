"""
Daily Cosmic Insights Service

Generates personalized daily cosmic insights using AI and caches them in database.
Insights are generated once per day and reused for subsequent requests.
"""

from typing import Dict, Any, Optional
from datetime import datetime, date
from motor.motor_asyncio import AsyncIOMotorDatabase
from bson import ObjectId
import json
from openai import AsyncOpenAI
from app.core.config import settings


class DailyCosmicInsightsService:
    """Service for generating and caching daily cosmic insights"""

    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db
        self.insights_collection = db.daily_cosmic_insights
        self.users_collection = db.users
        self.client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)

    async def get_or_generate_daily_insight(self, user_id: str) -> Optional[Dict[str, Any]]:
        """
        Get today's cosmic insight for user. Generate if not exists.

        Args:
            user_id: User's ID

        Returns:
            Dictionary with cosmic insight or None if error
        """
        import time
        import logging

        logger = logging.getLogger(__name__)
        start_time = time.time()

        try:
            # Get today's date (UTC)
            t1 = time.time()
            today = datetime.utcnow().date()
            today_str = today.isoformat()  # YYYY-MM-DD format
            logger.info(f"      ⏱️  get today's date: {(time.time() - t1)*1000:.2f}ms")

            # Check if insight already exists for today
            t2 = time.time()
            existing_insight = await self.insights_collection.find_one({
                "user_id": user_id,
                "date": today_str
            })
            logger.info(f"      ⏱️  check DB for existing insight: {(time.time() - t2)*1000:.2f}ms")

            if existing_insight:
                logger.info(f"      ✅ Found cached insight for user {user_id} on {today_str}")
                logger.info(f"      ⏱️  total get_or_generate_daily_insight: {(time.time() - start_time)*1000:.2f}ms")
                return {
                    "insight": existing_insight["insight"],
                    "date": existing_insight["date"],
                    "generated_at": existing_insight["generated_at"],
                    "is_cached": True
                }

            # No insight for today - generate new one
            logger.warning(f"      ⚠️  No cached insight - generating new cosmic insight for user {user_id} on {today_str}")

            # Fetch user data
            t3 = time.time()
            user = await self.users_collection.find_one({"_id": ObjectId(user_id)})
            logger.info(f"      ⏱️  fetch user data: {(time.time() - t3)*1000:.2f}ms")

            if not user:
                logger.error(f"      ❌ User {user_id} not found")
                return None

            # Generate insight using AI (OpenAI GPT-4o-mini is faster)
            t4 = time.time()
            logger.warning(f"      🤖 Calling OpenAI API to generate cosmic insight...")
            insight_text = await self._generate_cosmic_insight(user, today)
            logger.warning(f"      ⏱️  generate cosmic insight with AI: {(time.time() - t4)*1000:.2f}ms")

            if not insight_text:
                logger.error(f"      ❌ Failed to generate insight for user {user_id}")
                return None

            # Store in database
            t5 = time.time()
            insight_doc = {
                "user_id": user_id,
                "date": today_str,
                "insight": insight_text,
                "generated_at": datetime.utcnow(),
                "created_at": datetime.utcnow()
            }

            await self.insights_collection.insert_one(insight_doc)
            logger.info(f"      ⏱️  save insight to DB: {(time.time() - t5)*1000:.2f}ms")
            logger.info(f"      ✅ Saved new insight for user {user_id} on {today_str}")

            logger.info(f"      ⏱️  total get_or_generate_daily_insight: {(time.time() - start_time)*1000:.2f}ms")

            return {
                "insight": insight_text,
                "date": today_str,
                "generated_at": insight_doc["generated_at"],
                "is_cached": False
            }

        except Exception as e:
            logger.error(f"      ❌ Error getting/generating daily insight: {e}")
            import traceback
            traceback.print_exc()
            return None

    async def _generate_cosmic_insight(self, user: Dict[str, Any], today: date) -> Optional[str]:
        """
        Generate cosmic insight using OpenAI GPT-4o-mini

        Args:
            user: User document
            today: Today's date

        Returns:
            Cosmic insight text or None if error
        """
        try:
            # Prepare user data
            user_data = self._prepare_user_data(user)

            # Create prompt
            prompt = self._create_insight_prompt(user_data, today)

            # Call OpenAI API
            response = await self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                max_tokens=512,
                temperature=0.8  # Higher temperature for more creative insights
            )

            # Extract response
            insight_text = response.choices[0].message.content.strip()

            return insight_text

        except Exception as e:
            print(f"❌ Error generating cosmic insight with AI: {e}")
            return None

    def _prepare_user_data(self, user: Dict[str, Any]) -> Dict[str, Any]:
        """Prepare user data for AI prompt"""
        return {
            "name": user.get("name", ""),
            "gender": user.get("gender", ""),
            "dob": user.get("dob", ""),
            "birth_time": user.get("birth_time", ""),
            "place_of_birth": user.get("place_of_birth", ""),
            "interests": user.get("interests", []),
            "relationship_goal": user.get("relationship_goal", [])
        }

    def _create_insight_prompt(self, user_data: Dict[str, Any], today: date) -> str:
        """Create prompt for generating cosmic insight"""

        # Format today's date nicely
        today_formatted = today.strftime("%d %b %Y")  # e.g., "16 Oct 2025"

        prompt = f"""You are a cosmic astrology expert. Generate a personalized daily cosmic tip for this user.

**User Information:**
- Name: {user_data.get('name', 'User')}
- Gender: {user_data.get('gender', 'Not specified')}
- Date of Birth: {user_data.get('dob', 'Not specified')}
- Birth Time: {user_data.get('birth_time', 'Not specified')}
- Place of Birth: {user_data.get('place_of_birth', 'Not specified')}
- Interests: {', '.join(user_data.get('interests', [])) if user_data.get('interests') else 'Not specified'}
- Relationship Goals: {', '.join(user_data.get('relationship_goal', [])) if user_data.get('relationship_goal') else 'Not specified'}

**Today's Date:** {today_formatted}

**Task:**
Generate a personalized cosmic tip of the day for this user. The tip should:
1. Be related to relationships, love, and connections
2. Reference cosmic energies, planetary alignments, or astrological insights
3. Be encouraging and actionable
4. Be short and concise sentences (less than 200 characters)
5. Feel personal and relevant to the user
6. Mention specific planets or cosmic elements (e.g., Venus, Mars, Moon, cosmic energies)

**Example Format:**
"Venus in your chart enhances connection today - reach out to someone new. The cosmic energies are aligned for meaningful conversations."

**Important:**
- Return ONLY the short cosmic tip text, no additional formatting or labels
- Do NOT include "Cosmic Tip of the day:" or any header
- Make it feel mystical and astrological
- Focus on love, relationships, and connections

Generate the cosmic tip now:"""

        return prompt

