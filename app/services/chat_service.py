from motor.motor_asyncio import AsyncIOMotorDatabase
from bson import ObjectId
from datetime import datetime, timedelta
from typing import Optional, Tuple, Dict, Any, List
from fastapi import UploadFile

from app.models.conversation import ConversationModel, ConversationParticipant, BiDirectionalConversation
from app.models.message import MessageModel, MessageAttachment
from app.services.file_upload_service import FileUploadService


class ChatService:
    """Service for chat operations"""
    
    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db
        self.conversations_collection = db.conversations
        self.messages_collection = db.messages
        self.users_collection = db.users
        self.blocked_users_collection = db.blocked_users
        self.file_upload_service = FileUploadService()
    
    # ==================== Conversation Management ====================
    
    async def get_or_create_conversation(
        self,
        user_id: str,
        other_user_id: str
    ) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """
        Get existing bi-directional conversation or create new one between two users

        RACE CONDITION SAFE: Uses atomic operations to prevent duplicate conversations
        when both users start conversation at the same time.

        Creates TWO conversation documents:
        1. user_id -> other_user_id
        2. other_user_id -> user_id

        Args:
            user_id: Current user ID
            other_user_id: Other user ID

        Returns:
            Tuple of (success, message, conversation_data for current user)
        """
        try:
            # STEP 1: Check if conversation already exists for current user
            existing_conv = await self.conversations_collection.find_one({
                "user_id": user_id,
                "other_user_id": other_user_id
            })

            if existing_conv:
                existing_conv["_id"] = str(existing_conv["_id"])
                existing_conv["_is_new"] = False  # Mark as existing conversation
                return True, "Conversation found", existing_conv

            # STEP 2: Generate a deterministic shared conversation_id based on sorted user IDs
            # This ensures both users generate the SAME conversation_id
            sorted_ids = sorted([user_id, other_user_id])
            conversation_id = f"conv_{sorted_ids[0]}_{sorted_ids[1]}"

            # STEP 3: Get both users' info IN PARALLEL with PROJECTION (faster)
            # Only fetch fields we actually need
            projection = {
                "name": 1,
                "username": 1,
                "profile_picture": 1,
                "is_online": 1,
                "last_seen": 1,
                "is_verified": 1,  # Deprecated field
                "verified_status": 1  # New verification status field
            }

            # Fetch both users in parallel
            import asyncio
            current_user, other_user = await asyncio.gather(
                self.users_collection.find_one({"_id": ObjectId(user_id)}, projection),
                self.users_collection.find_one({"_id": ObjectId(other_user_id)}, projection)
            )

            if not current_user or not other_user:
                return False, "User not found", None

            # STEP 4: Create conversation documents
            conv_for_user = BiDirectionalConversation(
                conversation_id=conversation_id,
                user_id=user_id,
                other_user_id=other_user_id,
                other_user_name=other_user.get("name"),
                other_user_username=other_user.get("username"),
                other_user_photo_url=other_user.get("profile_picture"),
                other_user_is_online=other_user.get("is_online", False),
                other_user_last_seen=other_user.get("last_seen"),
                other_user_is_verified=other_user.get("is_verified", False),  # Deprecated
                other_user_verified_status=other_user.get("verified_status", "unverified")  # New field
            )

            conv_for_other = BiDirectionalConversation(
                conversation_id=conversation_id,
                user_id=other_user_id,
                other_user_id=user_id,
                other_user_name=current_user.get("name"),
                other_user_username=current_user.get("username"),
                other_user_photo_url=current_user.get("profile_picture"),
                other_user_is_online=current_user.get("is_online", False),
                other_user_last_seen=current_user.get("last_seen"),
                other_user_is_verified=current_user.get("is_verified", False),  # Deprecated
                other_user_verified_status=current_user.get("verified_status", "unverified")  # New field
            )

            conv_user_dict = conv_for_user.model_dump(by_alias=True, exclude={"id"})
            conv_other_dict = conv_for_other.model_dump(by_alias=True, exclude={"id"})

            # STEP 5: Use update_one with upsert=True for atomic insert
            # This prevents race condition - only ONE request will insert, others will find existing
            # OPTIMIZED: Run both upserts in parallel
            try:
                import asyncio

                # Run both upserts in parallel (faster)
                result_user, result_other = await asyncio.gather(
                    self.conversations_collection.update_one(
                        {
                            "user_id": user_id,
                            "other_user_id": other_user_id
                        },
                        {"$setOnInsert": conv_user_dict},
                        upsert=True
                    ),
                    self.conversations_collection.update_one(
                        {
                            "user_id": other_user_id,
                            "other_user_id": user_id
                        },
                        {"$setOnInsert": conv_other_dict},
                        upsert=True
                    )
                )

                # Check if we created a new conversation or found existing
                is_new = result_user.upserted_id is not None

                # OPTIMIZED: Return the document directly instead of re-fetching
                if is_new:
                    # New conversation - return the data we just created
                    final_conv = conv_user_dict.copy()
                    final_conv["_id"] = str(result_user.upserted_id)
                    final_conv["_is_new"] = True
                    return True, "Conversation created", final_conv
                else:
                    # Existing conversation - need to fetch it
                    final_conv = await self.conversations_collection.find_one({
                        "user_id": user_id,
                        "other_user_id": other_user_id
                    })

                    if final_conv:
                        final_conv["_id"] = str(final_conv["_id"])
                        final_conv["_is_new"] = False
                        return True, "Conversation found", final_conv
                    else:
                        return False, "Failed to create conversation", None

            except Exception as insert_error:
                # If insert fails due to duplicate key, fetch existing conversation
                print(f"Insert error (likely duplicate): {insert_error}")
                existing = await self.conversations_collection.find_one({
                    "user_id": user_id,
                    "other_user_id": other_user_id
                })

                if existing:
                    existing["_id"] = str(existing["_id"])
                    existing["_is_new"] = False
                    return True, "Conversation found", existing
                else:
                    raise insert_error

        except Exception as e:
            print(f"Error in get_or_create_conversation: {str(e)}")
            import traceback
            traceback.print_exc()
            return False, f"Error: {str(e)}", None
    
    async def get_user_conversations(
        self,
        user_id: str,
        limit: int = 50,
        exclude_conversation_ids: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """
        Get all bi-directional conversations for a user with cache-based pagination

        Sorted by:
        1. Pinned conversations first (is_pinned=True)
        2. Then by latest message time (last_message_at)

        Args:
            user_id: User ID
            limit: Maximum number of conversations to return
            exclude_conversation_ids: List of conversation_ids to exclude (for cache-based pagination)

        Returns:
            List of conversation documents
        """
        try:
            # Get all conversations (we'll sort in Python for complex sorting)
            cursor = self.conversations_collection.find({
                "user_id": user_id,
                "is_unmatched": {"$ne": True}  # Exclude unmatched conversations
            })

            conversations = await cursor.to_list(length=None)

            # Filter out excluded conversations (for pagination)
            if exclude_conversation_ids:
                conversations = [
                    conv for conv in conversations
                    if conv.get("conversation_id") not in exclude_conversation_ids
                ]

            # Check and update expired mutes
            now = datetime.utcnow()
            for conv in conversations:
                # Auto-unmute if muted_until has passed
                if conv.get("is_muted") and conv.get("muted_until"):
                    if conv["muted_until"] < now:
                        # Update in database
                        await self.conversations_collection.update_one(
                            {"_id": conv["_id"]},
                            {"$set": {"is_muted": False, "muted_until": None}}
                        )
                        # Update in memory
                        conv["is_muted"] = False
                        conv["muted_until"] = None

            # Sort: pinned first (True before False), then by last_message_at (newest first)
            conversations.sort(
                key=lambda x: (
                    not x.get("is_pinned", False),  # False (0) comes before True (1), so we negate
                    -(x.get("last_message_at") or datetime.min).timestamp()  # Negative for descending
                )
            )

            # Apply limit (no skip, cache handles pagination)
            conversations = conversations[:limit]

            # Convert ObjectId to string
            for conv in conversations:
                conv["_id"] = str(conv["_id"])

            return conversations

        except Exception as e:
            print(f"Error getting user conversations: {str(e)}")
            return []
    
    async def get_conversation_by_id(
        self,
        conversation_id: str,
        user_id: str
    ) -> Optional[Dict[str, Any]]:
        """
        Get bi-directional conversation by ID (with permission check)

        Args:
            conversation_id: Conversation ID (document _id)
            user_id: User ID (for permission check)

        Returns:
            Conversation document or None
        """
        try:
            conversation = await self.conversations_collection.find_one({
                "_id": ObjectId(conversation_id),
                "user_id": user_id
            })

            if conversation:
                conversation["_id"] = str(conversation["_id"])

            return conversation

        except Exception as e:
            print(f"Error getting conversation: {str(e)}")
            return None

    async def get_conversation_by_shared_id(
        self,
        shared_conversation_id: str,
        user_id: str
    ) -> Optional[Dict[str, Any]]:
        """
        Get bi-directional conversation by shared conversation_id

        Args:
            shared_conversation_id: Shared conversation_id (e.g., conv_xxx)
            user_id: User ID (for permission check)

        Returns:
            Conversation document or None
        """
        try:
            conversation = await self.conversations_collection.find_one({
                "conversation_id": shared_conversation_id,
                "user_id": user_id
            })

            if conversation:
                conversation["_id"] = str(conversation["_id"])

            return conversation

        except Exception as e:
            print(f"Error getting conversation by shared ID: {str(e)}")
            return None
    
    async def clear_chat(
        self,
        conversation_id: str,
        user_id: str
    ) -> Tuple[bool, str]:
        """
        Clear chat history for a user (soft delete all messages by setting is_deleted=True)

        Args:
            conversation_id: Conversation ID (shared conversation_id like conv_xxx or document _id)
            user_id: User ID

        Returns:
            Tuple of (success, message)
        """
        try:
            # Get conversation - try shared conversation_id first, then document _id
            conversation = None
            if conversation_id.startswith("conv_"):
                conversation = await self.get_conversation_by_shared_id(conversation_id, user_id)
            else:
                conversation = await self.get_conversation_by_id(conversation_id, user_id)

            if not conversation:
                return False, "Conversation not found"

            # Get the document _id for update
            doc_id = conversation.get("_id")
            if isinstance(doc_id, str):
                doc_id = ObjectId(doc_id)

            # Soft delete all messages by setting is_deleted=True for all messages in the array
            result = await self.conversations_collection.update_one(
                {
                    "_id": doc_id,
                    "user_id": user_id
                },
                {
                    "$set": {
                        "messages.$[].is_deleted": True,
                        "cleared_at": datetime.utcnow(),
                        "unread_count": 0,
                        "updated_at": datetime.utcnow()
                    }
                }
            )

            if result.modified_count > 0:
                return True, "Chat cleared successfully (all messages soft deleted)"
            else:
                return False, "Conversation not found or no changes made"

        except Exception as e:
            print(f"Error clearing chat: {str(e)}")
            return False, f"Error: {str(e)}"
    
    async def mute_conversation(
        self,
        conversation_id: str,
        user_id: str,
        duration: str
    ) -> Tuple[bool, str]:
        """
        Mute conversation notifications with duration

        Args:
            conversation_id: Conversation ID (shared conversation_id like conv_xxx or document _id)
            user_id: User ID
            duration: Mute duration - '8_hours', '1_week', 'always'

        Returns:
            Tuple of (success, message)
        """
        try:
            # Get conversation - try shared conversation_id first, then document _id
            conversation = None
            if conversation_id.startswith("conv_"):
                conversation = await self.get_conversation_by_shared_id(conversation_id, user_id)
            else:
                conversation = await self.get_conversation_by_id(conversation_id, user_id)

            if not conversation:
                return False, "Conversation not found"

            # Get the document _id for update
            doc_id = conversation.get("_id")
            if isinstance(doc_id, str):
                doc_id = ObjectId(doc_id)

            # Calculate muted_until based on duration
            now = datetime.utcnow()
            muted_until = None

            if duration == "8_hours":
                from datetime import timedelta
                muted_until = now + timedelta(hours=8)
            elif duration == "1_week":
                from datetime import timedelta
                muted_until = now + timedelta(weeks=1)
            elif duration == "always":
                muted_until = None  # None means always muted (no expiration)
            else:
                return False, "Invalid duration"

            # Update conversation
            result = await self.conversations_collection.update_one(
                {
                    "_id": doc_id,
                    "user_id": user_id
                },
                {
                    "$set": {
                        "is_muted": True,
                        "muted_until": muted_until,
                        "updated_at": now
                    }
                }
            )

            if result.modified_count > 0:
                if duration == "always":
                    return True, "Conversation muted permanently"
                elif duration == "8_hours":
                    return True, "Conversation muted for 8 hours"
                elif duration == "1_week":
                    return True, "Conversation muted for 1 week"
            else:
                return False, "Conversation not found or no changes made"

        except Exception as e:
            print(f"Error muting conversation: {str(e)}")
            return False, f"Error: {str(e)}"

    async def unmute_conversation(
        self,
        conversation_id: str,
        user_id: str
    ) -> Tuple[bool, str]:
        """
        Unmute conversation notifications

        Args:
            conversation_id: Conversation ID (shared conversation_id like conv_xxx or document _id)
            user_id: User ID

        Returns:
            Tuple of (success, message)
        """
        try:
            # Get conversation - try shared conversation_id first, then document _id
            conversation = None
            if conversation_id.startswith("conv_"):
                conversation = await self.get_conversation_by_shared_id(conversation_id, user_id)
            else:
                conversation = await self.get_conversation_by_id(conversation_id, user_id)

            if not conversation:
                return False, "Conversation not found"

            # Get the document _id for update
            doc_id = conversation.get("_id")
            if isinstance(doc_id, str):
                doc_id = ObjectId(doc_id)

            # Update conversation
            result = await self.conversations_collection.update_one(
                {
                    "_id": doc_id,
                    "user_id": user_id
                },
                {
                    "$set": {
                        "is_muted": False,
                        "muted_until": None,
                        "updated_at": datetime.utcnow()
                    }
                }
            )

            if result.modified_count > 0:
                return True, "Conversation unmuted successfully"
            else:
                return False, "Conversation not found or no changes made"

        except Exception as e:
            print(f"Error unmuting conversation: {str(e)}")
            return False, f"Error: {str(e)}"

    async def update_disappearing_messages(
        self,
        conversation_id: str,
        user_id: str,
        duration: str
    ) -> Tuple[bool, str]:
        """
        Update disappearing messages duration for a conversation

        Args:
            conversation_id: Conversation ID (shared conversation_id like conv_xxx or document _id)
            user_id: User ID
            duration: Duration ('off', '24_hours', '7_days', '30_days', '90_days')

        Returns:
            Tuple of (success, message)
        """
        try:
            # Get conversation - try shared conversation_id first, then document _id
            conversation = None
            if conversation_id.startswith("conv_"):
                conversation = await self.get_conversation_by_shared_id(conversation_id, user_id)
            else:
                conversation = await self.get_conversation_by_id(conversation_id, user_id)

            if not conversation:
                return False, "Conversation not found"

            # Get the document _id for update
            doc_id = conversation.get("_id")
            if isinstance(doc_id, str):
                doc_id = ObjectId(doc_id)

            # Update conversation with new duration
            result = await self.conversations_collection.update_one(
                {
                    "_id": doc_id,
                    "user_id": user_id
                },
                {
                    "$set": {
                        "disappearing_messages_duration": duration,
                        "updated_at": datetime.utcnow()
                    }
                }
            )

            if result.modified_count > 0:
                # If duration is not 'off', trigger cleanup of old messages
                if duration != 'off':
                    await self.cleanup_disappeared_messages(conversation_id, user_id, duration)

                return True, f"Disappearing messages updated to {duration}"
            else:
                return False, "Conversation not found or no changes made"

        except Exception as e:
            print(f"Error updating disappearing messages: {str(e)}")
            return False, f"Error: {str(e)}"

    async def pin_conversation(
        self,
        conversation_id: str,
        user_id: str,
        is_pinned: bool
    ) -> Tuple[bool, str]:
        """
        Pin or unpin conversation

        Args:
            conversation_id: Conversation ID (shared conversation_id like conv_xxx or document _id)
            user_id: User ID
            is_pinned: Whether to pin or unpin

        Returns:
            Tuple of (success, message)
        """
        try:
            # Get conversation - try shared conversation_id first, then document _id
            conversation = None
            if conversation_id.startswith("conv_"):
                conversation = await self.get_conversation_by_shared_id(conversation_id, user_id)
            else:
                conversation = await self.get_conversation_by_id(conversation_id, user_id)

            if not conversation:
                return False, "Conversation not found"

            # Get the document _id for update
            doc_id = conversation.get("_id")
            if isinstance(doc_id, str):
                doc_id = ObjectId(doc_id)

            # Update conversation
            result = await self.conversations_collection.update_one(
                {
                    "_id": doc_id,
                    "user_id": user_id
                },
                {
                    "$set": {
                        "is_pinned": is_pinned,
                        "updated_at": datetime.utcnow()
                    }
                }
            )

            if result.modified_count > 0:
                action = "pinned" if is_pinned else "unpinned"
                return True, f"Conversation {action} successfully"
            else:
                return False, "Conversation not found or no changes made"

        except Exception as e:
            print(f"Error pinning conversation: {str(e)}")
            return False, f"Error: {str(e)}"

    async def update_favorite_status(
        self,
        conversation_id: str,
        user_id: str,
        is_favorite: bool
    ) -> Tuple[bool, str]:
        """
        Add or remove conversation from favorites

        Args:
            conversation_id: Conversation ID (shared conversation_id like conv_xxx or document _id)
            user_id: User ID
            is_favorite: Whether to add to favorites (True) or remove (False)

        Returns:
            Tuple of (success, message)
        """
        try:
            # Get conversation - try shared conversation_id first, then document _id
            conversation = None
            if conversation_id.startswith("conv_"):
                conversation = await self.get_conversation_by_shared_id(conversation_id, user_id)
            else:
                conversation = await self.get_conversation_by_id(conversation_id, user_id)

            if not conversation:
                return False, "Conversation not found"

            # Get the document _id for update
            doc_id = conversation.get("_id")
            if isinstance(doc_id, str):
                doc_id = ObjectId(doc_id)

            # Update conversation
            result = await self.conversations_collection.update_one(
                {
                    "_id": doc_id,
                    "user_id": user_id
                },
                {
                    "$set": {
                        "is_favorite": is_favorite,
                        "updated_at": datetime.utcnow()
                    }
                }
            )

            if result.modified_count > 0:
                action = "added to favorites" if is_favorite else "removed from favorites"
                return True, f"Conversation {action} successfully"
            else:
                return False, "Conversation not found or no changes made"

        except Exception as e:
            print(f"Error updating favorite status: {str(e)}")
            return False, f"Error: {str(e)}"

    async def update_unread_count(
        self,
        conversation_id: str,
        user_id: str,
        increment: int = 1
    ) -> bool:
        """
        Update unread message count for a user in bi-directional conversation

        Args:
            conversation_id: Shared conversation_id (e.g., conv_xxx)
            user_id: User ID
            increment: Amount to increment (can be negative to decrement)

        Returns:
            Success status
        """
        try:
            await self.conversations_collection.update_one(
                {
                    "conversation_id": conversation_id,
                    "user_id": user_id
                },
                {
                    "$inc": {"unread_count": increment},
                    "$set": {"updated_at": datetime.utcnow()}
                }
            )
            return True
        except Exception as e:
            print(f"Error updating unread count: {str(e)}")
            return False
    
    async def mark_messages_as_read(
        self,
        conversation_id: str,
        user_id: str,
        last_message_id: Optional[str] = None
    ) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """
        Mark all unread messages as read for the current user
        Updates is_read field for each message sent by the other user

        Args:
            conversation_id: Conversation ID (document _id or shared conversation_id)
            user_id: User ID (reader)
            last_message_id: Optional - ID of last message read (for backward compatibility)

        Returns:
            Tuple of (success, message, data_dict with unread_count and message_ids)
        """
        try:
            now = datetime.utcnow()

            # Get conversation - try shared conversation_id first, then document _id
            conversation = None
            if conversation_id.startswith("conv_"):
                conversation = await self.get_conversation_by_shared_id(conversation_id, user_id)
            else:
                conversation = await self.get_conversation_by_id(conversation_id, user_id)

            if not conversation:
                return False, "Conversation not found", None

            shared_conv_id = conversation.get("conversation_id")
            other_user_id = conversation.get("other_user_id")

            # Mark all unread messages (sent by other user) as read in BOTH conversation documents
            # This updates the is_read field for messages in the messages array
            result = await self.conversations_collection.update_many(
                {
                    "conversation_id": shared_conv_id,
                    "messages": {
                        "$elemMatch": {
                            "sender_id": other_user_id,
                            "is_read": False
                        }
                    }
                },
                {
                    "$set": {
                        "messages.$[elem].is_read": True,
                        "messages.$[elem].read_at": now
                    }
                },
                array_filters=[
                    {
                        "elem.sender_id": other_user_id,
                        "elem.is_read": False
                    }
                ]
            )

            # Get the message IDs that were marked as read
            updated_conv = await self.conversations_collection.find_one({
                "conversation_id": shared_conv_id,
                "user_id": user_id
            })

            read_message_ids = []
            if updated_conv:
                for msg in updated_conv.get("messages", []):
                    if msg.get("sender_id") == other_user_id and msg.get("is_read"):
                        read_message_ids.append(msg.get("message_id"))

            # Reset unread count for this user's conversation document
            await self.conversations_collection.update_one(
                {
                    "conversation_id": shared_conv_id,
                    "user_id": user_id
                },
                {
                    "$set": {
                        "unread_count": 0,
                        "last_read_message_id": last_message_id or (read_message_ids[-1] if read_message_ids else None),
                        "last_read_at": now,
                        "updated_at": now
                    }
                }
            )

            return True, "Messages marked as read", {
                "unread_count": 0,
                "read_message_ids": read_message_ids,
                "read_at": now.isoformat()
            }

        except Exception as e:
            print(f"Error marking messages as read: {str(e)}")
            import traceback
            traceback.print_exc()
            return False, f"Error: {str(e)}", None

    # ==================== Message Management ====================

    async def send_message(
        self,
        conversation_id: str,
        sender_id: str,
        message_type: str,
        message_text: Optional[str] = None,
        attachments: Optional[List[Dict[str, Any]]] = None,
        reply_message_id: Optional[str] = None,
        edited_message_id: Optional[str] = None
    ) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """
        Send or edit a message in a bi-directional conversation
        Messages are stored in the conversation's messages array

        Args:
            conversation_id: Conversation ID (shared conv_xxx or document _id)
            sender_id: Sender user ID
            message_type: Type of message (text, file, text+file)
            message_text: Text content
            attachments: File attachments
            reply_message_id: Message ID to reply to (will fetch full message data)
            edited_message_id: If provided, edits existing message instead of creating new

        Returns:
            Tuple of (success, message, message_data)
        """
        try:
            # OPTIMIZED: Run all initial queries in parallel
            import asyncio

            # Prepare conversation query
            if conversation_id.startswith("conv_"):
                conv_task = self.get_conversation_by_shared_id(conversation_id, sender_id)
            else:
                conv_task = self.get_conversation_by_id(conversation_id, sender_id)

            # Prepare sender info query
            sender_task = self.db.users.find_one(
                {"_id": ObjectId(sender_id)},
                {"name": 1, "profile_picture": 1}  # Only fetch these fields
            )

            # Execute both queries in parallel
            conversation, sender = await asyncio.gather(conv_task, sender_task)

            if not conversation:
                return False, "Conversation not found", None

            if not sender:
                return False, "Sender not found", None

            # Get shared conversation_id and recipient
            shared_conv_id = conversation.get("conversation_id")
            recipient_id = conversation.get("other_user_id")

            # Check if sender is blocked (quick check)
            is_blocked = await self.is_user_blocked(sender_id, recipient_id)
            if is_blocked:
                return False, "Cannot send message to blocked user", None

            sender_name = sender.get("name", "Unknown")
            sender_photo_url = sender.get("profile_picture")

            # If editing message
            if edited_message_id:
                # Update existing message in BOTH conversation documents
                now = datetime.utcnow()

                result = await self.conversations_collection.update_many(
                    {
                        "conversation_id": shared_conv_id,
                        "messages.message_id": edited_message_id
                    },
                    {
                        "$set": {
                            "messages.$[elem].message_text": message_text,
                            "messages.$[elem].attachments": attachments or [],
                            "messages.$[elem].is_edited": True,
                            "messages.$[elem].updated_at": now
                        }
                    },
                    array_filters=[{"elem.message_id": edited_message_id}]
                )

                if result.modified_count == 0:
                    return False, "Message not found or no changes made", None

                # Get updated message
                updated_conv = await self.conversations_collection.find_one({
                    "conversation_id": shared_conv_id,
                    "messages.message_id": edited_message_id
                })

                message_obj = None
                if updated_conv:
                    for msg in updated_conv.get("messages", []):
                        if msg.get("message_id") == edited_message_id:
                            message_obj = msg
                            # Add conversation_id to message object for response
                            message_obj["conversation_id"] = shared_conv_id
                            break

                return True, "Message edited successfully", message_obj

            # Generate unique message_id for new message
            message_id = f"msg_{str(ObjectId())}"

            # Fetch full reply message data if reply_message_id is provided
            reply_to_data = None
            if reply_message_id:
                # Find the message in the conversation's messages array
                conv_with_reply = await self.conversations_collection.find_one({
                    "conversation_id": shared_conv_id,
                    "messages.message_id": reply_message_id
                })

                if conv_with_reply:
                    # Find the specific message in the messages array
                    for msg in conv_with_reply.get("messages", []):
                        if msg.get("message_id") == reply_message_id:
                            # Store full message data in reply_to
                            reply_to_data = {
                                "message_id": msg.get("message_id"),
                                "sender_id": msg.get("sender_id"),
                                "sender_name": msg.get("sender_name"),
                                "sender_photo_url": msg.get("sender_photo_url"),
                                "message_type": msg.get("message_type"),
                                "message_text": msg.get("message_text"),
                                "attachments": msg.get("attachments", []),
                                "created_at": msg.get("created_at")
                            }
                            break

            # Create message object
            now = datetime.utcnow()
            message_obj = {
                "message_id": message_id,
                "conversation_id": shared_conv_id,
                "sender_id": sender_id,
                "sender_name": sender_name,
                "sender_photo_url": sender_photo_url,
                "message_type": message_type,
                "message_text": message_text,
                "attachments": attachments or [],
                "reply_to": reply_to_data,
                "is_deleted": False,
                "is_edited": False,
                "is_read": False,  # New field: message starts as unread
                "read_at": None,   # New field: timestamp when message was read
                "created_at": now,
                "updated_at": now
            }

            # OPTIMIZED: Update BOTH conversation documents in a single operation
            # Combine message insert + metadata update + unread count increment
            last_msg_preview = message_text[:100] if message_text else f"[{message_type}]"

            # Update sender's conversation (no unread count change)
            # Update recipient's conversation (increment unread count)
            import asyncio

            sender_update, recipient_update = await asyncio.gather(
                self.conversations_collection.update_one(
                    {
                        "conversation_id": shared_conv_id,
                        "user_id": sender_id
                    },
                    {
                        "$push": {"messages": message_obj},
                        "$set": {
                            "last_message_text": last_msg_preview,
                            "last_message_type": message_type,
                            "last_message_sender_id": sender_id,
                            "last_message_at": now,
                            "updated_at": now
                        }
                    }
                ),
                self.conversations_collection.update_one(
                    {
                        "conversation_id": shared_conv_id,
                        "user_id": recipient_id
                    },
                    {
                        "$push": {"messages": message_obj},
                        "$inc": {"unread_count": 1},  # Increment unread count atomically
                        "$set": {
                            "last_message_text": last_msg_preview,
                            "last_message_type": message_type,
                            "last_message_sender_id": sender_id,
                            "last_message_at": now,
                            "updated_at": now
                        }
                    }
                )
            )

            if sender_update.modified_count == 0 and recipient_update.modified_count == 0:
                return False, "Failed to send message", None

            return True, "Message sent successfully", message_obj

        except Exception as e:
            print(f"Error sending message: {str(e)}")
            return False, f"Error: {str(e)}", None

    async def upload_message_attachment(
        self,
        file: UploadFile,
        user_id: str
    ) -> Tuple[bool, str, Optional[MessageAttachment]]:
        """
        Upload file attachment for message

        Args:
            file: File to upload
            user_id: User ID

        Returns:
            Tuple of (success, message, attachment_data)
        """
        try:
            # Upload to S3
            success, message, public_url = await self.file_upload_service.upload_file(
                file=file,
                folder="chat_attachments",
                user_id=user_id
            )

            if not success:
                return False, message, None

            # Get file info
            file_content = await file.read()
            file_size = len(file_content)
            await file.seek(0)

            # Create attachment object
            attachment = MessageAttachment(
                file_url=public_url,
                file_name=file.filename,
                file_type=file.content_type,
                file_size=file_size
            )

            return True, "File uploaded successfully", attachment

        except Exception as e:
            print(f"Error uploading attachment: {str(e)}")
            return False, f"Error: {str(e)}", None

    async def get_messages(
        self,
        conversation_id: str,
        user_id: str,
        skip: int = 0,
        limit: int = 50,
        before_message_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Get messages from conversation's messages array
        Adds is_user and conversation_id fields to each message

        Args:
            conversation_id: Conversation ID (shared conversation_id like conv_xxx or document _id)
            user_id: User ID (for permission check)
            skip: Number of messages to skip
            limit: Maximum number of messages to return
            before_message_id: Get messages before this message ID

        Returns:
            List of message objects with is_user and conversation_id fields
        """
        try:
            # Get conversation - try shared conversation_id first, then document _id
            conversation = None
            if conversation_id.startswith("conv_"):
                conversation = await self.get_conversation_by_shared_id(conversation_id, user_id)
            else:
                conversation = await self.get_conversation_by_id(conversation_id, user_id)

            if not conversation:
                return []

            # Get shared conversation_id from the conversation document
            shared_conv_id = conversation.get("conversation_id")

            # Get document _id for cleanup operations
            doc_id = conversation.get("_id")

            # Check if disappearing messages is enabled and cleanup old messages
            disappearing_duration = conversation.get("disappearing_messages_duration", "off")
            if disappearing_duration != "off":
                await self.cleanup_disappeared_messages(doc_id, user_id, disappearing_duration)
                # Refresh conversation to get updated messages
                if conversation_id.startswith("conv_"):
                    conversation = await self.get_conversation_by_shared_id(conversation_id, user_id)
                else:
                    conversation = await self.get_conversation_by_id(conversation_id, user_id)
                if not conversation:
                    return []

            # Get messages array from conversation
            messages = conversation.get("messages", [])
            cleared_at = conversation.get("cleared_at")

            # Filter non-deleted messages
            filtered_messages = [msg for msg in messages if not msg.get("is_deleted", False)]

            # Filter by cleared_at
            if cleared_at:
                filtered_messages = [
                    msg for msg in filtered_messages
                    if msg.get("created_at") and msg["created_at"] > cleared_at
                ]

            # Filter by before_message_id
            if before_message_id:
                before_index = None
                for i, msg in enumerate(filtered_messages):
                    if msg.get("message_id") == before_message_id:
                        before_index = i
                        break
                if before_index is not None:
                    filtered_messages = filtered_messages[:before_index]

            # Sort by created_at (newest first)
            filtered_messages.sort(key=lambda x: x.get("created_at", datetime.min), reverse=True)

            # Apply pagination
            paginated_messages = filtered_messages[skip:skip + limit]

            # Add is_user and conversation_id fields to each message
            for msg in paginated_messages:
                msg["is_user"] = msg.get("sender_id") == user_id
                msg["conversation_id"] = shared_conv_id

            return paginated_messages

        except Exception as e:
            print(f"Error getting messages: {str(e)}")
            return []



    async def delete_message(
        self,
        message_id: str,
        user_id: str,
        delete_type: str
    ) -> Tuple[bool, str]:
        """
        Soft delete a message from conversation's messages array

        Delete Types:
        1. delete_for_everyone: Sets is_deleted=True in BOTH conversation documents (bidirectional)
           - Only sender can delete for everyone
           - Only within 10 minutes of sending
           - Message content is preserved (soft delete)

        2. delete_for_me: Sets is_deleted=True ONLY in current user's conversation document
           - Available for all messages
           - Message content is preserved (soft delete)
           - Other user can still see the message

        Args:
            message_id: Message ID
            user_id: User ID
            delete_type: 'delete_for_me' or 'delete_for_everyone'

        Returns:
            Tuple of (success, message)
        """
        try:
            # Find conversation containing this message for current user
            conversation = await self.conversations_collection.find_one({
                "user_id": user_id,
                "messages.message_id": message_id
            })

            if not conversation:
                return False, "Message not found"

            # Find the message in the messages array
            message = None
            for msg in conversation.get("messages", []):
                if msg.get("message_id") == message_id:
                    message = msg
                    break

            if not message:
                return False, "Message not found"

            shared_conv_id = conversation.get("conversation_id")

            if delete_type == "delete_for_everyone":
                # Only sender can delete for everyone
                if message["sender_id"] != user_id:
                    return False, "You can only delete your own messages for everyone"

                # Check 10-minute time limit
                created_at = message["created_at"]
                time_diff = datetime.utcnow() - created_at
                if time_diff > timedelta(minutes=10):
                    return False, "Cannot delete message for everyone after 10 minutes"

                # Soft delete for everyone in BOTH conversation documents (bidirectional)
                # Only set is_deleted=True, keep message_text and attachments
                result = await self.conversations_collection.update_many(
                    {
                        "conversation_id": shared_conv_id,
                        "messages.message_id": message_id
                    },
                    {
                        "$set": {
                            "messages.$[elem].is_deleted": True,
                            "messages.$[elem].updated_at": datetime.utcnow()
                        }
                    },
                    array_filters=[{"elem.message_id": message_id}]
                )

                if result.modified_count > 0:
                    return True, "Message deleted for everyone"
                else:
                    return False, "Failed to delete message"

            elif delete_type == "delete_for_me":
                # Soft delete ONLY in current user's conversation document (single-sided)
                # Only set is_deleted=True, keep message_text and attachments
                result = await self.conversations_collection.update_one(
                    {
                        "user_id": user_id,
                        "conversation_id": shared_conv_id,
                        "messages.message_id": message_id
                    },
                    {
                        "$set": {
                            "messages.$[elem].is_deleted": True,
                            "messages.$[elem].updated_at": datetime.utcnow()
                        }
                    },
                    array_filters=[{"elem.message_id": message_id}]
                )

                if result.modified_count > 0:
                    return True, "Message deleted for you"
                else:
                    return False, "Failed to delete message"

            else:
                return False, "Invalid delete type"

        except Exception as e:
            print(f"Error deleting message: {str(e)}")
            return False, f"Error: {str(e)}"



    async def search_messages(
        self,
        conversation_id: str,
        user_id: str,
        query: str
    ) -> List[Dict[str, Any]]:
        """
        Search messages in conversation's messages array using shared conversation_id

        Args:
            conversation_id: Shared conversation_id (e.g., conv_xxx)
            user_id: User ID (for permission check)
            query: Search query

        Returns:
            List of matching messages with is_user and conversation_id fields
        """
        try:
            # Get conversation by shared conversation_id (e.g., conv_xxx)
            conversation = await self.get_conversation_by_shared_id(conversation_id, user_id)
            if not conversation:
                return []

            # Get shared conversation_id from the conversation document
            shared_conv_id = conversation.get("conversation_id")

            # Get messages array
            messages = conversation.get("messages", [])

            # Filter and search
            matching_messages = []
            for msg in messages:
                if msg.get("is_deleted", False):
                    continue

                message_text = msg.get("message_text", "")
                if message_text and query.lower() in message_text.lower():
                    # Add is_user and conversation_id fields
                    msg["is_user"] = msg.get("sender_id") == user_id
                    msg["conversation_id"] = shared_conv_id
                    matching_messages.append(msg)

            # Sort by created_at (newest first)
            matching_messages.sort(key=lambda x: x.get("created_at", datetime.min), reverse=True)

            # Limit to 50 results
            return matching_messages[:50]

        except Exception as e:
            print(f"Error searching messages: {str(e)}")
            return []

    # ==================== Blocking ====================

    async def block_user(
        self,
        blocker_user_id: str,
        blocked_user_id: str,
        reason: Optional[str] = None
    ) -> Tuple[bool, str]:
        """
        Block a user (soft block - sets is_blocked=True in both bidirectional conversations)

        For blocker's conversation: is_blocked=True, blocked_by_me=True
        For blocked user's conversation: is_blocked=True, blocked_by_me=False (unchanged)

        Args:
            blocker_user_id: User who is blocking
            blocked_user_id: User being blocked
            reason: Reason for blocking

        Returns:
            Tuple of (success, message)
        """
        try:
            # Check if already blocked
            existing = await self.blocked_users_collection.find_one({
                "blocker_user_id": blocker_user_id,
                "blocked_user_id": blocked_user_id
            })

            if existing:
                return False, "User already blocked"

            # Create block record
            block_doc = {
                "blocker_user_id": blocker_user_id,
                "blocked_user_id": blocked_user_id,
                "blocked_at": datetime.utcnow(),
                "reason": reason
            }

            await self.blocked_users_collection.insert_one(block_doc)

            # Find the shared conversation_id between these two users
            blocker_conversation = await self.conversations_collection.find_one({
                "user_id": blocker_user_id,
                "other_user_id": blocked_user_id
            })

            shared_conv_id = None
            if blocker_conversation:
                shared_conv_id = blocker_conversation.get("conversation_id")

                # Update blocker's conversation: is_blocked=True, blocked_by_me=True
                await self.conversations_collection.update_one(
                    {
                        "user_id": blocker_user_id,
                        "other_user_id": blocked_user_id
                    },
                    {
                        "$set": {
                            "is_blocked": True,
                            "blocked_by_me": True,
                            "updated_at": datetime.utcnow()
                        }
                    }
                )

                # Update blocked user's conversation: is_blocked=True only
                await self.conversations_collection.update_one(
                    {
                        "user_id": blocked_user_id,
                        "other_user_id": blocker_user_id
                    },
                    {
                        "$set": {
                            "is_blocked": True,
                            "updated_at": datetime.utcnow()
                        }
                    }
                )

            # Broadcast block event via WebSocket
            from app.core.redis_websocket_manager import redis_ws_manager

            block_event = {
                "type": "user_blocked",
                "blocker_user_id": blocker_user_id,
                "blocked_user_id": blocked_user_id,
                "conversation_id": shared_conv_id,
                "blocked_at": datetime.utcnow().isoformat(),
                "reason": reason
            }

            # Send to both users if they have active WebSocket connections
            try:
                # Send to blocker
                await redis_ws_manager.send_to_user_conversations(blocker_user_id, block_event)
                # Send to blocked user
                await redis_ws_manager.send_to_user_conversations(blocked_user_id, block_event)

                # Also broadcast to the conversation if it exists
                if shared_conv_id:
                    await redis_ws_manager.broadcast_to_conversation(shared_conv_id, block_event)
            except Exception as ws_error:
                print(f"Warning: Failed to broadcast block event via WebSocket: {ws_error}")

            return True, "User blocked successfully"

        except Exception as e:
            print(f"Error blocking user: {str(e)}")
            return False, f"Error: {str(e)}"

    async def unblock_user(
        self,
        blocker_user_id: str,
        blocked_user_id: str
    ) -> Tuple[bool, str]:
        """
        Unblock a user (removes soft block - sets is_blocked=False in both bidirectional conversations)

        For blocker's conversation: is_blocked=False, blocked_by_me=False
        For blocked user's conversation: is_blocked=False, blocked_by_me=False (unchanged)

        Args:
            blocker_user_id: User who blocked
            blocked_user_id: User who was blocked

        Returns:
            Tuple of (success, message)
        """
        try:
            # Remove block record
            result = await self.blocked_users_collection.delete_one({
                "blocker_user_id": blocker_user_id,
                "blocked_user_id": blocked_user_id
            })

            if result.deleted_count == 0:
                return False, "User was not blocked"

            # Find the shared conversation_id between these two users
            blocker_conversation = await self.conversations_collection.find_one({
                "user_id": blocker_user_id,
                "other_user_id": blocked_user_id
            })

            shared_conv_id = None
            if blocker_conversation:
                shared_conv_id = blocker_conversation.get("conversation_id")

                # Update blocker's conversation: is_blocked=False, blocked_by_me=False
                await self.conversations_collection.update_one(
                    {
                        "user_id": blocker_user_id,
                        "other_user_id": blocked_user_id
                    },
                    {
                        "$set": {
                            "is_blocked": False,
                            "blocked_by_me": False,
                            "updated_at": datetime.utcnow()
                        }
                    }
                )

                # Update blocked user's conversation: is_blocked=False only
                await self.conversations_collection.update_one(
                    {
                        "user_id": blocked_user_id,
                        "other_user_id": blocker_user_id
                    },
                    {
                        "$set": {
                            "is_blocked": False,
                            "updated_at": datetime.utcnow()
                        }
                    }
                )

            # Broadcast unblock event via WebSocket
            from app.core.redis_websocket_manager import redis_ws_manager

            unblock_event = {
                "type": "user_unblocked",
                "blocker_user_id": blocker_user_id,
                "blocked_user_id": blocked_user_id,
                "conversation_id": shared_conv_id,
                "unblocked_at": datetime.utcnow().isoformat()
            }

            # Send to both users if they have active WebSocket connections
            try:
                # Send to blocker
                await redis_ws_manager.send_to_user_conversations(blocker_user_id, unblock_event)
                # Send to unblocked user
                await redis_ws_manager.send_to_user_conversations(blocked_user_id, unblock_event)

                # Also broadcast to the conversation if it exists
                if shared_conv_id:
                    await redis_ws_manager.broadcast_to_conversation(shared_conv_id, unblock_event)
            except Exception as ws_error:
                print(f"Warning: Failed to broadcast unblock event via WebSocket: {ws_error}")

            return True, "User unblocked successfully"

        except Exception as e:
            print(f"Error unblocking user: {str(e)}")
            return False, f"Error: {str(e)}"

    async def is_user_blocked(
        self,
        user_id: str,
        other_user_id: str
    ) -> bool:
        """
        Check if a user is blocked

        Args:
            user_id: User ID
            other_user_id: Other user ID

        Returns:
            True if blocked, False otherwise
        """
        try:
            # Check both directions
            block = await self.blocked_users_collection.find_one({
                "$or": [
                    {"blocker_user_id": user_id, "blocked_user_id": other_user_id},
                    {"blocker_user_id": other_user_id, "blocked_user_id": user_id}
                ]
            })

            return block is not None

        except Exception as e:
            print(f"Error checking block status: {str(e)}")
            return False

    async def get_blocked_users(
        self,
        user_id: str
    ) -> List[str]:
        """
        Get list of blocked user IDs

        Args:
            user_id: User ID

        Returns:
            List of blocked user IDs
        """
        try:
            cursor = self.blocked_users_collection.find({"blocker_user_id": user_id})
            blocks = await cursor.to_list(length=None)

            return [block["blocked_user_id"] for block in blocks]

        except Exception as e:
            print(f"Error getting blocked users: {str(e)}")
            return []

    async def unmatch_conversation(
        self,
        conversation_id: str,
        user_id: str
    ) -> Tuple[bool, str]:
        """
        Unmatch a conversation

        This method:
        1. Gets user_id and other_user_id from conversation
        2. Deletes swipe data bidirectionally from swipes collection
        3. Sets is_unmatched=True in both conversation documents (bidirectional)

        Args:
            conversation_id: Conversation ID (shared conversation_id like conv_xxx or document _id)
            user_id: Current user ID

        Returns:
            Tuple of (success, message)
        """
        try:
            # Get conversation - try shared conversation_id first, then document _id
            conversation = None
            if conversation_id.startswith("conv_"):
                conversation = await self.get_conversation_by_shared_id(conversation_id, user_id)
            else:
                conversation = await self.get_conversation_by_id(conversation_id, user_id)

            if not conversation:
                return False, "Conversation not found"

            # Get other_user_id from conversation
            other_user_id = conversation.get("other_user_id")
            if not other_user_id:
                return False, "Invalid conversation: other_user_id not found"

            # Get shared conversation_id
            shared_conv_id = conversation.get("conversation_id")
            if not shared_conv_id:
                return False, "Invalid conversation: conversation_id not found"

            # Delete swipe data bidirectionally from swipes collection
            swipes_collection = self.db.swipes

            # Delete swipe: user_id -> other_user_id
            await swipes_collection.delete_one({
                "user_id": user_id,
                "matched_profile_user_id": other_user_id
            })

            # Delete swipe: other_user_id -> user_id
            await swipes_collection.delete_one({
                "user_id": other_user_id,
                "matched_profile_user_id": user_id
            })

            # Set is_unmatched=True in both conversation documents (bidirectional)
            result = await self.conversations_collection.update_many(
                {
                    "conversation_id": shared_conv_id
                },
                {
                    "$set": {
                        "is_unmatched": True,
                        "updated_at": datetime.utcnow()
                    }
                }
            )

            if result.modified_count > 0:
                return True, "Conversation unmatched successfully. You can now swipe on each other again."
            else:
                return False, "Failed to unmatch conversation"

        except Exception as e:
            print(f"Error unmatching conversation: {str(e)}")
            return False, f"Error: {str(e)}"

    # ==================== Media & Shared Content ====================

    async def get_shared_media(
        self,
        conversation_id: str,
        user_id: str,
        media_type: str = "image",
        skip: int = 0,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """
        Get shared media from conversation's messages array

        Args:
            conversation_id: Conversation ID (shared conversation_id like conv_xxx or document _id)
            user_id: User ID (for permission check)
            media_type: Type of media (image, video, audio, file)
            skip: Number to skip
            limit: Maximum number to return

        Returns:
            List of messages with media, is_user, and conversation_id fields
        """
        try:
            # Get conversation - try shared conversation_id first, then document _id
            conversation = None
            if conversation_id.startswith("conv_"):
                conversation = await self.get_conversation_by_shared_id(conversation_id, user_id)
            else:
                conversation = await self.get_conversation_by_id(conversation_id, user_id)

            if not conversation:
                return []

            # Get shared conversation_id from the conversation document
            shared_conv_id = conversation.get("conversation_id")

            # Get messages array
            messages = conversation.get("messages", [])

            # Filter by media type and not deleted
            media_messages = []
            for msg in messages:
                if msg.get("is_deleted", False):
                    continue
                if msg.get("message_type") == media_type:
                    # Add is_user and conversation_id fields
                    msg["is_user"] = msg.get("sender_id") == user_id
                    msg["conversation_id"] = shared_conv_id
                    media_messages.append(msg)

            # Sort by created_at (newest first)
            media_messages.sort(key=lambda x: x.get("created_at", datetime.min), reverse=True)

            # Apply pagination
            return media_messages[skip:skip + limit]

        except Exception as e:
            print(f"Error getting shared media: {str(e)}")
            return []

    async def get_shared_media_count(
        self,
        conversation_id: str,
        user_id: str
    ) -> Dict[str, int]:
        """
        Get count of shared media by type from conversation's messages array

        Args:
            conversation_id: Conversation ID (can be document _id or shared conversation_id like conv_xxx)
            user_id: User ID

        Returns:
            Dictionary with counts
        """
        try:
            # Try to get conversation - first try as shared conversation_id, then as document _id
            conversation = None

            # Check if it looks like a shared conversation_id (starts with "conv_")
            if conversation_id.startswith("conv_"):
                conversation = await self.get_conversation_by_shared_id(conversation_id, user_id)
            else:
                # Try as document _id
                conversation = await self.get_conversation_by_id(conversation_id, user_id)

            if not conversation:
                return {"media": 0, "docs": 0, "links": 0}

            # Get messages array
            messages = conversation.get("messages", [])

            # Count media and docs from attachments
            media_count = 0
            docs_count = 0

            for msg in messages:
                if msg.get("is_deleted", False):
                    continue

                # Count attachments
                attachments = msg.get("attachments", [])
                # Process each attachment
                for attachment in attachments:
                    file_url = attachment.get("file_url", "")
                    file_name = file_url.split("/")[-1]
                    file_extension = file_name.split(".")[-1]

                    image_extensions = ('jpg', 'jpeg', 'png', 'gif', 'bmp', 'webp', 'svg', 'heic', 'heif')

                    if file_extension.lower() in image_extensions:
                        media_count += 1
                    else:
                        docs_count += 1

            # Count links (messages with URLs)
            import re
            url_pattern = re.compile(r'https?://', re.IGNORECASE)
            links_count = sum(
                1 for msg in messages
                if not msg.get("is_deleted", False)
                and msg.get("message_text")
                and url_pattern.search(msg.get("message_text", ""))
            )

            return {
                "media": media_count,
                "docs": docs_count,
                "links": links_count
            }

        except Exception as e:
            print(f"Error getting media count: {str(e)}")
            return {"media": 0, "docs": 0, "links": 0}

    async def get_all_shared_content(
        self,
        conversation_id: str,
        user_id: str
    ) -> Dict[str, Any]:
        """
        Get all shared content (media, docs, links) from conversation messages

        Args:
            conversation_id: Conversation ID (shared conversation_id like conv_xxx or document _id)
            user_id: User ID

        Returns:
            Dictionary with media, docs, and links arrays
        """
        try:
            # Try to get conversation - first try as shared conversation_id, then as document _id
            conversation = None

            # Check if it looks like a shared conversation_id (starts with "conv_")
            if conversation_id.startswith("conv_"):
                conversation = await self.get_conversation_by_shared_id(conversation_id, user_id)
            else:
                # Try as document _id
                conversation = await self.get_conversation_by_id(conversation_id, user_id)

            if not conversation:
                return {"media": [], "docs": [], "links": []}

            # Get shared conversation_id from the conversation document
            shared_conv_id = conversation.get("conversation_id")

            # Get messages array
            messages = conversation.get("messages", [])

            # Filter media (images and videos)
            media_items = []
            docs_items = []

            for msg in messages:
                if msg.get("is_deleted", False):
                    continue

                # Check if message has attachments array
                attachments = msg.get("attachments", [])

                # Process each attachment
                for attachment in attachments:
                    file_url = attachment.get("file_url", "")
                    file_name = file_url.split("/")[-1]
                    file_extension = file_name.split(".")[-1]

                    # Create a message-like object for each attachment
                    attachment_msg = {
                        "message_id": msg.get("message_id"),
                        "conversation_id": shared_conv_id,
                        "sender_id": msg.get("sender_id"),
                        "sender_name": msg.get("sender_name"),
                        "sender_photo_url": msg.get("sender_photo_url"),
                        "file_url": file_url,
                        "file_name": file_name,
                        "file_type": file_extension,
                        "file_size": attachment.get("file_size"),
                        "is_user": msg.get("sender_id") == user_id,
                        "is_sent_by_me": msg.get("sender_id") == user_id,
                        "sent_at": msg.get("created_at"),
                        "created_at": msg.get("created_at"),
                        "updated_at": msg.get("updated_at")
                    }

                    image_extensions = ('jpg', 'jpeg', 'png', 'gif', 'bmp', 'webp', 'svg', 'heic', 'heif')

                    if file_extension.lower() in image_extensions:
                        attachment_msg["message_type"] = "image"
                        media_items.append(attachment_msg)
                    else:
                        # All other files go to docs
                        attachment_msg["message_type"] = "file"
                        docs_items.append(attachment_msg)

            # Filter links (text messages with URLs)
            import re
            url_pattern = re.compile(r'https?://[^\s]+', re.IGNORECASE)
            links_messages = []

            for msg in messages:
                if msg.get("is_deleted", False):
                    continue

                message_text = msg.get("message_text", "")
                if message_text:
                    # Find all URLs in the message
                    urls = url_pattern.findall(message_text)
                    if urls:
                        # Create a message object for the link
                        link_msg = {
                            "message_id": msg.get("message_id"),
                            "conversation_id": shared_conv_id,
                            "sender_id": msg.get("sender_id"),
                            "sender_name": msg.get("sender_name"),
                            "sender_photo_url": msg.get("sender_photo_url"),
                            "message_type": "text",
                            "message_text": message_text,
                            "urls": urls,  # Array of extracted URLs
                            "is_user": msg.get("sender_id") == user_id,
                            "is_sent_by_me": msg.get("sender_id") == user_id,
                            "sent_at": msg.get("created_at"),
                            "created_at": msg.get("created_at"),
                            "updated_at": msg.get("updated_at")
                        }
                        links_messages.append(link_msg)

            # Sort all by created_at (newest first)
            media_items.sort(key=lambda x: x.get("created_at", datetime.min), reverse=True)
            docs_items.sort(key=lambda x: x.get("created_at", datetime.min), reverse=True)
            links_messages.sort(key=lambda x: x.get("created_at", datetime.min), reverse=True)

            return {
                "media": media_items,
                "docs": docs_items,
                "links": links_messages
            }

        except Exception as e:
            print(f"Error getting all shared content: {str(e)}")
            import traceback
            traceback.print_exc()
            return {"media": [], "docs": [], "links": []}

    # ==================== Disappearing Messages ====================

    async def cleanup_disappeared_messages(
        self,
        conversation_id: str,
        user_id: str,
        duration: str
    ) -> Tuple[bool, int]:
        """
        Mark old messages as deleted based on disappearing messages duration

        Args:
            conversation_id: Conversation ID (shared conversation_id like conv_xxx or document _id)
            user_id: User ID
            duration: Duration ('24_hours', '7_days', '30_days', '90_days')

        Returns:
            Tuple of (success, number of messages marked as deleted)
        """
        try:
            # Get conversation - try shared conversation_id first, then document _id
            conversation = None
            if conversation_id.startswith("conv_"):
                conversation = await self.get_conversation_by_shared_id(conversation_id, user_id)
            else:
                conversation = await self.get_conversation_by_id(conversation_id, user_id)

            if not conversation:
                return False, 0

            # Calculate cutoff time based on duration
            from datetime import timedelta
            now = datetime.utcnow()
            duration_map = {
                '24_hours': timedelta(hours=24),
                '7_days': timedelta(days=7),
                '30_days': timedelta(days=30),
                '90_days': timedelta(days=90)
            }

            if duration not in duration_map:
                return False, 0

            cutoff_time = now - duration_map[duration]

            # Get the document _id for update
            doc_id = conversation.get("_id")
            if isinstance(doc_id, str):
                doc_id = ObjectId(doc_id)

            # Mark old messages as deleted
            result = await self.conversations_collection.update_one(
                {
                    "_id": doc_id,
                    "user_id": user_id
                },
                {
                    "$set": {
                        "messages.$[elem].is_deleted": True,
                        "messages.$[elem].updated_at": now
                    }
                },
                array_filters=[
                    {
                        "elem.created_at": {"$lt": cutoff_time},
                        "elem.is_deleted": {"$ne": True}
                    }
                ]
            )

            # Count how many messages were affected
            messages = conversation.get("messages", [])
            deleted_count = sum(
                1 for msg in messages
                if msg.get("created_at") and msg.get("created_at") < cutoff_time
                and not msg.get("is_deleted", False)
            )

            return True, deleted_count

        except Exception as e:
            print(f"Error cleaning up disappeared messages: {str(e)}")
            return False, 0

