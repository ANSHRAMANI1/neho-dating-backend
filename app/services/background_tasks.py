"""
Background task service for handling long-running operations asynchronously
"""
from typing import Dict, Any, List, Tuple, Optional
from motor.motor_asyncio import AsyncIOMotorDatabase
from bson import ObjectId
from datetime import datetime
from app.services.kundli_service import KundliService
from app.services.general_compatibility_service import GeneralCompatibilityService
from app.services.ai_compatibility_service import AICompatibilityService
from kundli_matching import calculate_kundli_match
import asyncio


async def generate_kundli_matches_background(
    db: AsyncIOMotorDatabase,
    user_id: str,
    user_kundli: Dict[str, Any],
    user_gender: str
):
    """
    OPTIMIZED Background task to generate kundli matches with all users

    This task (OPTIMIZED VERSION):
    1. Calculates cosmic scores (kundli-based) with all other users IN PARALLEL
    2. Calculates general compatibility scores with all other users IN PARALLEL
    3. Uses batch database operations for faster writes
    4. Processes multiple users concurrently using asyncio.gather
    5. Does NOT generate AI compatibility (only cosmic + general scores)

    AI compatibility is generated on-demand in top-matches/swipe APIs.

    Args:
        db: Database instance
        user_id: Current user's ID
        user_kundli: Current user's kundli data
        user_gender: Current user's gender
    """
    try:
        print(f"[BACKGROUND TASK] Starting OPTIMIZED kundli match generation for user {user_id}")
        start_time = datetime.utcnow()

        # Use optimized parallel processing
        success, total_matches, total_docs = await calculate_matches_parallel(
            db,
            user_id,
            user_kundli,
            user_gender
        )

        if not success:
            print(f"[BACKGROUND TASK] Failed to generate kundli matches for user {user_id}")
            return

        end_time = datetime.utcnow()
        duration = (end_time - start_time).total_seconds()

        print(f"[BACKGROUND TASK] ✅ Successfully completed kundli match generation for user {user_id}")
        print(f"[BACKGROUND TASK] 📊 Stats: {total_matches} users matched, {total_docs} documents created in {duration:.2f}s")
        print(f"[BACKGROUND TASK] ⚡ Performance: {total_docs/duration:.1f} docs/sec")

        # After successful cosmic/general score generation, start AI compatibility generation
        print(f"[BACKGROUND TASK] 🤖 Starting AI compatibility generation for user {user_id}...")
        await generate_ai_compatibility_parallel(db, user_id)

    except Exception as e:
        print(f"[BACKGROUND TASK] ❌ Error generating kundli matches for user {user_id}: {str(e)}")


async def calculate_matches_parallel(
    db: AsyncIOMotorDatabase,
    user_id: str,
    user_kundli: Dict[str, Any],
    user_gender: str,
    batch_size: int = 50,
    max_concurrent: int = 5
) -> Tuple[bool, int, int]:
    """
    OPTIMIZED: Calculate kundli matches with all users using parallel processing

    Features:
    - Processes multiple users concurrently (max_concurrent at a time)
    - Uses upsert operations to preserve existing AI compatibility data
    - Only updates cosmic + general scores (preserves AI compatibility data)
    - Significantly faster than sequential processing

    Args:
        db: Database instance
        user_id: Current user's ID
        user_kundli: Current user's kundli data
        user_gender: Current user's gender
        batch_size: Number of documents to update in one batch (default: 50)
        max_concurrent: Maximum concurrent user processing tasks (default: 5)

    Returns:
        Tuple[bool, int, int]: (success, successful_matches, total_updates)
    """
    try:
        from pymongo import UpdateOne

        users_collection = db.users
        kundli_matches_collection = db.kundli_matches

        # 1. Fetch current user data
        print(f"[BACKGROUND TASK] 📥 Fetching user {user_id}...")
        current_user = await users_collection.find_one({"_id": ObjectId(user_id)})
        if not current_user:
            print(f"[BACKGROUND TASK] User {user_id} not found")
            return False, 0, 0

        # 2. Fetch all other users with kundli data
        print(f"[BACKGROUND TASK] 📥 Fetching users with kundli data...")
        other_users_cursor = users_collection.find({
            "_id": {"$ne": ObjectId(user_id)},
            "kundli": {"$exists": True, "$ne": None}
        })
        other_users = await other_users_cursor.to_list(length=None)

        total_users = len(other_users)
        print(f"[BACKGROUND TASK] Found {total_users} users to match with")

        if total_users == 0:
            return True, 0, 0

        # 3. Process users in parallel batches
        all_update_operations = []
        successful_matches = 0

        # Create semaphore to limit concurrent tasks
        semaphore = asyncio.Semaphore(max_concurrent)

        async def process_single_user(other_user: Dict[str, Any]) -> List[Dict[str, Any]]:
            """Process a single user match and return update operations"""
            async with semaphore:
                try:
                    other_user_id = str(other_user["_id"])
                    other_kundli = other_user.get("kundli")
                    other_gender = other_user.get("gender", "Unknown")

                    if not other_kundli:
                        return []

                    update_operations = []

                    # Calculate cosmic score: user -> other_user
                    match_result = calculate_kundli_match(user_kundli, other_kundli)
                    if not match_result or "total" not in match_result:
                        return []

                    raw_cosmic_score = match_result["total"]  # Score out of 36
                    cosmic_score_percentage = round((raw_cosmic_score / 36) * 100, 2)

                    # Calculate general compatibility: user -> other_user
                    general_result = GeneralCompatibilityService.calculate_general_compatibility(
                        current_user,
                        other_user
                    )
                    general_score = general_result["total_score"]

                    # Update operation 1: user -> other_user (upsert to preserve AI data)
                    update_op1 = UpdateOne(
                        filter={
                            "user_id": user_id,
                            "matched_user_id": other_user_id
                        },
                        update={
                            "$set": {
                                "cosmic_score": cosmic_score_percentage,
                                "general_score": general_score,
                                "matched_user_gender": other_gender,
                                "updated_at": datetime.utcnow()
                            },
                            "$setOnInsert": {
                                "user_id": user_id,
                                "matched_user_id": other_user_id,
                                "created_at": datetime.utcnow()
                            }
                        },
                        upsert=True
                    )
                    update_operations.append(update_op1)

                    # Calculate reverse scores: other_user -> user
                    reverse_match_result = calculate_kundli_match(other_kundli, user_kundli)
                    if reverse_match_result and "total" in reverse_match_result:
                        reverse_raw_score = reverse_match_result["total"]
                        reverse_cosmic_score = round((reverse_raw_score / 36) * 100, 2)

                        # Calculate reverse general compatibility
                        reverse_general_result = GeneralCompatibilityService.calculate_general_compatibility(
                            other_user,
                            current_user
                        )
                        reverse_general_score = reverse_general_result["total_score"]

                        # Update operation 2: other_user -> user (upsert to preserve AI data)
                        update_op2 = UpdateOne(
                            filter={
                                "user_id": other_user_id,
                                "matched_user_id": user_id
                            },
                            update={
                                "$set": {
                                    "cosmic_score": reverse_cosmic_score,
                                    "general_score": reverse_general_score,
                                    "matched_user_gender": user_gender,
                                    "updated_at": datetime.utcnow()
                                },
                                "$setOnInsert": {
                                    "user_id": other_user_id,
                                    "matched_user_id": user_id,
                                    "created_at": datetime.utcnow()
                                }
                            },
                            upsert=True
                        )
                        update_operations.append(update_op2)

                    return update_operations

                except Exception as e:
                    print(f"[BACKGROUND TASK] Error processing user {other_user.get('_id')}: {str(e)}")
                    return []

        # 4. Process all users in parallel with progress tracking
        print(f"[BACKGROUND TASK] ⚡ Processing {total_users} users with {max_concurrent} concurrent tasks...")

        tasks = [process_single_user(user) for user in other_users]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # 5. Collect all update operations and count successes
        for result in results:
            if isinstance(result, list) and len(result) > 0:
                all_update_operations.extend(result)
                successful_matches += 1

        # 6. Execute batch updates (upsert operations preserve AI data)
        total_ops = len(all_update_operations)
        total_updated = 0
        total_inserted = 0

        if total_ops > 0:
            print(f"[BACKGROUND TASK] 💾 Updating {total_ops} documents in batches of {batch_size}...")

            # Update in batches for better performance
            for i in range(0, total_ops, batch_size):
                batch = all_update_operations[i:i + batch_size]

                result = await kundli_matches_collection.bulk_write(batch, ordered=False)
                total_updated += result.modified_count
                total_inserted += result.upserted_count

                print(f"[BACKGROUND TASK] Processed batch {i//batch_size + 1}/{(total_ops + batch_size - 1)//batch_size}")

            print(f"[BACKGROUND TASK] ✅ Successfully updated {total_updated} documents, inserted {total_inserted} new documents")
            print(f"[BACKGROUND TASK] 🔒 AI compatibility data preserved for existing matches")

        return True, successful_matches, total_ops

    except Exception as e:
        print(f"[BACKGROUND TASK] ❌ Error in calculate_matches_parallel: {str(e)}")
        import traceback
        traceback.print_exc()
        return False, 0, 0


async def generate_ai_compatibility_parallel(
    db: AsyncIOMotorDatabase,
    user_id: str,
    batch_size: int = 20,
    max_concurrent: int = 3
) -> Tuple[bool, int]:
    """
    OPTIMIZED: Generate AI compatibility data for all matches using parallel processing

    This function runs AFTER cosmic/general scores are successfully generated.
    It updates existing kundli_matches documents with AI compatibility data.

    Features:
    - Skips matches that already have AI compatibility data
    - Processes multiple matches concurrently (max_concurrent at a time)
    - Stores data immediately after generation (no batch waiting)
    - Generates AI dimensions, cosmic breakdown, and numerology harmony
    - Updates existing documents in kundli_matches collection
    - Significantly faster than sequential processing

    Args:
        db: Database instance
        user_id: Current user's ID
        batch_size: Number of documents to update in one batch (default: 20) - DEPRECATED
        max_concurrent: Maximum concurrent AI generation tasks (default: 3)

    Returns:
        Tuple[bool, int]: (success, total_updates)
    """
    try:
        from bson import ObjectId

        users_collection = db.users
        kundli_matches_collection = db.kundli_matches

        # 1. Fetch current user
        print(f"[AI BACKGROUND] 📥 Fetching user {user_id}...")
        current_user = await users_collection.find_one({"_id": ObjectId(user_id)})

        if not current_user:
            print(f"[AI BACKGROUND] ❌ User {user_id} not found")
            return False, 0

        # 2. Fetch all matches for this user (BIDIRECTIONAL) that DON'T have AI data yet
        # - Matches where user_id = current user (user's perspective)
        # - Matches where matched_user_id = current user (others' perspective of user)
        # - Filter out matches that already have AI compatibility data
        print(f"[AI BACKGROUND] 📥 Fetching bidirectional matches without AI data for user {user_id}...")
        matches_cursor = kundli_matches_collection.find({
            "$and": [
                {
                    "$or": [
                        {"user_id": user_id},
                        {"matched_user_id": user_id}
                    ]
                },
                {
                    "$or": [
                        {"ai_dimensions": {"$exists": False}},
                        {"ai_dimensions": None},
                        {"cosmic_breakdown": {"$exists": False}},
                        {"cosmic_breakdown": None},
                        {"numerology_harmony": {"$exists": False}},
                        {"numerology_harmony": None}
                    ]
                }
            ]
        })
        matches = await matches_cursor.to_list(length=None)

        total_matches = len(matches)
        print(f"[AI BACKGROUND] Found {total_matches} bidirectional matches without AI data to process")

        if total_matches == 0:
            print(f"[AI BACKGROUND] ✅ No matches to process (all already have AI data)")
            return True, 0

        # 3. Initialize AI service
        ai_service = AICompatibilityService()

        # 4. Process matches in parallel and store immediately
        successful_updates = 0
        skipped_count = 0

        # Create semaphore to limit concurrent AI API calls
        semaphore = asyncio.Semaphore(max_concurrent)

        async def process_single_match(match: Dict[str, Any]) -> bool:
            """Process a single match, generate AI data, and store immediately"""
            async with semaphore:
                try:
                    match_user_id = match["user_id"]
                    matched_user_id = match["matched_user_id"]

                    # Double-check if AI data already exists (race condition protection)
                    if (match.get("ai_dimensions") and
                        match.get("cosmic_breakdown") and
                        match.get("numerology_harmony")):
                        print(f"[AI BACKGROUND] ⏭️  Skipping {match_user_id} -> {matched_user_id} (AI data already exists)")
                        return False

                    # Determine the direction of this match
                    if match_user_id == user_id:
                        # Direction: current_user -> matched_user
                        from_user = current_user
                        from_user_id = user_id
                        to_user_id = matched_user_id

                        # Fetch the "to" user
                        to_user = await users_collection.find_one({"_id": ObjectId(to_user_id)})

                        if not to_user or not to_user.get("is_active"):
                            print(f"[AI BACKGROUND] ⚠️  Skipping inactive user {to_user_id}")
                            return False

                        print(f"[AI BACKGROUND] 🤖 Generating AI data: {from_user_id} -> {to_user_id}")

                        # Generate AI compatibility dimensions
                        ai_dimensions = await ai_service.generate_compatibility_dimensions(
                            from_user,
                            to_user
                        )

                        # Generate cosmic breakdown
                        cosmic_breakdown = await ai_service.generate_cosmic_breakdown(
                            from_user,
                            to_user
                        )

                        # Generate numerology harmony
                        numerology_harmony = await ai_service.generate_numerology_harmony(
                            from_user,
                            to_user
                        )

                    else:
                        # Direction: matched_user -> current_user
                        # The match document is from another user's perspective
                        from_user_id = match_user_id
                        to_user = current_user
                        to_user_id = user_id

                        # Fetch the "from" user
                        from_user = await users_collection.find_one({"_id": ObjectId(from_user_id)})

                        if not from_user or not from_user.get("is_active"):
                            print(f"[AI BACKGROUND] ⚠️  Skipping inactive user {from_user_id}")
                            return False

                        print(f"[AI BACKGROUND] 🤖 Generating AI data: {from_user_id} -> {to_user_id}")

                        # Generate AI compatibility dimensions
                        ai_dimensions = await ai_service.generate_compatibility_dimensions(
                            from_user,
                            to_user
                        )

                        # Generate cosmic breakdown
                        cosmic_breakdown = await ai_service.generate_cosmic_breakdown(
                            from_user,
                            to_user
                        )

                        # Generate numerology harmony
                        numerology_harmony = await ai_service.generate_numerology_harmony(
                            from_user,
                            to_user
                        )

                    # Store immediately in database (no waiting for batch)
                    print(f"[AI BACKGROUND] 💾 Storing AI data immediately: {from_user_id} -> {to_user_id}")
                    result = await kundli_matches_collection.update_one(
                        {"_id": match["_id"]},
                        {
                            "$set": {
                                "ai_dimensions": ai_dimensions,
                                "cosmic_breakdown": cosmic_breakdown,
                                "numerology_harmony": numerology_harmony,
                                "ai_generated_at": datetime.utcnow(),
                                "updated_at": datetime.utcnow()
                            }
                        }
                    )

                    if result.modified_count > 0:
                        print(f"[AI BACKGROUND] ✅ Successfully stored AI data: {from_user_id} -> {to_user_id}")
                        return True
                    else:
                        print(f"[AI BACKGROUND] ⚠️  No document updated for: {from_user_id} -> {to_user_id}")
                        return False

                except Exception as e:
                    print(f"[AI BACKGROUND] ❌ Error processing match {match.get('_id')}: {str(e)}")
                    return False

        # 5. Process all matches in parallel with progress tracking
        print(f"[AI BACKGROUND] ⚡ Processing {total_matches} matches with {max_concurrent} concurrent tasks...")
        start_time = datetime.utcnow()

        tasks = [process_single_match(match) for match in matches]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # 6. Count successful updates
        for result in results:
            if result is True:
                successful_updates += 1
            elif result is False:
                skipped_count += 1

        end_time = datetime.utcnow()
        duration = (end_time - start_time).total_seconds()

        print(f"[AI BACKGROUND] ✅ Successfully updated {successful_updates} match documents")
        print(f"[AI BACKGROUND] ⏭️  Skipped {skipped_count} match documents")
        print(f"[AI BACKGROUND] 📊 Stats: {successful_updates} documents updated in {duration:.2f}s")
        if duration > 0:
            print(f"[AI BACKGROUND] ⚡ Performance: {successful_updates/duration:.1f} updates/sec")

        return True, successful_updates

    except Exception as e:
        print(f"[AI BACKGROUND] ❌ Error in generate_ai_compatibility_parallel: {str(e)}")
        import traceback
        traceback.print_exc()
        return False, 0


async def generate_ai_compatibility_for_all_matches(
    db: AsyncIOMotorDatabase,
    user_id: str
):
    """
    Generate AI compatibility data for all matches of a user (BIDIRECTIONAL)

    This function:
    1. Fetches all matches for the user from kundli_matches collection
    2. For each match, generates AI compatibility in BOTH directions:
       - Current user -> Matched user (user's perspective)
       - Matched user -> Current user (matched user's perspective)
    3. Generates for each direction:
       - 8 dimensions of compatibility
       - Cosmic breakdown
       - Numerology harmony
    4. Updates the kundli_matches collection with AI data for both directions

    Args:
        db: Database instance
        user_id: Current user's ID
    """
    try:
        from bson import ObjectId

        # Fetch current user
        users_collection = db.users
        current_user = await users_collection.find_one({"_id": ObjectId(user_id)})

        if not current_user:
            print(f"[BACKGROUND TASK] User not found: {user_id}")
            return

        # Get all matches for this user
        kundli_matches_collection = db.kundli_matches
        matches = await kundli_matches_collection.find({"user_id": user_id}).to_list(length=None)

        print(f"[BACKGROUND TASK] Found {len(matches)} matches for user {user_id}. Generating bidirectional AI compatibility data...")

        # Initialize AI service
        ai_service = AICompatibilityService()

        # Process each match
        success_count = 0
        for match in matches:
            try:
                matched_user_id = match["matched_user_id"]

                # Fetch matched user
                matched_user = await users_collection.find_one({"_id": ObjectId(matched_user_id)})

                if not matched_user or not matched_user.get("is_active"):
                    continue

                # ============================================================
                # DIRECTION 1: Current User -> Matched User
                # ============================================================
                print(f"[BACKGROUND TASK] Generating AI compatibility: {user_id} -> {matched_user_id}")

                # Generate AI compatibility dimensions (current user's perspective)
                ai_dimensions_forward = await ai_service.generate_compatibility_dimensions(
                    current_user,
                    matched_user
                )

                # Generate cosmic breakdown (current user's perspective)
                cosmic_breakdown_forward = await ai_service.generate_cosmic_breakdown(
                    current_user,
                    matched_user
                )

                # Generate numerology harmony (current user's perspective)
                numerology_harmony_forward = await ai_service.generate_numerology_harmony(
                    current_user,
                    matched_user
                )

                # Update the match document: user_id -> matched_user_id
                await kundli_matches_collection.update_one(
                    {
                        "user_id": user_id,
                        "matched_user_id": matched_user_id
                    },
                    {
                        "$set": {
                            "ai_dimensions": ai_dimensions_forward,
                            "cosmic_breakdown": cosmic_breakdown_forward,
                            "numerology_harmony": numerology_harmony_forward
                        }
                    }
                )

                # ============================================================
                # DIRECTION 2: Matched User -> Current User
                # ============================================================
                print(f"[BACKGROUND TASK] Generating AI compatibility: {matched_user_id} -> {user_id}")

                # Generate AI compatibility dimensions (matched user's perspective)
                ai_dimensions_reverse = await ai_service.generate_compatibility_dimensions(
                    matched_user,
                    current_user
                )

                # Generate cosmic breakdown (matched user's perspective)
                cosmic_breakdown_reverse = await ai_service.generate_cosmic_breakdown(
                    matched_user,
                    current_user
                )

                # Generate numerology harmony (matched user's perspective)
                numerology_harmony_reverse = await ai_service.generate_numerology_harmony(
                    matched_user,
                    current_user
                )

                # Update the match document: matched_user_id -> user_id
                await kundli_matches_collection.update_one(
                    {
                        "user_id": matched_user_id,
                        "matched_user_id": user_id
                    },
                    {
                        "$set": {
                            "ai_dimensions": ai_dimensions_reverse,
                            "cosmic_breakdown": cosmic_breakdown_reverse,
                            "numerology_harmony": numerology_harmony_reverse
                        }
                    }
                )

                success_count += 1
                print(f"[BACKGROUND TASK] Generated bidirectional AI compatibility for {user_id} <-> {matched_user_id} ({success_count}/{len(matches)})")

            except Exception as e:
                print(f"[BACKGROUND TASK] Error generating AI compatibility for match {matched_user_id}: {str(e)}")
                continue

        print(f"[BACKGROUND TASK] Successfully generated bidirectional AI compatibility for {success_count}/{len(matches)} matches for user {user_id}")

    except Exception as e:
        print(f"[BACKGROUND TASK] Error in generate_ai_compatibility_for_all_matches: {str(e)}")


async def generate_ai_compatibility_background(
    db: AsyncIOMotorDatabase,
    user_id: str,
    matched_user_id: str
):
    """
    Background task to generate AI compatibility data for a single user pair (BIDIRECTIONAL)

    This task generates AI compatibility in BOTH directions:
    1. Current user -> Matched user (user's perspective)
    2. Matched user -> Current user (matched user's perspective)

    For each direction, generates:
    - 8 dimensions of compatibility
    - Cosmic breakdown
    - Numerology harmony

    Args:
        db: Database instance
        user_id: Current user's ID
        matched_user_id: Matched user's ID
    """
    try:
        print(f"[BACKGROUND TASK] Starting bidirectional AI compatibility generation for users {user_id} <-> {matched_user_id}")

        from bson import ObjectId

        # Fetch both users
        users_collection = db.users
        current_user = await users_collection.find_one({"_id": ObjectId(user_id)})
        matched_user = await users_collection.find_one({"_id": ObjectId(matched_user_id)})

        if not current_user or not matched_user:
            print(f"[BACKGROUND TASK] User not found: {user_id} or {matched_user_id}")
            return

        # Initialize AI service
        ai_service = AICompatibilityService()

        # ============================================================
        # DIRECTION 1: Current User -> Matched User
        # ============================================================
        print(f"[BACKGROUND TASK] Generating AI compatibility: {user_id} -> {matched_user_id}")

        # Generate AI compatibility dimensions (current user's perspective)
        ai_dimensions_forward = await ai_service.generate_compatibility_dimensions(
            current_user,
            matched_user
        )

        # Generate cosmic breakdown (current user's perspective)
        cosmic_breakdown_forward = await ai_service.generate_cosmic_breakdown(
            current_user,
            matched_user
        )

        # Generate numerology harmony (current user's perspective)
        numerology_harmony_forward = await ai_service.generate_numerology_harmony(
            current_user,
            matched_user
        )

        # Store in kundli_matches collection: user_id -> matched_user_id
        kundli_matches_collection = db.kundli_matches
        await kundli_matches_collection.update_one(
            {
                "user_id": user_id,
                "matched_user_id": matched_user_id
            },
            {
                "$set": {
                    "ai_dimensions": ai_dimensions_forward,
                    "cosmic_breakdown": cosmic_breakdown_forward,
                    "numerology_harmony": numerology_harmony_forward
                }
            }
        )

        # ============================================================
        # DIRECTION 2: Matched User -> Current User
        # ============================================================
        print(f"[BACKGROUND TASK] Generating AI compatibility: {matched_user_id} -> {user_id}")

        # Generate AI compatibility dimensions (matched user's perspective)
        ai_dimensions_reverse = await ai_service.generate_compatibility_dimensions(
            matched_user,
            current_user
        )

        # Generate cosmic breakdown (matched user's perspective)
        cosmic_breakdown_reverse = await ai_service.generate_cosmic_breakdown(
            matched_user,
            current_user
        )

        # Generate numerology harmony (matched user's perspective)
        numerology_harmony_reverse = await ai_service.generate_numerology_harmony(
            matched_user,
            current_user
        )

        # Store in kundli_matches collection: matched_user_id -> user_id
        await kundli_matches_collection.update_one(
            {
                "user_id": matched_user_id,
                "matched_user_id": user_id
            },
            {
                "$set": {
                    "ai_dimensions": ai_dimensions_reverse,
                    "cosmic_breakdown": cosmic_breakdown_reverse,
                    "numerology_harmony": numerology_harmony_reverse
                }
            }
        )

        print(f"[BACKGROUND TASK] Successfully generated bidirectional AI compatibility for users {user_id} <-> {matched_user_id}")

    except Exception as e:
        print(f"[BACKGROUND TASK] Error generating AI compatibility for users {user_id} <-> {matched_user_id}: {str(e)}")




