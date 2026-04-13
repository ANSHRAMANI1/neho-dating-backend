"""
Rewards Points API Endpoints
"""

from fastapi import APIRouter, HTTPException, status, Depends, Query
from typing import Dict, Any, Optional
from app.core.database import get_database
from app.api.dependencies import get_current_active_user
from app.services.rewards_service import RewardsService
from app.services.compliment_service import ComplimentService
from app.services.boost_service import BoostService
from app.core.redis_client import redis_client
from app.schemas.rewards import (
    RewardsHistoryResponse,
    CurrentUserRewardsResponse,
    AddUserRewardsRequest,
    DeductUserRewardsRequest,
    UserRewardsTransactionResponse,
    CurrentUserComplimentResponse,
    AddUserComplimentRequest,
    DeductUserComplimentRequest,
    UserComplimentTransactionResponse,
    CurrentUserBoostResponse,
    AddUserBoostRequest,
    DeductUserBoostRequest,
    UserBoostTransactionResponse,
    CurrentUserAdminRewardsResponse,
    AdminRewardWithDeductionStatus,
    BoostHistoryResponse,
    ComplimentHistoryResponse,
    CollectRewardRequest,
    CollectRewardResponse
)


router = APIRouter()


@router.get("/rewards-history", response_model=RewardsHistoryResponse, status_code=status.HTTP_200_OK, include_in_schema=False)
async def get_rewards_history(
    cursor: Optional[str] = Query(None, description="Cursor for pagination (pass 'next' from previous response, or omit to start fresh)"),
    limit: int = Query(50, ge=1, le=100, description="Number of records to return (default: 50, max: 100)"),
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Get user's rewards transaction history with cache-based pagination

    **Pagination Behavior:**
    - First request (no cursor): Returns fresh results and clears any previous pagination cache
    - Subsequent requests (with cursor='next'): Returns next page excluding already shown records
    - Cache expires after 24 hours automatically

    **Query Parameters:**
    - **cursor**: Pagination cursor (pass 'next' from previous response, or omit to start fresh)
    - **limit**: Number of records to return (default: 50, max: 100)

    **Returns:**
    - **total_records**: Number of records in current response
    - **has_more**: Whether there are more results available
    - **next_cursor**: Cursor for next page
    - **history**: List of reward transactions (sorted by date, newest first)

    Requires authentication.
    """
    db = get_database()
    rewards_service = RewardsService(db)

    user_id = str(current_user["_id"])

    # Cache-based pagination
    cache_key = f"rewards_history_shown:{user_id}"
    shown_transaction_ids = []

    if cursor:
        # Cursor exists - fetch shown IDs from cache
        cached_ids = await redis_client.get(cache_key)
        if cached_ids and isinstance(cached_ids, list):
            shown_transaction_ids = cached_ids
            print(f"📋 Loaded {len(shown_transaction_ids)} shown transaction IDs from cache")
    else:
        # No cursor (first request) - clear cache and start fresh
        await redis_client.delete(cache_key)
        print(f"🗑️ Cleared rewards history pagination cache for user {user_id}")

    history = await rewards_service.get_rewards_history(
        user_id=user_id,
        limit=limit,
        exclude_transaction_ids=shown_transaction_ids
    )

    # Update cache with shown transaction IDs
    next_cursor = None
    if history:
        # Collect transaction_ids from current page
        current_page_transaction_ids = [str(txn["_id"]) for txn in history]

        # Add to shown_transaction_ids list
        all_shown_transaction_ids = shown_transaction_ids + current_page_transaction_ids

        # Store updated list in cache (24 hour expiry)
        await redis_client.set(cache_key, all_shown_transaction_ids, expire=86400)
        print(f"💾 Stored {len(all_shown_transaction_ids)} shown transaction IDs in cache")

        # Generate cursor if we got full limit (might be more)
        if len(history) >= limit:
            next_cursor = "next"

    return RewardsHistoryResponse(
        total_records=len(history),
        has_more=next_cursor is not None,
        next_cursor=next_cursor,
        history=history
    )


# ==================== Simplified User Rewards Endpoints ====================

@router.get("/current-user/points", response_model=CurrentUserRewardsResponse, status_code=status.HTTP_200_OK, include_in_schema=False)
async def get_current_user_rewards_points(
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Get current user's rewards points and daily streak count

    Returns the current authenticated user's rewards points balance and daily streak count.

    **Returns:**
    - **status_code**: HTTP status code (200)
    - **message**: Success message
    - **rewards_points**: Current rewards points balance
    - **daily_streak_count**: Current daily streak count

    **Example Response:**
    ```json
    {
      "status_code": 200,
      "message": "Rewards points retrieved successfully",
      "rewards_points": 150,
      "daily_streak_count": 7
    }
    ```

    Requires authentication.
    """
    # Get rewards points and daily streak count from current user object
    rewards_points = current_user.get("rewards_points", 0)
    daily_streak_count = current_user.get("daily_streak_count", 0)

    return CurrentUserRewardsResponse(
        status_code=200,
        message="Rewards points retrieved successfully",
        rewards_points=rewards_points,
        daily_streak_count=daily_streak_count
    )


@router.post("/current-user/add-points", response_model=UserRewardsTransactionResponse, status_code=status.HTTP_200_OK, include_in_schema=False)
async def add_current_user_rewards_points(
    request: AddUserRewardsRequest,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Add rewards points to current user's account

    Adds the specified number of points to the authenticated user's rewards balance.

    **Request Body:**
    - **points**: Number of points to add (must be positive)
    - **reason**: Reason for adding points (required)

    **Example Request:**
    ```json
    {
      "points": 50,
      "reason": "Completed profile setup"
    }
    ```

    **Example Response:**
    ```json
    {
      "status_code": 200,
      "message": "Rewards points added successfully",
      "rewards_points": 200,
      "points_changed": 50,
      "reason": "Completed profile setup"
    }
    ```

    Requires authentication.
    """
    db = get_database()
    rewards_service = RewardsService(db)

    user_id = str(current_user["_id"])

    # Add rewards points
    result = await rewards_service.add_rewards_points(
        user_id=user_id,
        points=request.points,
        reason=request.reason,
        source="user_action"
    )

    if not result.get("success"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result.get("error", "Failed to add rewards points")
        )

    return UserRewardsTransactionResponse(
        status_code=200,
        message="Rewards points added successfully",
        rewards_points=result["rewards_points"],
        points_changed=request.points,
        reason=request.reason
    )


@router.post("/current-user/deduct-points", response_model=UserRewardsTransactionResponse, status_code=status.HTTP_200_OK, include_in_schema=False)
async def deduct_current_user_rewards_points(
    request: DeductUserRewardsRequest,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Deduct rewards points from current user's account

    Deducts the specified number of points from the authenticated user's rewards balance.

    **Request Body:**
    - **points**: Number of points to deduct (must be positive)
    - **reason**: Reason for deducting points (required)
    - **admin_rewards_id**: Optional admin reward ID to associate with this deduction

    **Example Request:**
    ```json
    {
      "points": 20,
      "reason": "Purchased profile boost",
      "admin_rewards_id": "507f1f77bcf86cd799439011"
    }
    ```

    **Example Response:**
    ```json
    {
      "status_code": 200,
      "message": "Rewards points deducted successfully",
      "rewards_points": 130,
      "points_changed": 20,
      "reason": "Purchased profile boost"
    }
    ```

    **Note:** This will fail if user doesn't have enough points.

    Requires authentication.
    """
    db = get_database()
    rewards_service = RewardsService(db)

    user_id = str(current_user["_id"])

    # Deduct rewards points
    result = await rewards_service.use_rewards_points(
        user_id=user_id,
        points=request.points,
        reason=request.reason,
        source="user_action",
        admin_rewards_id=request.admin_rewards_id
    )

    if not result.get("success"):
        error_detail = result.get("error", "Failed to deduct rewards points")

        # Return appropriate error
        if "Insufficient points" in error_detail:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=error_detail
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=error_detail
            )

    return UserRewardsTransactionResponse(
        status_code=200,
        message="Rewards points deducted successfully",
        rewards_points=result["rewards_points"],
        points_changed=request.points,
        reason=request.reason
    )


# ==================== Boost History Endpoint ====================

@router.get("/boost-history", response_model=BoostHistoryResponse, status_code=status.HTTP_200_OK, include_in_schema=False)
async def get_boost_history(
    cursor: Optional[str] = Query(None, description="Cursor for pagination (pass 'next' from previous response, or omit to start fresh)"),
    limit: int = Query(50, ge=1, le=100, description="Number of records to return (default: 50, max: 100)"),
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Get user's boost transaction history with cache-based pagination

    **Pagination Behavior:**
    - First request (no cursor): Returns fresh results and clears any previous pagination cache
    - Subsequent requests (with cursor='next'): Returns next page excluding already shown records
    - Cache expires after 24 hours automatically

    **Query Parameters:**
    - **cursor**: Pagination cursor (pass 'next' from previous response, or omit to start fresh)
    - **limit**: Number of records to return (default: 50, max: 100)

    **Returns:**
    - **total_records**: Number of records in current response
    - **has_more**: Whether there are more results available
    - **next_cursor**: Cursor for next page
    - **history**: List of boost transactions (sorted by date, newest first)

    **Transaction Fields:**
    - **_id**: Transaction ID
    - **user_id**: User ID
    - **transaction_type**: "add" or "deduct"
    - **counts**: Boosts added (positive) or deducted (negative)
    - **reason**: Reason for transaction
    - **source**: Source of transaction (manual, subscription, user_action, etc.)
    - **balance_after**: Boost count balance after this transaction
    - **created_at**: Transaction timestamp

    Requires authentication.
    """
    db = get_database()
    boost_service = BoostService(db)

    user_id = str(current_user["_id"])

    # Cache-based pagination
    cache_key = f"boost_history_shown:{user_id}"
    shown_transaction_ids = []

    if cursor:
        # Cursor exists - fetch shown IDs from cache
        cached_ids = await redis_client.get(cache_key)
        if cached_ids and isinstance(cached_ids, list):
            shown_transaction_ids = cached_ids
            print(f"📋 Loaded {len(shown_transaction_ids)} shown boost transaction IDs from cache")
    else:
        # No cursor (first request) - clear cache and start fresh
        await redis_client.delete(cache_key)
        print(f"🗑️ Cleared boost history pagination cache for user {user_id}")

    history = await boost_service.get_boost_history(
        user_id=user_id,
        limit=limit,
        exclude_transaction_ids=shown_transaction_ids
    )

    # Update cache with shown transaction IDs
    next_cursor = None
    if history:
        # Collect transaction_ids from current page
        current_page_transaction_ids = [str(txn["_id"]) for txn in history]

        # Add to shown_transaction_ids list
        all_shown_transaction_ids = shown_transaction_ids + current_page_transaction_ids

        # Store updated list in cache (24 hour expiry)
        await redis_client.set(cache_key, all_shown_transaction_ids, expire=86400)
        print(f"💾 Stored {len(all_shown_transaction_ids)} shown boost transaction IDs in cache")

        # Generate cursor if we got full limit (might be more)
        if len(history) >= limit:
            next_cursor = "next"

    return BoostHistoryResponse(
        total_records=len(history),
        has_more=next_cursor is not None,
        next_cursor=next_cursor,
        history=history
    )


# ==================== User Compliment Count Endpoints ====================

@router.get("/current-user/compliments", response_model=CurrentUserComplimentResponse, status_code=status.HTTP_200_OK, include_in_schema=False)
async def get_current_user_compliment_count(
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Get current user's compliment count

    Returns the current authenticated user's compliment count balance.

    **Returns:**
    - **status_code**: HTTP status code (200)
    - **message**: Success message
    - **compliment_count**: Current compliment count balance

    **Example Response:**
    ```json
    {
      "status_code": 200,
      "message": "Compliment count retrieved successfully",
      "compliment_count": 5
    }
    ```

    Requires authentication.
    """
    # Get compliment count from current user object
    compliment_count = current_user.get("compliment_count", 0)

    return CurrentUserComplimentResponse(
        status_code=200,
        message="Compliment count retrieved successfully",
        compliment_count=compliment_count
    )


@router.post("/current-user/add-compliments", response_model=UserComplimentTransactionResponse, status_code=status.HTTP_200_OK, include_in_schema=False)
async def add_current_user_compliment_count(
    request: AddUserComplimentRequest,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Add compliment count to current user's account

    Adds the specified number of compliments to the authenticated user's compliment balance.

    **Request Body:**
    - **counts**: Number of compliments to add (must be positive)
    - **reason**: Reason for adding compliments (required)

    **Example Request:**
    ```json
    {
      "counts": 3,
      "reason": "Premium subscription bonus"
    }
    ```

    **Example Response:**
    ```json
    {
      "status_code": 200,
      "message": "Compliment count added successfully",
      "compliment_count": 8,
      "counts_changed": 3,
      "reason": "Premium subscription bonus"
    }
    ```

    Requires authentication.
    """
    db = get_database()
    compliment_service = ComplimentService(db)

    user_id = str(current_user["_id"])

    # Add compliment count
    result = await compliment_service.add_compliment_count(
        user_id=user_id,
        counts=request.counts,
        reason=request.reason,
        source="user_action"
    )

    if not result.get("success"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result.get("error", "Failed to add compliment count")
        )

    return UserComplimentTransactionResponse(
        status_code=200,
        message="Compliment count added successfully",
        compliment_count=result["compliment_count"],
        counts_changed=request.counts,
        reason=request.reason
    )


@router.post("/current-user/deduct-compliments", response_model=UserComplimentTransactionResponse, status_code=status.HTTP_200_OK, include_in_schema=False)
async def deduct_current_user_compliment_count(
    request: DeductUserComplimentRequest,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Deduct compliment count from current user's account

    Deducts the specified number of compliments from the authenticated user's compliment balance.

    **Request Body:**
    - **counts**: Number of compliments to deduct (must be positive)
    - **reason**: Reason for deducting compliments (required)

    **Example Request:**
    ```json
    {
      "counts": 1,
      "reason": "Used compliment on profile"
    }
    ```

    **Example Response:**
    ```json
    {
      "status_code": 200,
      "message": "Compliment count deducted successfully",
      "compliment_count": 4,
      "counts_changed": 1,
      "reason": "Used compliment on profile"
    }
    ```

    **Note:** This will fail if user doesn't have enough compliments.

    Requires authentication.
    """
    db = get_database()
    compliment_service = ComplimentService(db)

    user_id = str(current_user["_id"])

    # Deduct compliment count
    result = await compliment_service.deduct_compliment_count(
        user_id=user_id,
        counts=request.counts,
        reason=request.reason,
        source="user_action"
    )

    if not result.get("success"):
        error_detail = result.get("error", "Failed to deduct compliment count")

        # Return appropriate error
        if "Insufficient compliments" in error_detail:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=error_detail
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=error_detail
            )

    return UserComplimentTransactionResponse(
        status_code=200,
        message="Compliment count deducted successfully",
        compliment_count=result["compliment_count"],
        counts_changed=request.counts,
        reason=request.reason
    )


# ==================== Compliment History Endpoint ====================

@router.get("/compliment-history", response_model=ComplimentHistoryResponse, status_code=status.HTTP_200_OK, include_in_schema=False)
async def get_compliment_history(
    cursor: Optional[str] = Query(None, description="Cursor for pagination (pass 'next' from previous response, or omit to start fresh)"),
    limit: int = Query(50, ge=1, le=100, description="Number of records to return (default: 50, max: 100)"),
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Get user's compliment transaction history with cache-based pagination

    **Pagination Behavior:**
    - First request (no cursor): Returns fresh results and clears any previous pagination cache
    - Subsequent requests (with cursor='next'): Returns next page excluding already shown records
    - Cache expires after 24 hours automatically

    **Query Parameters:**
    - **cursor**: Pagination cursor (pass 'next' from previous response, or omit to start fresh)
    - **limit**: Number of records to return (default: 50, max: 100)

    **Returns:**
    - **total_records**: Number of records in current response
    - **has_more**: Whether there are more results available
    - **next_cursor**: Cursor for next page
    - **history**: List of compliment transactions (sorted by date, newest first)

    **Transaction Fields:**
    - **_id**: Transaction ID
    - **user_id**: User ID
    - **transaction_type**: "add" or "deduct"
    - **counts**: Compliments added (positive) or deducted (negative)
    - **reason**: Reason for transaction
    - **source**: Source of transaction (manual, subscription, user_action, etc.)
    - **balance_after**: Compliment count balance after this transaction
    - **created_at**: Transaction timestamp

    Requires authentication.
    """
    db = get_database()
    compliment_service = ComplimentService(db)

    user_id = str(current_user["_id"])

    # Cache-based pagination
    cache_key = f"compliment_history_shown:{user_id}"
    shown_transaction_ids = []

    if cursor:
        # Cursor exists - fetch shown IDs from cache
        cached_ids = await redis_client.get(cache_key)
        if cached_ids and isinstance(cached_ids, list):
            shown_transaction_ids = cached_ids
            print(f"📋 Loaded {len(shown_transaction_ids)} shown compliment transaction IDs from cache")
    else:
        # No cursor (first request) - clear cache and start fresh
        await redis_client.delete(cache_key)
        print(f"🗑️ Cleared compliment history pagination cache for user {user_id}")

    history = await compliment_service.get_compliment_history(
        user_id=user_id,
        limit=limit,
        exclude_transaction_ids=shown_transaction_ids
    )

    # Update cache with shown transaction IDs
    next_cursor = None
    if history:
        # Collect transaction_ids from current page
        current_page_transaction_ids = [str(txn["_id"]) for txn in history]

        # Add to shown_transaction_ids list
        all_shown_transaction_ids = shown_transaction_ids + current_page_transaction_ids

        # Store updated list in cache (24 hour expiry)
        await redis_client.set(cache_key, all_shown_transaction_ids, expire=86400)
        print(f"💾 Stored {len(all_shown_transaction_ids)} shown compliment transaction IDs in cache")

        # Generate cursor if we got full limit (might be more)
        if len(history) >= limit:
            next_cursor = "next"

    return ComplimentHistoryResponse(
        total_records=len(history),
        has_more=next_cursor is not None,
        next_cursor=next_cursor,
        history=history
    )


# ==================== User Boost Count Endpoints ====================

@router.get("/current-user/boosts", response_model=CurrentUserBoostResponse, status_code=status.HTTP_200_OK, include_in_schema=False)
async def get_current_user_boost_count(
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Get current user's boost count

    Returns the current authenticated user's boost count balance.

    **Returns:**
    - **status_code**: HTTP status code (200)
    - **message**: Success message
    - **boost_count**: Current boost count balance

    **Example Response:**
    ```json
    {
      "status_code": 200,
      "message": "Boost count retrieved successfully",
      "boost_count": 3
    }
    ```

    Requires authentication.
    """
    # Get boost count from current user object
    boost_count = current_user.get("boost_count", 0)

    return CurrentUserBoostResponse(
        status_code=200,
        message="Boost count retrieved successfully",
        boost_count=boost_count
    )


@router.post("/current-user/add-boosts", response_model=UserBoostTransactionResponse, status_code=status.HTTP_200_OK, include_in_schema=False)
async def add_current_user_boost_count(
    request: AddUserBoostRequest,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Add boost count to current user's account

    Adds the specified number of boosts to the authenticated user's boost balance.

    **Request Body:**
    - **counts**: Number of boosts to add (must be positive)
    - **reason**: Reason for adding boosts (required)

    **Example Request:**
    ```json
    {
      "counts": 5,
      "reason": "Premium subscription bonus"
    }
    ```

    **Example Response:**
    ```json
    {
      "status_code": 200,
      "message": "Boost count added successfully",
      "boost_count": 8,
      "counts_changed": 5,
      "reason": "Premium subscription bonus"
    }
    ```

    Requires authentication.
    """
    db = get_database()
    boost_service = BoostService(db)

    user_id = str(current_user["_id"])

    # Add boost count
    result = await boost_service.add_boost_count(
        user_id=user_id,
        counts=request.counts,
        reason=request.reason,
        source="user_action"
    )

    if not result.get("success"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result.get("error", "Failed to add boost count")
        )

    return UserBoostTransactionResponse(
        status_code=200,
        message="Boost count added successfully",
        boost_count=result["boost_count"],
        counts_changed=request.counts,
        reason=request.reason
    )


@router.post("/current-user/deduct-boosts", response_model=UserBoostTransactionResponse, status_code=status.HTTP_200_OK, include_in_schema=False)
async def deduct_current_user_boost_count(
    request: DeductUserBoostRequest,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Deduct boost count from current user's account

    Deducts the specified number of boosts from the authenticated user's boost balance.

    **Request Body:**
    - **counts**: Number of boosts to deduct (must be positive)
    - **reason**: Reason for deducting boosts (required)

    **Example Request:**
    ```json
    {
      "counts": 1,
      "reason": "Used profile boost"
    }
    ```

    **Example Response:**
    ```json
    {
      "status_code": 200,
      "message": "Boost count deducted successfully",
      "boost_count": 2,
      "counts_changed": 1,
      "reason": "Used profile boost"
    }
    ```

    **Note:** This will fail if user doesn't have enough boosts.

    Requires authentication.
    """
    db = get_database()
    boost_service = BoostService(db)

    user_id = str(current_user["_id"])

    # Deduct boost count
    result = await boost_service.deduct_boost_count(
        user_id=user_id,
        counts=request.counts,
        reason=request.reason,
        source="user_action"
    )

    if not result.get("success"):
        error_detail = result.get("error", "Failed to deduct boost count")

        # Return appropriate error
        if "Insufficient boosts" in error_detail:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=error_detail
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=error_detail
            )

    return UserBoostTransactionResponse(
        status_code=200,
        message="Boost count deducted successfully",
        boost_count=result["boost_count"],
        counts_changed=request.counts,
        reason=request.reason
    )


@router.get("/current-user/admin-rewards-points", response_model=CurrentUserAdminRewardsResponse, status_code=status.HTTP_200_OK)
async def get_current_user_admin_rewards_points(
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Get all admin rewards with deduction status for current user

    Returns all admin rewards from the admin_rewards collection with an `is_deducted` flag
    indicating whether the current user has already deducted/used that reward.
    Also includes current week streak data showing which days the user logged in.

    **Logic:**
    1. Collects all deducted rewards points history for the current user
    2. Extracts all admin_rewards_ids from the deduction history
    3. Fetches all admin rewards from the admin_rewards collection
    4. Marks `is_deducted=True` for rewards that the user has already deducted
    5. Queries rewards_history for daily_streak entries in current week (Sun-Sat)
    6. Returns list of day names when user logged in

    **Response:**
    - **status_code**: HTTP status code
    - **message**: Response message
    - **rewards_points**: Current user's total rewards points
    - **daily_streak_count**: Current user's daily streak count
    - **days_streak**: List of day names (Sun, Mon, Tue, etc.) when user logged in this week
    - **total_count**: Total number of admin rewards
    - **data**: List of admin rewards with the following fields:
        - **_id**: Admin reward ID
        - **title**: Reward title
        - **body**: Reward description
        - **max_count**: Maximum count/limit for this reward
        - **is_deducted**: Whether the current user has deducted this reward
        - **created_at**: Creation timestamp
        - **updated_at**: Last update timestamp

    **Example Response:**
    ```json
    {
      "status_code": 200,
      "message": "Admin rewards retrieved successfully",
      "rewards_points": 150,
      "daily_streak_count": 7,
      "days_streak": ["Sun", "Mon", "Tue", "Wed"],
      "total_count": 2,
      "data": [
        {
          "_id": "507f1f77bcf86cd799439011",
          "title": "Daily Login Bonus",
          "body": "Get 10 points for logging in daily",
          "max_count": 100,
          "is_deducted": true,
          "created_at": "2025-12-16T10:30:00",
          "updated_at": "2025-12-16T10:30:00"
        },
        {
          "_id": "507f1f77bcf86cd799439012",
          "title": "Profile Completion Reward",
          "body": "Complete your profile to earn 50 points",
          "max_count": 200,
          "is_deducted": false,
          "created_at": "2025-12-16T11:00:00",
          "updated_at": "2025-12-16T11:00:00"
        }
      ]
    }
    ```

    **Use Cases:**
    - Display available rewards to users
    - Show which rewards have already been claimed
    - Filter out already-claimed rewards
    - Track user's reward redemption history
    - Display current week login streak with visual indicators

    Requires authentication.
    """
    db = get_database()
    rewards_service = RewardsService(db)

    user_id = str(current_user["_id"])

    # Get current user's rewards points and daily streak count
    rewards_points = current_user.get("rewards_points", 0)
    daily_streak_count = current_user.get("daily_streak_count", 0)

    # Get all admin rewards with deduction status
    rewards_with_status = await rewards_service.get_admin_rewards_with_deduction_status(user_id)

    # Get current week streak days
    days_streak = await rewards_service.get_current_week_streak_days(user_id)

    # Convert to response models
    reward_responses = [
        AdminRewardWithDeductionStatus(
            reward_id=str(reward["reward_id"]),
            title=reward["title"],
            body=reward["body"],
            max_count=reward["max_count"],
            reward_type=reward["reward_type"],
            rewards_count=reward["rewards_count"],
            is_renew=reward["is_renew"],
            claimed_count=reward["claimed_count"],
            is_active=reward["is_active"],
            is_deducted=reward["is_deducted"],
            created_at=reward["created_at"],
            updated_at=reward.get("updated_at")
        )
        for reward in rewards_with_status
    ]

    return CurrentUserAdminRewardsResponse(
        status_code=200,
        message="Admin rewards retrieved successfully",
        rewards_points=rewards_points,
        daily_streak_count=daily_streak_count,
        days_streak=days_streak,
        total_count=len(reward_responses),
        data=reward_responses
    )


@router.post("/collect-reward", response_model=CollectRewardResponse, status_code=status.HTTP_200_OK)
async def collect_reward(
    request: CollectRewardRequest,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Collect a reward from admin rewards

    This endpoint allows users to collect rewards from the admin_rewards collection.

    **Process Flow:**
    1. Deduct max_count from user's rewards_points
    2. Add deduction record to rewards_history
    3. Based on reward_type:
       - **compliment**: Add rewards_count to user's compliment_count and log in compliment_history
       - **boost**: Add rewards_count to user's boost_count and log in boost_history
       - **other types**: Return success without processing (not yet supported)
    4. Increment claimed_count in admin_rewards collection

    **Request Body:**
    - **admin_reward_id**: The reward_id field from admin_rewards collection (not _id)

    **Example Request:**
    ```json
    {
      "admin_reward_id": "6965053b072066d64e371132"
    }
    ```

    **Example Response (Compliment):**
    ```json
    {
      "status_code": 200,
      "message": "Successfully collected 1 compliment(s)",
      "reward_type": "compliment",
      "rewards_count": 1,
      "balance_after": 6,
      "points_deducted": 20,
      "rewards_points_after": 130
    }
    ```

    **Example Response (Boost):**
    ```json
    {
      "status_code": 200,
      "message": "Successfully collected 3 boost(s)",
      "reward_type": "boost",
      "rewards_count": 3,
      "balance_after": 8,
      "points_deducted": 45,
      "rewards_points_after": 105
    }
    ```

    **Error Cases:**
    - Reward not found
    - Reward is not active
    - Maximum claim limit reached
    - Insufficient rewards points

    Requires authentication.
    """
    db = get_database()
    rewards_service = RewardsService(db)

    user_id = str(current_user["_id"])

    # Collect the reward
    result = await rewards_service.collect_reward(
        user_id=user_id,
        admin_reward_id=request.admin_reward_id
    )

    if not result.get("success"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result.get("error", "Failed to collect reward")
        )

    return CollectRewardResponse(
        status_code=200,
        message=result.get("message", "Reward collected successfully"),
        reward_type=result.get("reward_type", ""),
        rewards_count=result.get("rewards_count", 0),
        balance_after=result.get("balance_after", 0),
        points_deducted=result.get("points_deducted", 0),
        rewards_points_after=result.get("rewards_points_after", 0)
    )
