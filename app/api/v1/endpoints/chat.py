from fastapi import APIRouter, HTTPException, status, Depends, Query, UploadFile, File, Form
from typing import Dict, Any, Optional, List
from datetime import datetime
from app.core.database import get_database
from app.api.dependencies import get_current_active_user
from app.services.chat_service import ChatService
from app.services.message_notification_service import send_message_notification_background
from app.core.redis_client import redis_client
from app.schemas.chat import (
    StartConversationRequest,
    SendMessageRequest,
    DeleteMessageRequest,
    MuteConversationRequest,
    BlockUserRequest,
    DisappearingMessagesRequest,
    SearchMessagesRequest,
    ConversationListResponse,
    ConversationResponse,
    ConversationDetailResponse,
    MessageResponse,
    GetMessagesResponse
)
from bson import ObjectId
from app.api.v1.endpoints.websocket_v2 import (
    broadcast_new_message,
    broadcast_message_edited,
    broadcast_message_deleted,
    broadcast_conversation_created,
    broadcast_conversation_updated,
    broadcast_conversation_deleted
)


router = APIRouter()


# ==================== Conversation Endpoints ====================

@router.post("/conversations/start", response_model=ConversationResponse, status_code=status.HTTP_201_CREATED)
async def start_conversation(
    request: StartConversationRequest,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Start a new conversation with another user

    Creates a new one-to-one conversation or returns existing conversation.
    Optionally sends initial messages from both users.

    **Request Body:**
    - `recipient_user_id`: User ID to start conversation with (required)
    - `initial_message`: Message from matched user (recipient) to current user (optional)
    - `reply_message`: Reply message from current user to matched user (optional)

    **Logic:**
    - `initial_message` is sent as a message from **matched user** (sender_id = recipient_user_id)
    - `reply_message` is sent as a message from **current user** (sender_id = current_user)
    - Both messages are stored in BOTH bidirectional conversation documents
    - Messages are added in chronological order (initial_message first, then reply_message)

    **Use Case:**
    When a user receives a match/like with a message, you can create the conversation with:
    - `initial_message`: The message the matched user sent
    - `reply_message`: The current user's reply to that message

    Requires authentication.
    """
    db = get_database()
    chat_service = ChatService(db)
    
    user_id = str(current_user["_id"])
    
    # Check if trying to message self
    if user_id == request.recipient_user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot start conversation with yourself"
        )

    # Check if recipient exists (convert string to ObjectId)
    try:
        recipient = await db.users.find_one({"_id": ObjectId(request.recipient_user_id)})
    except Exception:
        # Invalid ObjectId format
        recipient = None

    if not recipient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recipient user not found"
        )
    
    # Check if blocked
    is_blocked = await chat_service.is_user_blocked(user_id, request.recipient_user_id)
    if is_blocked:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot start conversation with blocked user"
        )
    
    # Get or create conversation
    success, message, conversation = await chat_service.get_or_create_conversation(
        user_id, request.recipient_user_id
    )
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        )
    
    # Check if this is a new conversation (not existing)
    is_new_conversation = conversation.get("_is_new", False)
    print(f"🔍 Conversation check: is_new={is_new_conversation}, conversation_id={conversation.get('conversation_id')}")

    # Send messages in chronological order
    # IMPORTANT: Use shared conversation_id (conv_xxx) instead of document _id
    # This allows messages to be sent from either participant
    shared_conversation_id = conversation.get("conversation_id")
    messages_sent = []

    print(f"🔑 Using shared conversation_id: {shared_conversation_id}")

    # 1. Send initial_message (from matched user/recipient to current user)
    if request.initial_message:
        print(f"📤 [1/2] Sending initial_message from matched user {request.recipient_user_id} to current user {user_id}")
        print(f"    Text: '{request.initial_message[:50]}...'")
        success, msg, message_obj = await chat_service.send_message(
            conversation_id=shared_conversation_id,  # Use shared conv_id, not document _id
            sender_id=request.recipient_user_id,  # Sender is the matched user (recipient)
            message_type="text",
            message_text=request.initial_message
        )

        if not success:
            print(f"❌ Failed to send initial_message: {msg}")
        else:
            print(f"✅ initial_message sent successfully")
            print(f"    Message ID: {message_obj.get('message_id')}")
            print(f"    Sender: {message_obj.get('sender_name')} ({message_obj.get('sender_id')})")
            messages_sent.append(message_obj)

            # Send notification to current user (recipient of initial message)
            import asyncio
            asyncio.create_task(send_message_notification_background(
                db=db,
                conversation_id=shared_conversation_id,
                sender_id=request.recipient_user_id,
                message_text=request.initial_message,
                message_type="text"
            ))

    # 2. Send reply_message (from current user to matched user/recipient)
    if request.reply_message:
        print(f"📤 [2/2] Sending reply_message from current user {user_id} to matched user {request.recipient_user_id}")
        print(f"    Text: '{request.reply_message[:50]}...'")
        success, msg, message_obj = await chat_service.send_message(
            conversation_id=shared_conversation_id,  # Use shared conv_id, not document _id
            sender_id=user_id,  # Sender is the current user
            message_type="text",
            message_text=request.reply_message
        )

        if not success:
            print(f"❌ Failed to send reply_message: {msg}")
        else:
            print(f"✅ reply_message sent successfully")
            print(f"    Message ID: {message_obj.get('message_id')}")
            print(f"    Sender: {message_obj.get('sender_name')} ({message_obj.get('sender_id')})")
            messages_sent.append(message_obj)

            # Send notification to recipient user
            import asyncio
            asyncio.create_task(send_message_notification_background(
                db=db,
                conversation_id=shared_conversation_id,
                sender_id=user_id,
                message_text=request.reply_message,
                message_type="text"
            ))

    # Refresh conversation to get updated messages array (if any messages were sent)
    if request.initial_message or request.reply_message:
        conversation = await chat_service.get_conversation_by_id(str(conversation["_id"]), user_id)
        total_messages = len(conversation.get('messages', []))
        print(f"✅ Conversation refreshed - Total messages in DB: {total_messages}")
        print(f"   Messages sent in this request: {len(messages_sent)}")

        if total_messages != len(messages_sent):
            print(f"⚠️  WARNING: Message count mismatch!")
            print(f"   Expected: {len(messages_sent)}, Got: {total_messages}")

        # Log all messages in the conversation
        for i, msg in enumerate(conversation.get('messages', []), 1):
            print(f"   Message {i}: {msg.get('message_id')} from {msg.get('sender_name')} - '{msg.get('message_text', '')[:30]}...'")

    # Broadcast new conversation to both participants (only if it's a new conversation)
    if is_new_conversation:
        try:
            participant_ids = [user_id, request.recipient_user_id]
            conversation_copy = conversation.copy()
            conversation_copy["_id"] = str(conversation_copy["_id"])

            print(f"🔔 Starting broadcast for new conversation: {conversation_copy['_id']}")
            print(f"   Participants: {participant_ids}")

            await broadcast_conversation_created(
                conversation_id=str(conversation["_id"]),
                participant_ids=participant_ids,
                conversation_data=conversation_copy
            )

            print(f"✅ Broadcast completed for new conversation")
        except Exception as e:
            print(f"❌ WebSocket broadcast error (new conversation): {e}")
            import traceback
            traceback.print_exc()

    # Return raw database structure
    conversation["_id"] = str(conversation["_id"])
    return conversation


@router.get("/conversations", response_model=ConversationListResponse, status_code=status.HTTP_200_OK)
async def get_conversations(
    cursor: Optional[str] = Query(None, description="Cursor for pagination (pass 'next' from previous response, or omit to start fresh)"),
    limit: int = Query(50, ge=1, le=100, description="Number of conversations to return (default: 50, max: 100)"),
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Get all conversations for the current user with cache-based pagination

    Returns exact database structure including messages array.
    Sorted by last message time (newest first).

    **Pagination Behavior:**
    - First request (no cursor): Returns fresh results and clears any previous pagination cache
    - Subsequent requests (with cursor='next'): Returns next page excluding already shown conversations
    - Cache expires after 24 hours automatically

    Requires authentication.
    """
    db = get_database()
    chat_service = ChatService(db)

    user_id = str(current_user["_id"])

    # Cache-based pagination
    cache_key = f"conversations_shown:{user_id}"
    shown_conversation_ids = []

    if cursor:
        # Cursor exists - fetch shown IDs from cache
        cached_ids = await redis_client.get(cache_key)
        if cached_ids and isinstance(cached_ids, list):
            shown_conversation_ids = cached_ids
            print(f"📋 Loaded {len(shown_conversation_ids)} shown conversation IDs from cache")
    else:
        # No cursor (first request) - clear cache and start fresh
        await redis_client.delete(cache_key)
        print(f"🗑️ Cleared conversations pagination cache for user {user_id}")

    # Get conversations (returns raw database documents)
    conversations = await chat_service.get_user_conversations(user_id, limit=limit, exclude_conversation_ids=shown_conversation_ids)

    # Convert ObjectId to string for JSON serialization
    formatted_conversations = []
    for conv in conversations:
        conv["_id"] = str(conv["_id"])
        formatted_conversations.append(conv)

    # Update cache with shown conversation IDs
    next_cursor = None
    if formatted_conversations:
        # Collect conversation_ids from current page
        current_page_conv_ids = [conv["conversation_id"] for conv in formatted_conversations]

        # Add to shown_conversation_ids list
        all_shown_conv_ids = shown_conversation_ids + current_page_conv_ids

        # Store updated list in cache (24 hour expiry)
        await redis_client.set(cache_key, all_shown_conv_ids, expire=86400)
        print(f"💾 Stored {len(all_shown_conv_ids)} shown conversation IDs in cache")

        # Generate cursor if we got full limit (might be more)
        if len(formatted_conversations) >= limit:
            next_cursor = "next"

    return ConversationListResponse(
        total=len(formatted_conversations),
        has_more=next_cursor is not None,
        next_cursor=next_cursor,
        conversations=formatted_conversations
    )


@router.get("/conversations/{conversation_id}", response_model=ConversationDetailResponse, status_code=status.HTTP_200_OK)
async def get_conversation_detail(
    conversation_id: str,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Get detailed conversation info by shared conversation_id (e.g., conv_xxx)

    Returns exact database structure including messages array, plus:
    - Fresh user profile info
    - Shared media counts
    - Block status

    Requires authentication.
    """
    db = get_database()
    chat_service = ChatService(db)

    user_id = str(current_user["_id"])

    # Get conversation by shared conversation_id (e.g., conv_6940f16c482942215c2297aa)
    conversation = await chat_service.get_conversation_by_shared_id(conversation_id, user_id)

    if not conversation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found"
        )

    # Get other user ID
    other_user_id = conversation.get("other_user_id")

    if not other_user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid conversation"
        )

    # Get fresh user data for detailed view
    try:
        other_user = await db.users.find_one({"_id": ObjectId(other_user_id)})
    except Exception:
        other_user = None

    if not other_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Other user not found"
        )

    # Get real-time online status from WebSocket manager
    from app.api.v1.endpoints.websocket_v2 import ws_manager
    is_online = ws_manager.is_user_online(other_user_id)

    # Update conversation with real-time online status
    conversation["other_user_is_online"] = is_online
    if not is_online:
        conversation["other_user_last_seen"] = other_user.get("last_seen")

    # Get shared media counts (use the shared conversation_id)
    media_counts = await chat_service.get_shared_media_count(conversation_id, user_id)

    # Get all shared content (media, docs, links)
    shared_content = await chat_service.get_all_shared_content(conversation_id, user_id)

    try:
        success_read, msg_read, data_read = await chat_service.mark_messages_as_read(
            conversation_id, user_id
        )

        if success_read and data_read and data_read.get("read_message_ids"):
            shared_conv_id = conversation.get("conversation_id")

            # Broadcast read receipt
            from app.api.v1.endpoints.websocket_v2 import broadcast_messages_read
            await broadcast_messages_read(
                conversation_id=shared_conv_id,
                message_ids=data_read.get("read_message_ids"),
                read_by_user_id=user_id,
                read_at=data_read.get("read_at"),
                recipient_user_id=other_user_id
            )
            print(f"📖 Auto-marked {len(data_read.get('read_message_ids', []))} messages as read when viewing conversation details")

            # Update unread_count in response
            conversation["unread_count"] = 0
    except Exception as e:
        print(f"Auto mark as read error: {e}")

    # Check if blocked by other user
    is_blocked_by_other = await chat_service.is_user_blocked(other_user_id, user_id)

    # Return conversation with additional fresh user data
    conversation["_id"] = str(conversation["_id"])
    conversation["other_user_email"] = other_user.get("email")
    conversation["other_user_bio"] = other_user.get("bio")
    conversation["is_blocked_by_other"] = is_blocked_by_other
    conversation["shared_media_count"] = media_counts.get("media", 0)
    conversation["shared_docs_count"] = media_counts.get("docs", 0)
    conversation["shared_links_count"] = media_counts.get("links", 0)
    conversation["shared_media"] = {
        "media": shared_content.get("media", []),
        "docs": shared_content.get("docs", []),
        "links": shared_content.get("links", [])
    }

    return conversation


@router.post("/conversations/{conversation_id}/clear", status_code=status.HTTP_200_OK)
async def clear_chat(
    conversation_id: str,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Clear chat history for the current user (soft delete all messages)

    Sets is_deleted=True on all messages in the conversation.
    Messages are not actually deleted, just marked as deleted.
    This only affects the current user's conversation document.

    Accepts shared conversation_id (e.g., conv_xxx) or document _id.

    Requires authentication.
    """
    db = get_database()
    chat_service = ChatService(db)

    user_id = str(current_user["_id"])

    success, message = await chat_service.clear_chat(conversation_id, user_id)

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        )

    # Broadcast clear chat update to user's conversation list
    try:
        await broadcast_conversation_updated(
            conversation_id=conversation_id,
            participant_ids=[user_id],
            update_type="clear_chat",
            update_data={"cleared_at": datetime.utcnow().isoformat()}
        )
    except Exception as e:
        print(f"WebSocket broadcast error (clear_chat): {e}")

    return {
        "success": True,
        "message": message
    }


@router.post("/conversations/{conversation_id}/mute", status_code=status.HTTP_200_OK)
async def mute_conversation(
    conversation_id: str,
    request: MuteConversationRequest,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Mute conversation notifications with duration

    Duration options:
    - '8_hours': Mute for 8 hours
    - '1_week': Mute for 1 week
    - 'always': Mute permanently (until manually unmuted)

    When muted, the user won't receive push notifications for new messages.
    Mute will automatically expire based on duration (except 'always').

    Accepts shared conversation_id (e.g., conv_xxx) or document _id.

    Requires authentication.
    """
    db = get_database()
    chat_service = ChatService(db)

    user_id = str(current_user["_id"])

    success, message = await chat_service.mute_conversation(
        conversation_id, user_id, request.duration
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        )

    # Broadcast mute update to user's conversation list
    try:
        await broadcast_conversation_updated(
            conversation_id=conversation_id,
            participant_ids=[user_id],
            update_type="mute",
            update_data={"is_muted": True, "mute_duration": request.duration}
        )
    except Exception as e:
        print(f"WebSocket broadcast error (mute): {e}")

    return {
        "success": True,
        "message": message
    }


@router.post("/conversations/{conversation_id}/unmute", status_code=status.HTTP_200_OK)
async def unmute_conversation(
    conversation_id: str,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Unmute conversation notifications

    Removes mute from conversation, allowing push notifications again.

    Accepts shared conversation_id (e.g., conv_xxx) or document _id.

    Requires authentication.
    """
    db = get_database()
    chat_service = ChatService(db)

    user_id = str(current_user["_id"])

    success, message = await chat_service.unmute_conversation(conversation_id, user_id)

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        )

    # Broadcast unmute update to user's conversation list
    try:
        await broadcast_conversation_updated(
            conversation_id=conversation_id,
            participant_ids=[user_id],
            update_type="unmute",
            update_data={"is_muted": False}
        )
    except Exception as e:
        print(f"WebSocket broadcast error (unmute): {e}")

    return {
        "success": True,
        "message": message
    }


@router.post("/conversations/{conversation_id}/disappearing-messages", status_code=status.HTTP_200_OK)
async def update_disappearing_messages(
    conversation_id: str,
    request: DisappearingMessagesRequest,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Update disappearing messages duration for a conversation

    **Durations:**
    - `off`: Disable disappearing messages (default)
    - `24_hours`: Messages disappear after 24 hours
    - `7_days`: Messages disappear after 7 days
    - `30_days`: Messages disappear after 30 days
    - `90_days`: Messages disappear after 90 days

    When enabled, messages older than the specified duration will be automatically
    marked as deleted (is_deleted=True).

    Accepts shared conversation_id (e.g., conv_xxx) or document _id.

    Requires authentication.
    """
    db = get_database()
    chat_service = ChatService(db)

    user_id = str(current_user["_id"])

    success, message = await chat_service.update_disappearing_messages(
        conversation_id, user_id, request.duration
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        )

    return {
        "success": True,
        "message": message,
        "duration": request.duration
    }


@router.post("/conversations/{conversation_id}/pin", status_code=status.HTTP_200_OK)
async def pin_conversation(
    conversation_id: str,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Pin conversation to top of conversation list

    Pinned conversations appear first in the conversation list,
    sorted by latest message among pinned conversations.

    Accepts shared conversation_id (e.g., conv_xxx) or document _id.

    Requires authentication.
    """
    db = get_database()
    chat_service = ChatService(db)

    user_id = str(current_user["_id"])

    success, message = await chat_service.pin_conversation(conversation_id, user_id, True)

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        )

    # Broadcast pin update to user's conversation list
    try:
        await broadcast_conversation_updated(
            conversation_id=conversation_id,
            participant_ids=[user_id],
            update_type="pin",
            update_data={"is_pinned": True}
        )
    except Exception as e:
        print(f"WebSocket broadcast error (pin): {e}")

    return {
        "success": True,
        "message": message
    }


@router.post("/conversations/{conversation_id}/unpin", status_code=status.HTTP_200_OK)
async def unpin_conversation(
    conversation_id: str,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Unpin conversation from top of conversation list

    Conversation will return to normal sorting by latest message.

    Accepts shared conversation_id (e.g., conv_xxx) or document _id.

    Requires authentication.
    """
    db = get_database()
    chat_service = ChatService(db)

    user_id = str(current_user["_id"])

    success, message = await chat_service.pin_conversation(conversation_id, user_id, False)

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        )

    # Broadcast unpin update to user's conversation list
    try:
        await broadcast_conversation_updated(
            conversation_id=conversation_id,
            participant_ids=[user_id],
            update_type="unpin",
            update_data={"is_pinned": False}
        )
    except Exception as e:
        print(f"WebSocket broadcast error (unpin): {e}")

    return {
        "success": True,
        "message": message
    }


@router.post("/conversations/{conversation_id}/add-to-favorites", status_code=status.HTTP_200_OK)
async def add_to_favorites(
    conversation_id: str,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Add conversation to favorites

    Mark a conversation as favorite for quick access.
    Favorited conversations can be filtered in the conversation list.

    Accepts shared conversation_id (e.g., conv_xxx) or document _id.

    Requires authentication.
    """
    db = get_database()
    chat_service = ChatService(db)

    user_id = str(current_user["_id"])

    success, message = await chat_service.update_favorite_status(conversation_id, user_id, True)

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        )

    # Broadcast favorite update to user's conversation list
    try:
        await broadcast_conversation_updated(
            conversation_id=conversation_id,
            participant_ids=[user_id],
            update_type="favorite",
            update_data={"is_favorite": True}
        )
    except Exception as e:
        print(f"WebSocket broadcast error (favorite): {e}")

    return {
        "success": True,
        "message": message
    }


@router.post("/conversations/{conversation_id}/remove-from-favorites", status_code=status.HTTP_200_OK)
async def remove_from_favorites(
    conversation_id: str,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Remove conversation from favorites

    Unmark a conversation as favorite.

    Accepts shared conversation_id (e.g., conv_xxx) or document _id.

    Requires authentication.
    """
    db = get_database()
    chat_service = ChatService(db)

    user_id = str(current_user["_id"])

    success, message = await chat_service.update_favorite_status(conversation_id, user_id, False)

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        )

    # Broadcast unfavorite update to user's conversation list
    try:
        await broadcast_conversation_updated(
            conversation_id=conversation_id,
            participant_ids=[user_id],
            update_type="unfavorite",
            update_data={"is_favorite": False}
        )
    except Exception as e:
        print(f"WebSocket broadcast error (unfavorite): {e}")

    return {
        "success": True,
        "message": message
    }


# ==================== Helper Functions ====================

async def format_conversation_response(
    conversation: Dict[str, Any],
    user_id: str,
    db
) -> ConversationResponse:
    """Format conversation for response (supports bi-directional model)"""

    # Check if this is a bi-directional conversation (new model)
    if "other_user_id" in conversation:
        # New bi-directional model - all info is already cached
        other_user_id = conversation.get("other_user_id")

        # Check if blocked by other user
        is_blocked_by_other = False
        if other_user_id:
            chat_service = ChatService(db)
            is_blocked_by_other = await chat_service.is_user_blocked(other_user_id, user_id)

        # Get real-time online status from WebSocket manager
        from app.api.v1.endpoints.websocket_v2 import ws_manager
        is_online = ws_manager.is_user_online(other_user_id) if other_user_id else False

        # Get fresh last_seen from database if user is offline
        last_seen = conversation.get("other_user_last_seen")
        if not is_online and other_user_id:
            try:
                other_user = await db.users.find_one({"_id": ObjectId(other_user_id)})
                if other_user:
                    last_seen = other_user.get("last_seen")
            except Exception:
                pass

        return ConversationResponse(
            conversation_id=str(conversation["_id"]),
            conversation_type="one_to_one",
            other_user_id=other_user_id,
            other_user_name=conversation.get("other_user_name"),
            other_user_username=conversation.get("other_user_username"),
            other_user_photo_url=conversation.get("other_user_photo_url"),
            other_user_is_online=is_online,  # Real-time online status
            other_user_last_seen=last_seen,
            group_name=None,
            group_photo_url=None,
            last_message_text=conversation.get("last_message_text"),
            last_message_type=conversation.get("last_message_type"),
            last_message_sender_id=conversation.get("last_message_sender_id"),
            last_message_at=conversation.get("last_message_at"),
            unread_count=conversation.get("unread_count", 0),
            is_muted=conversation.get("is_muted", False),
            is_blocked=conversation.get("is_blocked", False),
            is_blocked_by_other=is_blocked_by_other,
            created_at=conversation["created_at"],
            updated_at=conversation["updated_at"]
        )

    # Old model with participants array (for backward compatibility)
    else:
        other_user_id = None
        my_participant = None

        for participant in conversation["participants"]:
            if participant["user_id"] == user_id:
                my_participant = participant
            else:
                other_user_id = participant["user_id"]

        other_user = None
        if other_user_id:
            try:
                other_user = await db.users.find_one({"_id": ObjectId(other_user_id)})
            except Exception:
                other_user = None

        # Check if blocked by other user
        is_blocked_by_other = False
        if other_user_id:
            chat_service = ChatService(db)
            is_blocked_by_other = await chat_service.is_user_blocked(other_user_id, user_id)

        return ConversationResponse(
            conversation_id=str(conversation["_id"]),
            conversation_type=conversation["conversation_type"],
            other_user_id=other_user_id,
            other_user_name=other_user.get("name") if other_user else None,
            other_user_username=other_user.get("username") if other_user else None,
            other_user_photo_url=other_user.get("profile_picture") if other_user else None,
            other_user_is_online=other_user.get("is_online", False) if other_user else False,
            other_user_last_seen=other_user.get("last_seen") if other_user else None,
            group_name=conversation.get("group_name"),
            group_photo_url=conversation.get("group_photo_url"),
            last_message_text=conversation.get("last_message_text"),
            last_message_type=conversation.get("last_message_type"),
            last_message_sender_id=conversation.get("last_message_sender_id"),
            last_message_at=conversation.get("last_message_at"),
            unread_count=my_participant.get("unread_count", 0) if my_participant else 0,
            is_muted=my_participant.get("is_muted", False) if my_participant else False,
            is_blocked=my_participant.get("is_blocked", False) if my_participant else False,
            is_blocked_by_other=is_blocked_by_other,
            created_at=conversation["created_at"],
            updated_at=conversation["updated_at"]
        )


# ==================== Message Endpoints ====================

@router.post("/messages/send", response_model=MessageResponse, status_code=status.HTTP_201_CREATED)
async def send_message(
    conversation_id: str = Form(...),
    message_type: str = Form(...),
    message_text: Optional[str] = Form(None),
    edited_message_id: Optional[str] = Form(None),
    reply_message_id: Optional[str] = Form(None),
    files: List[UploadFile] = File(default=[]),
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Send or edit a message in bi-directional conversation

    **Required:**
    - `conversation_id`: Conversation ID (shared conv_xxx or document _id)
    - `message_type`: Type of message

    **Message Types:**
    - `text`: Text only message
    - `file`: File(s) only
    - `text+file`: Text with file(s) attachment

    **Optional:**
    - `message_text`: Text content (required for text and text+file types)
    - `edited_message_id`: If provided, edits existing message instead of creating new
    - `reply_message_id`: Message ID to reply to (e.g., "msg_xxx")
    - `files`: Multiple files (supports all file types: images, videos, documents, audio)

    **Edit Message:**
    - Provide `edited_message_id` to edit existing message
    - Updates message text and sets `is_edited=True`
    - Updates in BOTH bidirectional conversation documents

    **Reply to Message:**
    - Provide `reply_message_id` as string: "msg_xxx"
    - The full message data will be fetched and stored in reply_to field

    **File Upload:**
    - Supports multiple files
    - All file types supported (images, videos, documents, audio, etc.)
    - Files uploaded to S3 and URLs stored in attachments array

    Requires authentication.
    """
    db = get_database()
    chat_service = ChatService(db)

    user_id = str(current_user["_id"])

    # Filter out invalid files (empty filenames, etc.)
    valid_files = [f for f in files if f.filename]

    # Validate message_type
    allowed_types = ['text', 'file', 'text+file']
    if message_type not in allowed_types:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"message_type must be one of: {', '.join(allowed_types)}"
        )

    # Validate required fields based on message_type
    if message_type in ['text', 'text+file'] and not message_text:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"message_text is required for message_type '{message_type}'"
        )

    if message_type in ['file', 'text+file'] and len(valid_files) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"files are required for message_type '{message_type}'"
        )

    # Handle file uploads
    attachments = []
    if len(valid_files) > 0:
        for file in valid_files:
            success, message, attachment = await chat_service.upload_message_attachment(file, user_id)
            if not success:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"File upload failed: {message}"
                )
            attachments.append(attachment.model_dump())

    # OPTIMIZED: Send message (database operation only - fast)
    success, message, msg_data = await chat_service.send_message(
        conversation_id=conversation_id,
        sender_id=user_id,
        message_type=message_type,
        message_text=message_text,
        attachments=attachments,
        reply_message_id=reply_message_id,
        edited_message_id=edited_message_id
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        )

    # OPTIMIZED: Run all background operations asynchronously (non-blocking)
    import asyncio

    async def background_operations():
        """Handle all post-message operations in background"""
        try:
            # Mark messages as read (user is viewing the conversation)
            success_read, msg_read, data_read = await chat_service.mark_messages_as_read(
                conversation_id, user_id
            )

            # Get conversation info for broadcasts
            conversation = None
            if conversation_id.startswith("conv_"):
                conversation = await chat_service.get_conversation_by_shared_id(conversation_id, user_id)
            else:
                conversation = await chat_service.get_conversation_by_id(conversation_id, user_id)

            if not conversation:
                print(f"⚠️ Conversation not found for background operations")
                return

            other_user_id = conversation.get("other_user_id")
            shared_conv_id = conversation.get("conversation_id")

            # Prepare all broadcast tasks
            broadcast_tasks = []

            # 1. Broadcast new message or edit
            if edited_message_id:
                broadcast_tasks.append(
                    broadcast_message_edited(
                        conversation_id=shared_conv_id,
                        message_id=edited_message_id,
                        new_text=message_text or "",
                        sender_id=user_id
                    )
                )
            else:
                broadcast_tasks.append(
                    broadcast_new_message(
                        conversation_id=shared_conv_id,
                        message_data=msg_data,
                        sender_id=user_id
                    )
                )

            # 2. Broadcast read receipts if any
            if success_read and data_read and data_read.get("read_message_ids"):
                from app.api.v1.endpoints.websocket_v2 import broadcast_messages_read
                broadcast_tasks.append(
                    broadcast_messages_read(
                        conversation_id=shared_conv_id,
                        message_ids=data_read.get("read_message_ids"),
                        read_by_user_id=user_id,
                        read_at=data_read.get("read_at"),
                        recipient_user_id=other_user_id
                    )
                )
                print(f"📖 Auto-marked {len(data_read.get('read_message_ids', []))} messages as read")

            # Execute all broadcasts in parallel
            await asyncio.gather(*broadcast_tasks, return_exceptions=True)

            # 3. Send notification to recipient (only for new messages, not edits)
            if not edited_message_id:
                try:
                    await send_message_notification_background(
                        db=db,
                        conversation_id=shared_conv_id,
                        sender_id=user_id,
                        message_text=message_text,
                        message_type=message_type
                    )
                except Exception as notif_error:
                    print(f"⚠️ Notification error: {notif_error}")

            print(f"✅ Background operations completed for message {msg_data.get('message_id')}")

        except Exception as e:
            print(f"❌ Background operations error: {e}")
            import traceback
            traceback.print_exc()

    # Start background operations (non-blocking)
    asyncio.create_task(background_operations())

    # OPTIMIZED: Return response immediately without waiting for broadcasts
    return await format_message_response(msg_data, user_id, db)


@router.get("/conversations/{conversation_id}/messages", response_model=GetMessagesResponse, status_code=status.HTTP_200_OK)
async def get_messages(
    conversation_id: str,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    before_message_id: Optional[str] = Query(None),
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Get messages in a conversation

    **Parameters:**
    - `conversation_id`: Conversation ID (shared conversation_id like conv_xxx or document _id)

    Returns messages sorted by time (newest first).
    Supports pagination with skip/limit or before_message_id.

    **Pagination:**
    - Use `skip` and `limit` for offset-based pagination
    - Use `before_message_id` to get messages before a specific message (for infinite scroll)

    **Filtering:**
    - Excludes messages deleted by current user
    - Excludes messages deleted for everyone (unless sent by current user)
    - Respects "clear chat" timestamp

    Requires authentication.
    """
    db = get_database()
    chat_service = ChatService(db)

    user_id = str(current_user["_id"])

    # Get messages
    messages = await chat_service.get_messages(
        conversation_id, user_id, skip, limit, before_message_id
    )

    # Automatically mark all messages as read when fetching (user is viewing the conversation)
    try:
        success_read, msg_read, data_read = await chat_service.mark_messages_as_read(
            conversation_id, user_id
        )

        if success_read and data_read and data_read.get("read_message_ids"):
            # Get conversation to find other user
            conversation = None
            if conversation_id.startswith("conv_"):
                conversation = await chat_service.get_conversation_by_shared_id(conversation_id, user_id)
            else:
                conversation = await chat_service.get_conversation_by_id(conversation_id, user_id)

            if conversation:
                other_user_id = conversation.get("other_user_id")
                shared_conv_id = conversation.get("conversation_id")

                # Broadcast read receipt
                from app.api.v1.endpoints.websocket_v2 import broadcast_messages_read
                await broadcast_messages_read(
                    conversation_id=shared_conv_id,
                    message_ids=data_read.get("read_message_ids"),
                    read_by_user_id=user_id,
                    read_at=data_read.get("read_at"),
                    recipient_user_id=other_user_id
                )
                print(f"📖 Auto-marked {len(data_read.get('read_message_ids', []))} messages as read when fetching messages")
    except Exception as e:
        print(f"Auto mark as read error: {e}")

    # Format responses
    formatted_messages = []
    for msg in messages:
        formatted_msg = await format_message_response(msg, user_id, db)
        formatted_messages.append(formatted_msg)

    return GetMessagesResponse(
        total=len(formatted_messages),
        messages=formatted_messages,
        has_more=len(formatted_messages) == limit
    )


@router.delete("/messages/{message_id}", status_code=status.HTTP_200_OK)
async def delete_message(
    message_id: str,
    request: DeleteMessageRequest,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Delete a message

    **Delete types:**
    1. **delete_for_me**: Deletes message only for you (available for all messages)
    2. **delete_for_everyone**: Deletes message for all participants
       - Only available for your own messages
       - Only within 10 minutes of sending

    Requires authentication.
    """
    db = get_database()
    chat_service = ChatService(db)

    user_id = str(current_user["_id"])

    # Get conversation_id before deleting
    conversation_id = None
    try:
        # Find the message to get conversation_id
        conversation = await db.conversations.find_one(
            {"messages.message_id": message_id},
            {"conversation_id": 1}
        )
        if conversation:
            conversation_id = conversation.get("conversation_id")
    except Exception as e:
        print(f"Error getting conversation_id: {e}")

    success, message = await chat_service.delete_message(
        message_id, user_id, request.delete_type
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        )

    # Broadcast message deletion to WebSocket clients (only for delete_for_everyone)
    if request.delete_type == "delete_for_everyone" and conversation_id:
        try:
            await broadcast_message_deleted(conversation_id, message_id, user_id)
        except Exception as e:
            print(f"WebSocket broadcast error: {e}")

    return {
        "success": True,
        "message": message
    }


# REMOVED: Manual mark as read endpoint - now handled automatically
# Messages are automatically marked as read when:
# 1. User sends a message (they're viewing the conversation)
# 2. User receives a message via WebSocket (they're actively in the conversation)
# 3. User connects to the conversation WebSocket and sends mark_all_read event


@router.get("/conversations/{conversation_id}/search", response_model=GetMessagesResponse, status_code=status.HTTP_200_OK)
async def search_messages(
    conversation_id: str,
    query: str = Query(..., min_length=1),
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Search messages in a conversation by shared conversation_id

    **Parameters:**
    - `conversation_id`: Shared conversation_id (e.g., conv_xxx)
    - `query`: Search text (partial, case-insensitive matching)

    **Search Features:**
    - Partial text matching in message_text field
    - Case-insensitive search
    - Excludes deleted messages
    - Returns up to 50 matching messages
    - Sorted by newest first

    Requires authentication.
    """
    db = get_database()
    chat_service = ChatService(db)

    user_id = str(current_user["_id"])

    # Search messages using shared conversation_id (e.g., conv_xxx)
    messages = await chat_service.search_messages(conversation_id, user_id, query)

    # Format responses
    formatted_messages = []
    for msg in messages:
        formatted_msg = await format_message_response(msg, user_id, db)
        formatted_messages.append(formatted_msg)

    return GetMessagesResponse(
        total=len(formatted_messages),
        messages=formatted_messages,
        has_more=False
    )


async def format_message_response(
    message: Dict[str, Any],
    user_id: str,
    db
) -> MessageResponse:
    """Format message for response"""
    # Use cached sender info from message
    sender_name = message.get("sender_name", "Unknown")
    sender_photo_url = message.get("sender_photo_url")

    return MessageResponse(
        message_id=message.get("message_id", str(message.get("_id"))),
        conversation_id=message["conversation_id"],
        sender_id=message["sender_id"],
        sender_name=sender_name,
        sender_photo_url=sender_photo_url,
        message_type=message["message_type"],
        message_text=message.get("message_text"),
        attachments=message.get("attachments", []),
        reply_to=message.get("reply_to"),
        reactions=[],  # Simplified - no reactions in new model
        is_deleted_for_everyone=message.get("is_deleted", False),
        is_edited=message.get("is_edited", False),
        is_read=message.get("is_read", False),  # New field: read status
        edited_at=None,  # Simplified
        sent_at=message.get("created_at", datetime.utcnow()),
        delivered_at=None,  # Simplified
        read_at=message.get("read_at"),  # New field: when message was read
        is_sent_by_me=message["sender_id"] == user_id,
        is_deleted_for_me=message.get("is_deleted", False)
    )


# ==================== Blocking Endpoints ====================

@router.post("/users/block", status_code=status.HTTP_200_OK)
async def block_user(
    request: BlockUserRequest,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Block a user

    When you block a user:
    - You cannot send/receive messages from them
    - They cannot see your online status
    - Existing conversation is marked as blocked

    Requires authentication.
    """
    db = get_database()
    chat_service = ChatService(db)

    user_id = str(current_user["_id"])

    if user_id == request.user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot block yourself"
        )

    success, message = await chat_service.block_user(
        user_id, request.user_id, request.reason
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        )

    # Broadcast block update to user's conversation list
    # Find conversation between these users
    try:
        conversation = await db.conversations.find_one({
            "participants.user_id": {"$all": [ObjectId(user_id), ObjectId(request.user_id)]}
        })

        if conversation:
            await broadcast_conversation_updated(
                conversation_id=str(conversation["_id"]),
                participant_ids=[user_id],
                update_type="block",
                update_data={"is_blocked": True, "blocked_user_id": request.user_id}
            )
    except Exception as e:
        print(f"WebSocket broadcast error (block): {e}")

    return {
        "success": True,
        "message": message
    }


@router.post("/users/{user_id}/unblock", status_code=status.HTTP_200_OK)
async def unblock_user(
    user_id: str,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Unblock a user

    Removes the block and allows communication again.

    Requires authentication.
    """
    db = get_database()
    chat_service = ChatService(db)

    blocker_user_id = str(current_user["_id"])

    success, message = await chat_service.unblock_user(blocker_user_id, user_id)

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        )

    # Broadcast unblock update to user's conversation list
    try:
        conversation = await db.conversations.find_one({
            "participants.user_id": {"$all": [ObjectId(blocker_user_id), ObjectId(user_id)]}
        })

        if conversation:
            await broadcast_conversation_updated(
                conversation_id=str(conversation["_id"]),
                participant_ids=[blocker_user_id],
                update_type="unblock",
                update_data={"is_blocked": False, "unblocked_user_id": user_id}
            )
    except Exception as e:
        print(f"WebSocket broadcast error (unblock): {e}")

    return {
        "success": True,
        "message": message
    }


@router.get("/users/blocked", status_code=status.HTTP_200_OK)
async def get_blocked_users(
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Get list of blocked users

    Returns list of user IDs that you have blocked.

    Requires authentication.
    """
    db = get_database()
    chat_service = ChatService(db)

    user_id = str(current_user["_id"])

    blocked_user_ids = await chat_service.get_blocked_users(user_id)

    # Get user details
    blocked_users = []
    for blocked_id in blocked_user_ids:
        try:
            user = await db.users.find_one({"_id": ObjectId(blocked_id)})
        except Exception:
            user = None

        if user:
            blocked_users.append({
                "user_id": blocked_id,
                "name": user.get("name"),
                "username": user.get("username"),
                "profile_picture": user.get("profile_picture")
            })

    return {
        "total": len(blocked_users),
        "blocked_users": blocked_users
    }


@router.post("/conversations/{conversation_id}/unmatch", status_code=status.HTTP_200_OK)
async def unmatch_conversation(
    conversation_id: str,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Unmatch a conversation

    This endpoint:
    1. Deletes swipe data bidirectionally from swipes collection
       - Deletes swipe where user_id = current_user and matched_profile_user_id = other_user
       - Deletes swipe where user_id = other_user and matched_profile_user_id = current_user
    2. Sets is_unmatched = True in both conversation documents (bidirectional)

    After unmatching:
    - Users can swipe on each other again
    - Conversation is marked as unmatched
    - Chat history is preserved but conversation appears as unmatched

    Accepts shared conversation_id (e.g., conv_xxx) or document _id.

    Requires authentication.
    """
    db = get_database()
    chat_service = ChatService(db)

    user_id = str(current_user["_id"])

    success, message = await chat_service.unmatch_conversation(conversation_id, user_id)

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        )

    # Broadcast unmatch to both participants
    try:
        # Get conversation to find both participants
        conversation = await db.conversations.find_one({"_id": ObjectId(conversation_id)})

        if conversation:
            participant_ids = [str(p["user_id"]) for p in conversation.get("participants", [])]

            await broadcast_conversation_deleted(
                conversation_id=conversation_id,
                participant_ids=participant_ids,
                delete_type="unmatch"
            )
    except Exception as e:
        print(f"WebSocket broadcast error (unmatch): {e}")

    return {
        "success": True,
        "message": message
    }


# ==================== Media & Shared Content Endpoints ====================

@router.get("/conversations/{conversation_id}/media", status_code=status.HTTP_200_OK)
async def get_shared_media(
    conversation_id: str,
    media_type: str = Query("image", description="Type: image, video, audio, file"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Get shared media in a conversation

    **Parameters:**
    - `conversation_id`: Conversation ID (shared conversation_id like conv_xxx or document _id)
    - `media_type`: Type of media to retrieve

    Returns messages containing media files (images, videos, audio, documents).
    Used for the Media/Docs/Links tabs in chat profile screen.

    **Media types:**
    - image: Image files
    - video: Video files
    - audio: Audio files
    - file: Documents and other files

    Requires authentication.
    """
    db = get_database()
    chat_service = ChatService(db)

    user_id = str(current_user["_id"])

    # Get media messages
    messages = await chat_service.get_shared_media(
        conversation_id, user_id, media_type, skip, limit
    )

    # Format responses
    formatted_messages = []
    for msg in messages:
        formatted_msg = await format_message_response(msg, user_id, db)
        formatted_messages.append(formatted_msg)

    return {
        "total": len(formatted_messages),
        "media_type": media_type,
        "messages": formatted_messages,
        "has_more": len(formatted_messages) == limit
    }



