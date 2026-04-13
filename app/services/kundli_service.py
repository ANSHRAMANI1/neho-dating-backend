from typing import Optional, Dict, Any, List, Tuple
from datetime import datetime
from motor.motor_asyncio import AsyncIOMotorDatabase
from bson import ObjectId
import sys
import os

# Add the project root to the path so we can import kundli_matching
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

from kundli_matching import getting_kundli_based_on_user_birth_data, calculate_kundli_match
from app.services.general_compatibility_service import GeneralCompatibilityService


class KundliService:
    """Service for handling kundli generation and operations"""
    
    @staticmethod
    def parse_birth_time(birth_time_str: str) -> Dict[str, int]:
        """
        Parse birth time string to hour, minute, second
        
        Supports formats:
        - "HH:MM AM/PM" (e.g., "08:20 AM", "10:47 PM")
        - "HH:MM:SS AM/PM" (e.g., "08:20:12 AM")
        - "HH:MM" (24-hour format, e.g., "08:20", "22:47")
        - "HH:MM:SS" (24-hour format, e.g., "08:20:12")
        
        Args:
            birth_time_str: Birth time string
        
        Returns:
            Dict with hour, min, sec
        """
        try:
            birth_time_str = birth_time_str.strip()
            
            # Check if AM/PM format
            if "AM" in birth_time_str.upper() or "PM" in birth_time_str.upper():
                # Remove AM/PM and parse
                is_pm = "PM" in birth_time_str.upper()
                time_part = birth_time_str.upper().replace("AM", "").replace("PM", "").strip()
                
                parts = time_part.split(":")
                hour = int(parts[0])
                minute = int(parts[1]) if len(parts) > 1 else 0
                second = int(parts[2]) if len(parts) > 2 else 0
                
                # Convert to 24-hour format
                if is_pm and hour != 12:
                    hour += 12
                elif not is_pm and hour == 12:
                    hour = 0
                
                return {"hour": hour, "min": minute, "sec": second}
            else:
                # 24-hour format
                parts = birth_time_str.split(":")
                hour = int(parts[0])
                minute = int(parts[1]) if len(parts) > 1 else 0
                second = int(parts[2]) if len(parts) > 2 else 0
                
                return {"hour": hour, "min": minute, "sec": second}
        except Exception as e:
            print(f"Error parsing birth time '{birth_time_str}': {e}")
            # Default to noon if parsing fails
            return {"hour": 12, "min": 0, "sec": 0}
    
    @staticmethod
    def parse_dob(dob_str: str) -> Dict[str, int]:
        """
        Parse date of birth string to day, month, year
        
        Args:
            dob_str: Date of birth in YYYY-MM-DD format
        
        Returns:
            Dict with day, month, year
        """
        try:
            # Parse YYYY-MM-DD format
            date_obj = datetime.strptime(dob_str, "%Y-%m-%d")
            return {
                "day": date_obj.day,
                "month": date_obj.month,
                "year": date_obj.year
            }
        except Exception as e:
            print(f"Error parsing DOB '{dob_str}': {e}")
            # Return a default date if parsing fails
            return {"day": 1, "month": 1, "year": 2000}
    
    @staticmethod
    def get_timezone_offset(latitude: float, longitude: float) -> float:
        """
        Get timezone offset based on coordinates
        
        This is a simplified implementation. For production, consider using
        a proper timezone library like timezonefinder + pytz.
        
        Args:
            latitude: Latitude
            longitude: Longitude
        
        Returns:
            Timezone offset in hours (e.g., 5.5 for IST)
        """
        # Simplified: Assume India timezone for now (IST = UTC+5:30)
        # In production, use timezonefinder library to get accurate timezone
        # based on coordinates
        
        # For India (rough approximation)
        if 68.0 <= longitude <= 97.0 and 8.0 <= latitude <= 37.0:
            return 5.5  # IST
        
        # Default to UTC+5.5 (IST) for now
        # TODO: Implement proper timezone detection
        return 5.5
    
    @staticmethod
    def prepare_kundli_request_data(
        name: str,
        gender: str,
        dob: str,
        birth_time: Optional[str],
        place_of_birth: Optional[str],
        place_birth_latitude: Optional[float],
        place_birth_longitude: Optional[float]
    ) -> Optional[Dict[str, Any]]:
        """
        Prepare kundli request data from user profile data
        
        Args:
            name: User's full name
            gender: User's gender (Male/Female)
            dob: Date of birth in YYYY-MM-DD format
            birth_time: Birth time string (optional)
            place_of_birth: Birth place name (optional)
            place_birth_latitude: Birth place latitude (optional)
            place_birth_longitude: Birth place longitude (optional)
        
        Returns:
            Dict with kundli request data or None if required data is missing
        """
        # Check if we have minimum required data
        if not all([name, gender, dob]):
            print("Missing required data: name, gender, or dob")
            return None
        
        # Parse DOB
        dob_parts = KundliService.parse_dob(dob)
        
        # Parse birth time (default to noon if not provided)
        if birth_time:
            time_parts = KundliService.parse_birth_time(birth_time)
        else:
            time_parts = {"hour": 12, "min": 0, "sec": 0}
        
        # Get coordinates (default to a location if not provided)
        if place_birth_latitude and place_birth_longitude:
            lat = place_birth_latitude
            lon = place_birth_longitude
            tzone = KundliService.get_timezone_offset(lat, lon)
        else:
            # Default to a central location (e.g., Delhi, India)
            lat = 28.6139
            lon = 77.2090
            tzone = 5.5
        
        # Prepare place name
        place = place_of_birth if place_of_birth else "Unknown"
        
        # Prepare request data
        kundli_request = {
            "name": name,
            "gender": gender.capitalize(),  # Ensure proper capitalization
            "day": dob_parts["day"],
            "month": dob_parts["month"],
            "year": dob_parts["year"],
            "hour": time_parts["hour"],
            "min": time_parts["min"],
            "sec": time_parts["sec"],
            "lat": lat,
            "lon": lon,
            "tzone": tzone,
            "place": place
        }
        
        return kundli_request
    
    @staticmethod
    async def generate_kundli_for_user(user_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Generate kundli for a user based on their profile data
        
        Args:
            user_data: User profile data containing birth information
        
        Returns:
            Kundli data dict or None if generation fails
        """
        try:
            # Extract required fields
            name = user_data.get("name") or user_data.get("full_name")
            gender = user_data.get("gender")
            dob = user_data.get("dob")
            birth_time = user_data.get("birth_time")
            place_of_birth = user_data.get("place_of_birth")
            place_birth_latitude = user_data.get("place_birth_latitude")
            place_birth_longitude = user_data.get("place_birth_longitude")
            
            # Prepare kundli request data
            kundli_request = KundliService.prepare_kundli_request_data(
                name=name,
                gender=gender,
                dob=dob,
                birth_time=birth_time,
                place_of_birth=place_of_birth,
                place_birth_latitude=place_birth_latitude,
                place_birth_longitude=place_birth_longitude
            )
            
            if not kundli_request:
                print("Could not prepare kundli request data")
                return None
            
            # Generate kundli using the external API
            print(f"Generating kundli for {name}...")
            kundli_data = getting_kundli_based_on_user_birth_data(kundli_request)
            
            if kundli_data:
                print(f"Kundli generated successfully for {name}")
                return kundli_data
            else:
                print(f"Failed to generate kundli for {name}")
                return None
                
        except Exception as e:
            print(f"Error generating kundli: {e}")
            return None
    
    @staticmethod
    def should_generate_kundli(profile_data: Dict[str, Any]) -> bool:
        """
        Check if we have enough data to generate a kundli

        Args:
            profile_data: User profile data

        Returns:
            bool: True if we can generate kundli
        """
        name = profile_data.get("name") or profile_data.get("full_name")
        gender = profile_data.get("gender")
        dob = profile_data.get("dob")

        # Minimum required: name, gender, dob (must be non-empty strings)
        # Check that values exist and are not just empty strings
        return bool(name and str(name).strip() and
                    gender and str(gender).strip() and
                    dob and str(dob).strip())

    @staticmethod
    async def calculate_and_store_matches_with_all_users(
        db: AsyncIOMotorDatabase,
        user_id: str,
        user_kundli: Dict[str, Any],
        user_gender: str
    ) -> Tuple[int, int]:
        """
        Calculate kundli matching scores between a user and all other users with kundlis
        and store them in the kundli_matches collection

        Args:
            db: Database instance
            user_id: Current user's ID
            user_kundli: Current user's kundli data
            user_gender: Current user's gender

        Returns:
            Tuple of (successful_matches, total_documents_created)
        """
        try:
            users_collection = db.users
            kundli_matches_collection = db.kundli_matches

            # Find all users who have kundli data (excluding current user)
            users_with_kundli = await users_collection.find({
                "_id": {"$ne": ObjectId(user_id)},
                "kundli": {"$exists": True, "$ne": None},
                "is_active": True
            }).to_list(length=None)

            print(f"Found {len(users_with_kundli)} users with kundli data for matching")

            successful_matches = 0
            documents_to_insert = []

            for other_user in users_with_kundli:
                try:
                    other_user_id = str(other_user["_id"])
                    other_kundli = other_user.get("kundli")
                    other_gender = other_user.get("gender", "Unknown")

                    if not other_kundli:
                        continue

                    # Calculate cosmic score (kundli match: user -> other_user)
                    match_result = calculate_kundli_match(user_kundli, other_kundli)

                    if match_result and "total" in match_result:
                        raw_cosmic_score = match_result["total"]  # Score out of 36

                        # Convert to percentage (0-100)
                        cosmic_score_percentage = round((raw_cosmic_score / 36) * 100, 2)

                        # Calculate general compatibility score (user -> other_user)
                        # Fetch current user data
                        current_user = await users_collection.find_one({"_id": ObjectId(user_id)})

                        general_compatibility_result = GeneralCompatibilityService.calculate_general_compatibility(
                            current_user,
                            other_user
                        )
                        general_score = general_compatibility_result["total_score"]

                        # Create document for: user -> other_user
                        doc1 = {
                            "user_id": user_id,
                            "matched_user_id": other_user_id,
                            "cosmic_score": cosmic_score_percentage,  # Astrology score (0-100)
                            "general_score": general_score,  # General compatibility score (0-100)
                            "matched_user_gender": other_gender,
                            "created_at": datetime.utcnow(),
                            "updated_at": datetime.utcnow()
                        }
                        documents_to_insert.append(doc1)

                        # Calculate reverse cosmic score (other_user -> user)
                        reverse_match_result = calculate_kundli_match(other_kundli, user_kundli)

                        if reverse_match_result and "total" in reverse_match_result:
                            reverse_raw_cosmic_score = reverse_match_result["total"]  # Score out of 36

                            # Convert to percentage (0-100)
                            reverse_cosmic_score_percentage = round((reverse_raw_cosmic_score / 36) * 100, 2)

                            # Calculate reverse general compatibility score (other_user -> user)
                            reverse_general_compatibility_result = GeneralCompatibilityService.calculate_general_compatibility(
                                other_user,
                                current_user
                            )
                            reverse_general_score = reverse_general_compatibility_result["total_score"]

                            # Create document for: other_user -> user
                            doc2 = {
                                "user_id": other_user_id,
                                "matched_user_id": user_id,
                                "cosmic_score": reverse_cosmic_score_percentage,  # Astrology score (0-100)
                                "general_score": reverse_general_score,  # General compatibility score (0-100)
                                "matched_user_gender": user_gender,
                                "created_at": datetime.utcnow(),
                                "updated_at": datetime.utcnow()
                            }
                            documents_to_insert.append(doc2)

                        successful_matches += 1

                except Exception as e:
                    print(f"Error calculating match with user {other_user.get('_id')}: {e}")
                    continue

            # Insert all documents in batch
            if documents_to_insert:
                result = await kundli_matches_collection.insert_many(documents_to_insert)
                print(f"Successfully inserted {len(result.inserted_ids)} match documents")
                return successful_matches, len(result.inserted_ids)
            else:
                print("No matches to insert")
                return 0, 0

        except Exception as e:
            print(f"Error in calculate_and_store_matches_with_all_users: {e}")
            return 0, 0

    @staticmethod
    async def update_mutual_matches(
        db: AsyncIOMotorDatabase,
        user_id: str,
        user_kundli: Dict[str, Any],
        user_gender: str
    ) -> bool:
        """
        Calculate and store kundli matches in the kundli_matches collection

        This method:
        1. Deletes any existing matches for this user
        2. Calculates matches with all other users
        3. Stores TWO documents for each match (bidirectional)

        Args:
            db: Database instance
            user_id: Current user's ID
            user_kundli: Current user's kundli data
            user_gender: Current user's gender

        Returns:
            bool: True if successful
        """
        try:
            kundli_matches_collection = db.kundli_matches

            # 1. Delete existing matches for this user (both directions)
            print(f"Deleting existing matches for user {user_id}...")
            delete_result = await kundli_matches_collection.delete_many({
                "$or": [
                    {"user_id": user_id},
                    {"matched_user_id": user_id}
                ]
            })
            print(f"Deleted {delete_result.deleted_count} existing match documents")

            # 2. Calculate and store new matches
            print(f"Calculating and storing matches for user {user_id}...")
            successful_matches, total_docs = await KundliService.calculate_and_store_matches_with_all_users(
                db, user_id, user_kundli, user_gender
            )

            print(f"Successfully created {total_docs} match documents for {successful_matches} users")

            return True

        except Exception as e:
            print(f"Error in update_mutual_matches: {e}")
            return False

    @staticmethod
    async def get_user_matches(
        db: AsyncIOMotorDatabase,
        user_id: str,
        sort_order: str = "asc",
        min_score: Optional[float] = None,
        max_score: Optional[float] = None,
        gender_filter: Optional[List[str]] = None,
        limit: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """
        Get kundli matches for a user from the kundli_matches collection

        Args:
            db: Database instance
            user_id: User ID to get matches for
            sort_order: "asc" or "desc"
            min_score: Minimum score filter (0-100)
            max_score: Maximum score filter (0-100)
            gender_filter: Filter by genders (list)
            limit: Maximum number of results

        Returns:
            List of match documents
        """
        try:
            kundli_matches_collection = db.kundli_matches

            # Build query
            query = {"user_id": user_id}

            # Add filters
            if min_score is not None or max_score is not None:
                query["score"] = {}
                if min_score is not None:
                    query["score"]["$gte"] = min_score
                if max_score is not None:
                    query["score"]["$lte"] = max_score

            if gender_filter:
                # Normalize genders to lowercase
                normalized_genders = [g.lower() for g in gender_filter]
                query["matched_user_gender"] = {"$in": normalized_genders}

            # Sort direction
            sort_direction = 1 if sort_order == "asc" else -1

            # Execute query
            cursor = kundli_matches_collection.find(query).sort("score", sort_direction)

            if limit:
                cursor = cursor.limit(limit)

            matches = await cursor.to_list(length=None)

            return matches

        except Exception as e:
            print(f"Error in get_user_matches: {e}")
            return []

    @staticmethod
    async def get_match_between_users(
        db: AsyncIOMotorDatabase,
        user_id: str,
        matched_user_id: str
    ) -> Optional[Dict[str, Any]]:
        """
        Get kundli match between two specific users

        Args:
            db: Database instance
            user_id: First user ID
            matched_user_id: Second user ID

        Returns:
            Match document or None
        """
        try:
            kundli_matches_collection = db.kundli_matches

            match = await kundli_matches_collection.find_one({
                "user_id": user_id,
                "matched_user_id": matched_user_id
            })

            return match

        except Exception as e:
            print(f"Error in get_match_between_users: {e}")
            return None

