"""
AI Compatibility Service
Generates 8 Dimensions of Compatibility using OpenAI GPT-4o-mini
"""

from typing import Dict, Any, List
import json
from datetime import datetime, date, time
from openai import AsyncOpenAI
from app.core.config import settings


class AICompatibilityService:
    """Service for generating AI-powered compatibility dimensions"""

    # 8 Dimensions of Compatibility
    DIMENSIONS = [
        "Energy Alignment",
        "Magnetic Connection",
        "Cosmic Timing",
        "Passion & Intimacy",
        "Mind Harmony",
        "Life Rhythms",
        "Heart Sync",
        "Wellness & Vitality"
    ]

    def __init__(self):
        """Initialize OpenAI client"""
        self.client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)

    def _prepare_user_data(self, user: Dict[str, Any]) -> Dict[str, Any]:
        """
        Extract relevant user data for compatibility analysis

        Args:
            user: User document from database

        Returns:
            Cleaned user data for AI analysis
        """
        # Convert date/time objects to strings for JSON serialization
        dob = user.get("dob")
        if isinstance(dob, (datetime, date)):
            dob = dob.strftime("%Y-%m-%d") if hasattr(dob, 'strftime') else str(dob)
        elif dob:
            dob = str(dob)

        birth_time = user.get("birth_time")
        if isinstance(birth_time, (datetime, time)):
            birth_time = birth_time.strftime("%H:%M:%S") if hasattr(birth_time, 'strftime') else str(birth_time)
        elif birth_time:
            birth_time = str(birth_time)

        return {
            "name": user.get("name", "User"),
            "age": user.get("age"),
            "gender": user.get("gender"),
            "bio": user.get("bio"),
            "height": user.get("height"),
            "language": user.get("language", []),
            "religion": user.get("religion"),
            "place_of_birth": user.get("place_of_birth"),
            "birth_time": birth_time,
            "dob": dob,

            # Preferences
            "relationship_goal": user.get("relationship_goal", []),
            "interests": user.get("interests", []),
            "values_in_person": user.get("values_in_person", []),
            "reason_for_joining": user.get("reason_for_joining"),

            # Lifestyle
            "lifestyle": user.get("lifestyle", {}),
            "family": user.get("family", {}),

            # Work & Education
            "work": user.get("work", {}),
            "education": user.get("education", {}),

            # Kundli data (if available)
            "kundli": {
                "rashi": user.get("kundli", {}).get("rashi"),
                "nakshatra": user.get("kundli", {}).get("nakshatra"),
                "moon_sign": user.get("kundli", {}).get("moon_sign"),
            } if user.get("kundli") else None
        }

    def _create_prompt(self, current_user_data: Dict[str, Any], matched_user_data: Dict[str, Any]) -> str:
        """
        Create prompt for Claude to analyze compatibility

        Args:
            current_user_data: Current user's data
            matched_user_data: Matched user's data

        Returns:
            Formatted prompt string
        """
        prompt = f"""You are an expert relationship compatibility analyst specializing in holistic compatibility assessment. Analyze the compatibility between these two individuals across 8 specific dimensions.

**Current User Profile:**
{json.dumps(current_user_data, indent=2)}

**Matched User Profile:**
{json.dumps(matched_user_data, indent=2)}

**Task:**
Analyze their compatibility across these 8 dimensions and provide a percentage score (0-100) for each:

1. **Energy Alignment** - How well their energy levels, activity preferences, and daily rhythms match
2. **Magnetic Connection** - The natural attraction and chemistry based on personalities and interests
3. **Cosmic Timing** - Astrological compatibility based on birth details, kundli, and life phases
4. **Passion & Intimacy** - Emotional depth, romantic compatibility, and relationship goals alignment
5. **Mind Harmony** - Intellectual compatibility, communication styles, and shared values
6. **Life Rhythms** - Lifestyle compatibility including habits, routines, and life priorities
7. **Heart Sync** - Emotional intelligence, empathy, and family values alignment
8. **Wellness & Vitality** - Health consciousness, fitness habits, and overall wellbeing compatibility

**Important Guidelines:**
- Consider ALL available data: interests, values, lifestyle, work, education, kundli, family preferences
- Be realistic and nuanced - not all dimensions need to be high
- Higher scores (70-100%) indicate strong compatibility in that dimension
- Medium scores (40-69%) indicate moderate compatibility with room for growth
- Lower scores (0-39%) indicate potential challenges in that dimension
- Base scores on concrete data points, not assumptions

**Output Format (JSON only, no explanation):**
{{
  "energy_alignment": 75,
  "magnetic_connection": 82,
  "cosmic_timing": 68,
  "passion_intimacy": 90,
  "mind_harmony": 85,
  "life_rhythms": 72,
  "heart_sync": 88,
  "wellness_vitality": 65
}}

Respond with ONLY the JSON object, no additional text."""

        return prompt

    async def generate_compatibility_dimensions(
        self,
        current_user: Dict[str, Any],
        matched_user: Dict[str, Any]
    ) -> Dict[str, int]:
        """
        Generate 8 dimensions of compatibility using Claude AI

        Args:
            current_user: Current user document
            matched_user: Matched user document

        Returns:
            Dictionary with 8 dimension scores (0-100)
        """
        import time
        import logging

        logger = logging.getLogger(__name__)

        try:
            # Prepare user data
            t1 = time.time()
            current_user_data = self._prepare_user_data(current_user)
            matched_user_data = self._prepare_user_data(matched_user)
            logger.info(f"      ⏱️  prepare user data: {(time.time() - t1)*1000:.2f}ms")

            # Create prompt
            t2 = time.time()
            prompt = self._create_prompt(current_user_data, matched_user_data)
            logger.info(f"      ⏱️  create prompt: {(time.time() - t2)*1000:.2f}ms")

            # Call OpenAI API (GPT-4o-mini is faster than Claude)
            t3 = time.time()
            logger.info(f"      🤖 Calling OpenAI API (model: gpt-4o-mini)...")
            response = await self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                max_tokens=1024,
                temperature=0.7
            )
            api_time = (time.time() - t3) * 1000
            logger.info(f"      ⏱️  OpenAI API call: {api_time:.2f}ms")

            # Extract response
            t4 = time.time()
            response_text = response.choices[0].message.content.strip()
            logger.info(f"      ⏱️  extract response: {(time.time() - t4)*1000:.2f}ms")

            # Parse JSON response
            t5 = time.time()
            dimensions = json.loads(response_text)
            logger.info(f"      ⏱️  parse JSON: {(time.time() - t5)*1000:.2f}ms")

            # Validate and ensure all dimensions are present
            t6 = time.time()
            default_dimensions = {
                "energy_alignment": 50,
                "magnetic_connection": 50,
                "cosmic_timing": 50,
                "passion_intimacy": 50,
                "mind_harmony": 50,
                "life_rhythms": 50,
                "heart_sync": 50,
                "wellness_vitality": 50
            }

            # Merge with defaults to ensure all keys exist
            result = {**default_dimensions, **dimensions}

            # Ensure all values are integers between 0-100
            for key in result:
                result[key] = max(0, min(100, int(result[key])))

            logger.info(f"      ⏱️  validate dimensions: {(time.time() - t6)*1000:.2f}ms")

            return result

        except json.JSONDecodeError as e:
            logger.error(f"      ❌ Error parsing AI response: {e}")
            logger.error(f"      Response text: {response_text}")
            # Return default scores if parsing fails
            return {
                "energy_alignment": 50,
                "magnetic_connection": 50,
                "cosmic_timing": 50,
                "passion_intimacy": 50,
                "mind_harmony": 50,
                "life_rhythms": 50,
                "heart_sync": 50,
                "wellness_vitality": 50
            }

        except Exception as e:
            logger.error(f"      ❌ Error generating AI compatibility dimensions: {e}")
            import traceback
            traceback.print_exc()
            # Return default scores if API call fails
            return {
                "energy_alignment": 50,
                "magnetic_connection": 50,
                "cosmic_timing": 50,
                "passion_intimacy": 50,
                "mind_harmony": 50,
                "life_rhythms": 50,
                "heart_sync": 50,
                "wellness_vitality": 50
            }

    def format_dimensions_for_response(self, dimensions: Dict[str, int]) -> List[Dict[str, Any]]:
        """
        Format dimensions for API response with proper naming

        Args:
            dimensions: Dictionary with dimension scores

        Returns:
            List of dimension objects with name and percentage
        """
        dimension_mapping = {
            "energy_alignment": "Energy Alignment",
            "magnetic_connection": "Magnetic Connection",
            "cosmic_timing": "Cosmic Timing",
            "passion_intimacy": "Passion & Intimacy",
            "mind_harmony": "Mind Harmony",
            "life_rhythms": "Life Rhythms",
            "heart_sync": "Heart Sync",
            "wellness_vitality": "Wellness & Vitality"
        }

        return [
            {
                "dimension": dimension_mapping[key],
                "percentage": value
            }
            for key, value in dimensions.items()
        ]

    def _create_cosmic_breakdown_prompt(
        self,
        current_user_data: Dict[str, Any],
        matched_user_data: Dict[str, Any]
    ) -> str:
        """
        Create prompt for generating Cosmic Breakdown analysis

        Args:
            current_user_data: Current user's data
            matched_user_data: Matched user's data

        Returns:
            Formatted prompt string
        """
        prompt = f"""You are an expert astrologer analyzing the cosmic compatibility between two individuals.

**Current User Profile:**
{json.dumps(current_user_data, indent=2)}

**Matched User Profile:**
{json.dumps(matched_user_data, indent=2)}

**Task:**
Analyze their astrological compatibility and provide insights on 4 key cosmic aspects:

1. **Sun-Moon Harmony** - Emotional understanding between their sun and moon signs
2. **Venus-Mars Trine** - Physical attraction and romantic chemistry
3. **Mercury Alignment** - Communication clarity and intellectual connection
4. **Jupiter-Jupiter Sync** - Shared life values and growth potential

For each aspect, provide:
- A compatibility status: "Strong Connection", "Magnetic Chemistry", "Effortless Conversation", "Mutual Growth", "Good Alignment", "Moderate Connection", or "Needs Work"
- A brief description (5-8 words)

Also provide:
- A personalized compatibility quote (1-2 sentences) that captures their unique connection

**Output Format (JSON only, no explanation):**
{{
  "sun_moon_harmony": {{
    "status": "Strong Connection",
    "description": "Emotional understanding"
  }},
  "venus_mars_trine": {{
    "status": "Magnetic Chemistry",
    "description": "Physical attraction"
  }},
  "mercury_alignment": {{
    "status": "Effortless Conversation",
    "description": "Communication clarity"
  }},
  "jupiter_jupiter_sync": {{
    "status": "Mutual Growth",
    "description": "Shared life values"
  }},
  "compatibility_quote": "You're both dreamers with fire — your creativity meets their optimism. Great potential for a long-term, emotionally intelligent relationship."
}}

Respond with ONLY the JSON object, no additional text."""

        return prompt

    def _create_numerology_prompt(
        self,
        current_user_data: Dict[str, Any],
        matched_user_data: Dict[str, Any]
    ) -> str:
        """
        Create prompt for generating Numerology Harmony analysis

        Args:
            current_user_data: Current user's data
            matched_user_data: Matched user's data

        Returns:
            Formatted prompt string
        """
        prompt = f"""You are an expert numerologist analyzing the numerological compatibility between two individuals.

**Current User Profile:**
Name: {current_user_data.get('name', 'User')}
Date of Birth: {current_user_data.get('dob', 'Unknown')}
Gender: {current_user_data.get('gender', 'Unknown')}

**Matched User Profile:**
Name: {matched_user_data.get('name', 'User')}
Date of Birth: {matched_user_data.get('dob', 'Unknown')}
Gender: {matched_user_data.get('gender', 'Unknown')}

**Task:**
Calculate their Life Path numbers and provide numerological insights:

1. Calculate Life Path number for each person (1-9, 11, 22, or 33)
2. Provide a personality trait description for each Life Path (2-3 words)

**Life Path Calculation:**
- Add all digits of birth date (day + month + year)
- Reduce to single digit (except 11, 22, 33)
- Example: 1990-05-15 → 1+9+9+0+0+5+1+5 = 30 → 3+0 = 3

**Output Format (JSON only, no explanation):**
{{
  "current_user": {{
    "life_path": 7,
    "trait": "Seeker of truth"
  }},
  "matched_user": {{
    "life_path": 3,
    "trait": "Creative communicator"
  }}
}}

Respond with ONLY the JSON object, no additional text."""

        return prompt


    async def generate_cosmic_breakdown(
        self,
        current_user: Dict[str, Any],
        matched_user: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Generate Cosmic Breakdown analysis using Claude AI

        Args:
            current_user: Current user document
            matched_user: Matched user document

        Returns:
            Dictionary with cosmic breakdown data
        """
        try:
            # Prepare user data
            current_user_data = self._prepare_user_data(current_user)
            matched_user_data = self._prepare_user_data(matched_user)

            # Create prompt
            prompt = self._create_cosmic_breakdown_prompt(current_user_data, matched_user_data)

            # Call OpenAI API
            response = await self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                max_tokens=1024,
                temperature=0.7
            )

            # Extract response
            response_text = response.choices[0].message.content.strip()

            # Parse JSON response
            cosmic_data = json.loads(response_text)

            # Format for response
            return {
                "aspects": [
                    {
                        "name": "Sun-Moon Harmony",
                        "status": cosmic_data.get("sun_moon_harmony", {}).get("status", "Good Alignment"),
                        "description": cosmic_data.get("sun_moon_harmony", {}).get("description", "Emotional understanding")
                    },
                    {
                        "name": "Venus-Mars Trine",
                        "status": cosmic_data.get("venus_mars_trine", {}).get("status", "Magnetic Chemistry"),
                        "description": cosmic_data.get("venus_mars_trine", {}).get("description", "Physical attraction")
                    },
                    {
                        "name": "Mercury Alignment",
                        "status": cosmic_data.get("mercury_alignment", {}).get("status", "Effortless Conversation"),
                        "description": cosmic_data.get("mercury_alignment", {}).get("description", "Communication clarity")
                    },
                    {
                        "name": "Jupiter-Jupiter Sync",
                        "status": cosmic_data.get("jupiter_jupiter_sync", {}).get("status", "Mutual Growth"),
                        "description": cosmic_data.get("jupiter_jupiter_sync", {}).get("description", "Shared life values")
                    }
                ],
                "compatibility_quote": cosmic_data.get(
                    "compatibility_quote",
                    "Your cosmic energies align beautifully, creating potential for a meaningful connection."
                )
            }

        except json.JSONDecodeError as e:
            print(f"Error parsing cosmic breakdown response: {e}")
            print(f"Response text: {response_text}")
            # Return default data
            return self._get_default_cosmic_breakdown()

        except Exception as e:
            print(f"Error generating cosmic breakdown: {e}")
            # Return default data
            return self._get_default_cosmic_breakdown()

    async def generate_numerology_harmony(
        self,
        current_user: Dict[str, Any],
        matched_user: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Generate Numerology Harmony analysis using OpenAI GPT-4o-mini

        Args:
            current_user: Current user document
            matched_user: Matched user document

        Returns:
            Dictionary with numerology harmony data
        """
        try:
            # Prepare user data
            current_user_data = self._prepare_user_data(current_user)
            matched_user_data = self._prepare_user_data(matched_user)

            # Create prompt
            prompt = self._create_numerology_prompt(current_user_data, matched_user_data)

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
                temperature=0.7
            )

            # Extract response
            response_text = response.choices[0].message.content.strip()

            # Parse JSON response
            numerology_data = json.loads(response_text)

            # Format for response
            return {
                "current_user": {
                    "name": current_user.get("name", "You"),
                    "life_path": numerology_data.get("current_user", {}).get("life_path", 7),
                    "trait": numerology_data.get("current_user", {}).get("trait", "Seeker of truth")
                },
                "matched_user": {
                    "name": matched_user.get("name", "Match"),
                    "life_path": numerology_data.get("matched_user", {}).get("life_path", 3),
                    "trait": numerology_data.get("matched_user", {}).get("trait", "Creative communicator")
                }
            }

        except json.JSONDecodeError as e:
            print(f"Error parsing numerology response: {e}")
            print(f"Response text: {response_text}")
            # Return default data
            return self._get_default_numerology_harmony(current_user, matched_user)

        except Exception as e:
            print(f"Error generating numerology harmony: {e}")
            # Return default data
            return self._get_default_numerology_harmony(current_user, matched_user)

    def _get_default_cosmic_breakdown(self) -> Dict[str, Any]:
        """Return default cosmic breakdown data"""
        return {
            "aspects": [
                {
                    "name": "Sun-Moon Harmony",
                    "status": "Good Alignment",
                    "description": "Emotional understanding"
                },
                {
                    "name": "Venus-Mars Trine",
                    "status": "Magnetic Chemistry",
                    "description": "Physical attraction"
                },
                {
                    "name": "Mercury Alignment",
                    "status": "Good Alignment",
                    "description": "Communication clarity"
                },
                {
                    "name": "Jupiter-Jupiter Sync",
                    "status": "Mutual Growth",
                    "description": "Shared life values"
                }
            ],
            "compatibility_quote": "Your cosmic energies align beautifully, creating potential for a meaningful connection."
        }

    def _get_default_numerology_harmony(
        self,
        current_user: Dict[str, Any],
        matched_user: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Return default numerology harmony data"""
        return {
            "current_user": {
                "name": current_user.get("name", "You"),
                "life_path": 7,
                "trait": "Seeker of truth"
            },
            "matched_user": {
                "name": matched_user.get("name", "Match"),
                "life_path": 3,
                "trait": "Creative communicator"
            }
        }


