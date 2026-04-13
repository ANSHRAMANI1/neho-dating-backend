"""
WebSocket endpoints for real-time chat updates

Two separate WebSocket endpoints:
1. /ws/messages/{conversation_id} - Real-time messages in a specific conversation
2. /ws/conversations - Real-time conversation list updates
"""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query, HTTPException, status
from typing import Dict, List, Set, Optional, Any
import json
from datetime import datetime
from bson import ObjectId
from app.core.database import get_database
from app.core.redis_websocket_manager import redis_ws_manager


router = APIRouter()


# ==================== UTILITY FUNCTIONS ====================

def serialize_for_websocket(data: Any) -> Any:
    """
    Recursively serialize data for WebSocket JSON transmission
    Converts datetime objects to ISO format strings
    Converts ObjectId to strings
    """
    if isinstance(data, datetime):
        return data.isoformat()
    elif isinstance(data, ObjectId):
        return str(data)
    elif isinstance(data, dict):
        return {key: serialize_for_websocket(value) for key, value in data.items()}
    elif isinstance(data, list):
        return [serialize_for_websocket(item) for item in data]
    else:
        return data


class WebSocketConnectionManager:
    """
    Manages WebSocket connections for both messages and conversations
    
    Structure:
    - message_connections: {conversation_id: {user_id: [websocket1, websocket2, ...]}}
    - conversation_connections: {user_id: [websocket1, websocket2, ...]}
    """
    
    def __init__(self):
        # Connections for specific conversation messages
        self.message_connections: Dict[str, Dict[str, List[WebSocket]]] = {}
        
        # Connections for conversation list updates
        self.conversation_connections: Dict[str, List[WebSocket]] = {}
        
        # Track online users
        self.online_users: Set[str] = set()
    
    # ==================== MESSAGE WEBSOCKET METHODS ====================
    
    async def connect_to_messages(self, websocket: WebSocket, conversation_id: str, user_id: str):
        """Connect user to a specific conversation's message stream"""
        print(f"\n🟢 CONNECT_TO_MESSAGES CALLED")
        print(f"   User: {user_id}")
        print(f"   Conversation: {conversation_id}")
        print(f"   WebSocket ID: {id(websocket)}")

        await websocket.accept()

        if conversation_id not in self.message_connections:
            self.message_connections[conversation_id] = {}
            print(f"   ✅ Created new conversation entry")

        if user_id not in self.message_connections[conversation_id]:
            self.message_connections[conversation_id][user_id] = []
            print(f"   ✅ Created new user entry in conversation")

        self.message_connections[conversation_id][user_id].append(websocket)
        print(f"   ✅ Added WebSocket {id(websocket)} to user {user_id}")

        # Mark user as online
        was_offline = user_id not in self.online_users
        self.online_users.add(user_id)

        # DEBUG: Show current connections
        print(f"   📊 Active message connections after connect:")
        print(f"      Total conversations: {len(self.message_connections)}")
        print(f"      This conversation ({conversation_id}): {list(self.message_connections[conversation_id].keys())}")
        print(f"      All conversations: {list(self.message_connections.keys())}")

        # Update database and broadcast in background (non-blocking)
        db = get_database()
        import asyncio

        async def update_online_status():
            """Background task to update database and broadcast online status"""
            try:
                # Update database
                await db.users.update_one(
                    {"_id": ObjectId(user_id)},
                    {
                        "$set": {
                            "is_online": True,
                            "last_seen": datetime.utcnow()
                        }
                    }
                )

                # Check if user wants to show online status
                user = await db.users.find_one({"_id": ObjectId(user_id)})
                is_online_status_showing = user.get("is_online_status_showing", True) if user else True

                # Broadcast online status to other user in this conversation (only if user allows it)
                if was_offline and is_online_status_showing:
                    await self.broadcast_to_conversation(
                        conversation_id,
                        {
                            "type": "user_online",
                            "user_id": user_id,
                            "is_online": True,
                            "timestamp": datetime.utcnow().isoformat()
                        },
                        exclude_user_id=user_id
                    )
                    print(f"📡 Broadcast: User {user_id} is now ONLINE in conversation {conversation_id}")
                elif was_offline and not is_online_status_showing:
                    print(f"🔒 Privacy: User {user_id} online status NOT broadcast (privacy setting disabled)")
            except Exception as e:
                print(f"❌ Error updating online status for user {user_id}: {e}")
                import traceback
                traceback.print_exc()

        # Create background task (safe in async context)
        try:
            asyncio.create_task(update_online_status())
        except Exception as e:
            print(f"❌ Failed to create background task for online status: {e}")

        print(f"✅ User {user_id} connected to conversation {conversation_id} messages")
    
    def disconnect_from_messages(self, websocket: WebSocket, conversation_id: str, user_id: str):
        """Disconnect user from conversation's message stream"""
        print(f"\n🔴 DISCONNECT_FROM_MESSAGES CALLED")
        print(f"   User: {user_id}")
        print(f"   Conversation: {conversation_id}")
        print(f"   WebSocket ID: {id(websocket)}")

        if conversation_id in self.message_connections:
            print(f"   📊 Before disconnect - Users in conversation: {list(self.message_connections[conversation_id].keys())}")

            if user_id in self.message_connections[conversation_id]:
                if websocket in self.message_connections[conversation_id][user_id]:
                    self.message_connections[conversation_id][user_id].remove(websocket)
                    print(f"   ✅ Removed WebSocket {id(websocket)} from user {user_id}")
                else:
                    print(f"   ⚠️  WebSocket {id(websocket)} not found in user {user_id}'s connections")

                # Clean up empty lists
                if not self.message_connections[conversation_id][user_id]:
                    del self.message_connections[conversation_id][user_id]
                    print(f"   🧹 Removed user {user_id} from conversation (no more connections)")
            else:
                print(f"   ⚠️  User {user_id} not found in conversation connections")

            # Clean up empty conversations
            if not self.message_connections[conversation_id]:
                del self.message_connections[conversation_id]
                print(f"   🧹 Removed conversation {conversation_id} (no more users)")
            else:
                print(f"   📊 After disconnect - Users in conversation: {list(self.message_connections[conversation_id].keys())}")
        else:
            print(f"   ⚠️  Conversation {conversation_id} not found in message_connections")

        # Check if user is still online in any connection
        self._update_user_online_status(user_id)

        print(f"❌ User {user_id} disconnected from conversation {conversation_id} messages\n")
    
    async def broadcast_to_conversation(
        self,
        conversation_id: str,
        message: dict,
        exclude_user_id: Optional[str] = None
    ):
        """OPTIMIZED: Broadcast message to all users in parallel with dead connection cleanup"""
        message_type = message.get("type", "unknown")

        # DEBUG: Log broadcast attempt
        print(f"\n{'='*80}")
        print(f"📡 BROADCAST_TO_CONVERSATION CALLED")
        print(f"{'='*80}")
        print(f"   Message type: {message_type}")
        print(f"   Conversation ID: {conversation_id}")
        print(f"   Exclude user: {exclude_user_id}")
        print(f"   Message payload: {message}")
        print(f"   Connected conversations: {list(self.message_connections.keys())}")

        if conversation_id not in self.message_connections:
            print(f"   ❌ Conversation {conversation_id} has NO active connections!")
            print(f"   Available conversations: {list(self.message_connections.keys())}")
            print(f"{'='*80}\n")
            return

        # DEBUG: Show all users in this conversation
        users_in_conversation = list(self.message_connections[conversation_id].keys())
        print(f"   👥 Users in conversation: {users_in_conversation}")
        print(f"   📊 Total users: {len(users_in_conversation)}")

        # Collect all send tasks and track dead connections
        import asyncio
        send_tasks = []
        recipient_count = 0
        dead_connections = []  # Track failed connections for cleanup

        for user_id, connections in list(self.message_connections[conversation_id].items()):
            print(f"   🔍 Checking user {user_id}:")
            print(f"      - Is sender? {user_id == exclude_user_id}")
            print(f"      - Connections: {len(connections)}")
            print(f"      - WebSocket objects: {[id(ws) for ws in connections]}")

            if user_id != exclude_user_id:
                print(f"   📤 Sending to user {user_id} ({len(connections)} connection(s))")
                recipient_count += len(connections)
                for idx, websocket in enumerate(connections):
                    print(f"      🔌 Connection #{idx+1}: {id(websocket)}")
                    # Create async task for each websocket send
                    async def send_to_ws(ws, msg, uid, conv_id, conn_idx):
                        try:
                            print(f"      ⏳ Attempting send to user {uid} connection #{conn_idx}...")
                            await ws.send_json(msg)
                            print(f"      ✅ Sent {message_type} to user {uid} connection #{conn_idx}")
                            return True
                        except Exception as e:
                            print(f"      ❌ Error sending to user {uid} connection #{conn_idx}: {e}")
                            print(f"      🧹 Marking connection as dead for cleanup")
                            # Mark this connection as dead
                            dead_connections.append((conv_id, uid, ws))
                            return False

                    send_tasks.append(send_to_ws(websocket, message, user_id, conversation_id, idx+1))
            else:
                print(f"   ⏭️  Skipping sender {user_id}")

        # Send to all websockets in parallel (MUCH FASTER for multiple users)
        if send_tasks:
            print(f"   🚀 Sending to {recipient_count} recipient(s)...")
            results = await asyncio.gather(*send_tasks, return_exceptions=True)
            success_count = sum(1 for r in results if r is True)
            fail_count = sum(1 for r in results if r is False or isinstance(r, Exception))
            print(f"   📊 Send results: {success_count} succeeded, {fail_count} failed")
        else:
            print(f"   ⚠️  No recipients to send to (all users excluded or no connections)")

        # Clean up dead connections
        if dead_connections:
            print(f"   🧹 Cleaning up {len(dead_connections)} dead connection(s)")
            for conv_id, uid, ws in dead_connections:
                self.disconnect_from_messages(ws, conv_id, uid)

        print(f"{'='*80}\n")
    
    # ==================== CONVERSATION LIST WEBSOCKET METHODS ====================
    
    async def connect_to_conversations(self, websocket: WebSocket, user_id: str):
        """Connect user to their conversation list stream"""
        await websocket.accept()

        if user_id not in self.conversation_connections:
            self.conversation_connections[user_id] = []

        self.conversation_connections[user_id].append(websocket)

        # Mark user as online
        was_offline = user_id not in self.online_users
        self.online_users.add(user_id)

        # Update database and broadcast in background (non-blocking)
        db = get_database()
        import asyncio

        async def update_online_status():
            """Background task to update database and broadcast online status"""
            try:
                # Update database
                await db.users.update_one(
                    {"_id": ObjectId(user_id)},
                    {
                        "$set": {
                            "is_online": True,
                            "last_seen": datetime.utcnow()
                        }
                    }
                )

                # Check if user wants to show online status
                user = await db.users.find_one({"_id": ObjectId(user_id)})
                is_online_status_showing = user.get("is_online_status_showing", True) if user else True

                # Broadcast online status to all users in conversations with this user (only if user allows it)
                if was_offline and is_online_status_showing:
                    conversations = await db.conversations.find({"user_id": user_id}).to_list(length=None)
                    for conv in conversations:
                        conversation_id = conv.get("conversation_id")
                        other_user_id = conv.get("other_user_id")

                        # Send online status to other user
                        await self.send_to_user_conversations(
                            other_user_id,
                            {
                                "type": "user_online",
                                "user_id": user_id,
                                "is_online": True,
                                "timestamp": datetime.utcnow().isoformat(),
                                "conversation_id": conversation_id
                            }
                        )
                    print(f"📡 Broadcast: User {user_id} is now ONLINE (conversation list)")
                elif was_offline and not is_online_status_showing:
                    print(f"🔒 Privacy: User {user_id} online status NOT broadcast (privacy setting disabled)")
            except Exception as e:
                print(f"❌ Error updating online status for user {user_id}: {e}")
                import traceback
                traceback.print_exc()

        # Create background task (safe in async context)
        try:
            asyncio.create_task(update_online_status())
        except Exception as e:
            print(f"❌ Failed to create background task for online status: {e}")

        print(f"✅ User {user_id} connected to conversation list")
    
    def disconnect_from_conversations(self, websocket: WebSocket, user_id: str):
        """Disconnect user from conversation list stream"""
        if user_id in self.conversation_connections:
            if websocket in self.conversation_connections[user_id]:
                self.conversation_connections[user_id].remove(websocket)
            
            # Clean up empty lists
            if not self.conversation_connections[user_id]:
                del self.conversation_connections[user_id]
        
        # Check if user is still online in any connection
        self._update_user_online_status(user_id)
        
        print(f"❌ User {user_id} disconnected from conversation list")
    
    async def send_to_user_conversations(self, user_id: str, message: dict):
        """OPTIMIZED: Send update to all user's conversation list connections in parallel"""
        if user_id in self.conversation_connections:
            import asyncio
            send_tasks = []

            for websocket in self.conversation_connections[user_id]:
                async def send_to_ws(ws, msg):
                    try:
                        await ws.send_json(msg)
                        print(f"   📤 Sent {msg.get('type')} to user {user_id}")
                    except Exception as e:
                        print(f"   ❌ Error sending to user {user_id} conversations: {e}")

                send_tasks.append(send_to_ws(websocket, message))

            # Send to all connections in parallel
            if send_tasks:
                await asyncio.gather(*send_tasks, return_exceptions=True)
        else:
            print(f"   ⚠️  User {user_id} not in conversation_connections")
    
    async def broadcast_conversation_update(self, user_ids: List[str], message: dict):
        """OPTIMIZED: Broadcast conversation update to multiple users in parallel"""
        print(f"📢 Broadcasting conversation update to users: {user_ids}")
        print(f"   Message type: {message.get('type')}")
        print(f"   Connected users: {list(self.conversation_connections.keys())}")

        import asyncio
        broadcast_tasks = []

        for user_id in user_ids:
            if user_id in self.conversation_connections:
                print(f"   ✅ Sending to user {user_id} ({len(self.conversation_connections[user_id])} connections)")
            else:
                print(f"   ⚠️  User {user_id} not connected to conversation list WebSocket")

            # Add to parallel tasks
            broadcast_tasks.append(self.send_to_user_conversations(user_id, message))

        # Send to all users in parallel (MUCH FASTER)
        if broadcast_tasks:
            await asyncio.gather(*broadcast_tasks, return_exceptions=True)

    # ==================== UTILITY METHODS ====================

    def _update_user_online_status(self, user_id: str):
        """Update user's online status based on active connections"""
        # Check if user has any active connections
        has_message_connection = any(
            user_id in users
            for users in self.message_connections.values()
        )
        has_conversation_connection = user_id in self.conversation_connections

        if not has_message_connection and not has_conversation_connection:
            was_online = user_id in self.online_users
            self.online_users.discard(user_id)

            # Update database in background (fire and forget)
            db = get_database()
            import asyncio

            async def update_and_broadcast():
                try:
                    # Get user's privacy setting before updating
                    user = await db.users.find_one({"_id": ObjectId(user_id)})
                    is_online_status_showing = user.get("is_online_status_showing", True) if user else True

                    await db.users.update_one(
                        {"_id": ObjectId(user_id)},
                        {
                            "$set": {
                                "is_online": False,
                                "last_seen": datetime.utcnow()
                            }
                        }
                    )

                    # Broadcast offline status to all conversations this user is part of (only if user allows it)
                    if was_online and is_online_status_showing:
                        conversations = await db.conversations.find({"user_id": user_id}).to_list(length=None)
                        for conv in conversations:
                            conversation_id = conv.get("conversation_id")
                            other_user_id = conv.get("other_user_id")

                            # Send offline status to other user
                            await self.send_to_user_conversations(
                                other_user_id,
                                {
                                    "type": "user_offline",
                                    "user_id": user_id,
                                    "is_online": False,
                                    "last_seen": datetime.utcnow().isoformat(),
                                    "conversation_id": conversation_id
                                }
                            )
                        print(f"📡 Broadcast: User {user_id} is now OFFLINE")
                    elif was_online and not is_online_status_showing:
                        print(f"🔒 Privacy: User {user_id} offline status NOT broadcast (privacy setting disabled)")
                except Exception as e:
                    print(f"❌ Error updating offline status for user {user_id}: {e}")

            # Use ensure_future instead of create_task for better compatibility
            try:
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    asyncio.ensure_future(update_and_broadcast())
                else:
                    print(f"⚠️  Event loop not running, skipping offline status update for {user_id}")
            except RuntimeError:
                # No event loop in current thread
                print(f"⚠️  No event loop available, skipping offline status update for {user_id}")
        else:
            self.online_users.add(user_id)

    def is_user_online(self, user_id: str) -> bool:
        """Check if user is online"""
        return user_id in self.online_users


# Global connection manager (keeping old one for conversation list connections)
ws_manager = WebSocketConnectionManager()

# Use Redis-based manager for message connections
# Note: We'll gradually migrate conversation list to Redis too


# ==================== WEBSOCKET ENDPOINTS ====================


@router.websocket("/ws/messages/{conversation_id}")
async def websocket_messages_endpoint(
    websocket: WebSocket,
    conversation_id: str,
    token: str = Query(..., description="JWT access token")
):
    """
    WebSocket endpoint for real-time messages in a specific conversation

    URL: ws://your-domain/api/v1/ws/messages/{conversation_id}?token=YOUR_JWT_TOKEN

    **conversation_id** can be:
    - Shared conversation_id (e.g., "conv_xxx") - RECOMMENDED
    - Document _id (ObjectId string)

    Events received:
    - new_message: New message in conversation
    - message_edited: Message was edited
    - message_deleted: Message was deleted
    - typing: User is typing
    - read_receipt: Message was read

    Events you can send:
    - typing: {"type": "typing", "is_typing": true/false}
    - read_receipt: {"type": "read_receipt", "message_id": "xxx"}
    - mark_all_read: {"type": "mark_all_read"} - Mark all messages as read
    - ping: {"type": "ping"}
    """
    from app.core.security import verify_token

    # Verify token and get user
    payload = verify_token(token)

    if not payload:
        print(f"❌ Token verification failed for /ws/messages/{conversation_id}")
        print(f"   Token preview: {token[:20]}...{token[-20:] if len(token) > 40 else ''}")
        await websocket.accept()
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Invalid token")
        return

    user_id = payload.get("sub")
    if not user_id:
        print(f"❌ No user_id in token payload for /ws/messages/{conversation_id}")
        print(f"   Payload: {payload}")
        await websocket.accept()
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Invalid token - no user_id")
        return

    # Verify user is participant in conversation
    db = get_database()

    # Support both conversation_id (shared ID like "conv_xxx") and _id (ObjectId)
    conversation = None
    if conversation_id.startswith("conv_"):
        # It's a shared conversation_id
        conversation = await db.conversations.find_one({
            "conversation_id": conversation_id,
            "user_id": user_id
        })
    else:
        # It's a document _id (ObjectId)
        try:
            conversation = await db.conversations.find_one({
                "_id": ObjectId(conversation_id),
                "user_id": user_id
            })
        except Exception as e:
            print(f"❌ Invalid conversation_id format: {conversation_id}")

    if not conversation:
        print(f"❌ Conversation not found or user not participant: {conversation_id}")
        await websocket.accept()
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Conversation not found")
        return

    # Get the actual shared conversation_id for broadcasting
    shared_conversation_id = conversation.get("conversation_id")
    other_user_id = conversation.get("other_user_id")
    print(f"✅ User {user_id} connecting to messages for conversation: {shared_conversation_id}")

    # Connect user (this will accept the WebSocket)
    # Use shared_conversation_id for the connection
    # CHANGED: Use Redis-based manager for message connections
    await redis_ws_manager.connect_to_messages(websocket, shared_conversation_id, user_id)

    # Automatically mark all messages as read when user connects (SYNCHRONOUS - critical operation)
    try:
        from app.services.chat_service import ChatService
        chat_service = ChatService(db)

        # CRITICAL: Wait for database update
        success, msg, data = await chat_service.mark_messages_as_read(
            shared_conversation_id, user_id
        )

        if success and data and data.get("read_message_ids"):
            # Broadcast read receipt to other user (SYNCHRONOUS - ensure delivery)
            await broadcast_messages_read(
                conversation_id=shared_conversation_id,
                message_ids=data.get("read_message_ids"),
                read_by_user_id=user_id,
                read_at=data.get("read_at"),
                recipient_user_id=other_user_id
            )

            # Send confirmation to the connected user
            try:
                await websocket.send_json({
                    "type": "messages_marked_read",
                    "success": True,
                    "unread_count": 0,
                    "read_message_count": len(data.get("read_message_ids", []))
                })
            except Exception:
                pass  # WebSocket may be closed

            print(f"📖 Auto-marked {len(data.get('read_message_ids', []))} messages as read on WebSocket connect")
    except Exception as e:
        print(f"Auto mark as read on connect error: {e}")

    # ==================== HEARTBEAT MECHANISM ====================
    # Send periodic pings to keep connection alive (prevents Cloudflare/Nginx timeout)
    # Cloudflare has 100-second idle timeout, so we ping every 30 seconds
    import asyncio

    async def send_heartbeat():
        """Send ping every 30 seconds to keep connection alive"""
        try:
            while True:
                await asyncio.sleep(30)  # Send ping every 30 seconds
                try:
                    await websocket.send_json({
                        "type": "ping",
                        "timestamp": datetime.utcnow().isoformat()
                    })
                except Exception as e:
                    print(f"❌ Heartbeat failed for user {user_id}: {e}")
                    break  # Exit heartbeat loop if send fails
        except asyncio.CancelledError:
            pass  # Task was cancelled, exit gracefully

    # Start heartbeat task in background
    heartbeat_task = asyncio.create_task(send_heartbeat())

    try:
        # Get user info for typing indicator
        user = await db.users.find_one({"_id": ObjectId(user_id)})

        while True:
            # Receive messages from client
            data = await websocket.receive_text()
            message = json.loads(data)

            message_type = message.get("type")

            if message_type == "typing":
                # Broadcast typing indicator to other participants
                # CHANGED: Use Redis-based manager
                await redis_ws_manager.broadcast_to_conversation(
                    shared_conversation_id,
                    {
                        "type": "typing",
                        "conversation_id": shared_conversation_id,
                        "user_id": user_id,
                        "user_name": user.get("name", "Unknown") if user else "Unknown",
                        "is_typing": message.get("is_typing", True)
                    },
                    exclude_user_id=user_id
                )

            elif message_type == "read_receipt":
                # Broadcast read receipt to other participants
                message_id = message.get("message_id")
                if message_id:
                    # CHANGED: Use Redis-based manager
                    await redis_ws_manager.broadcast_to_conversation(
                        shared_conversation_id,
                        {
                            "type": "read_receipt",
                            "conversation_id": shared_conversation_id,
                            "message_id": message_id,
                            "read_by_user_id": user_id
                        },
                        exclude_user_id=user_id
                    )

            elif message_type == "mark_all_read":
                # Mark all messages as read automatically
                from app.services.chat_service import ChatService

                chat_service = ChatService(db)
                success, msg, data = await chat_service.mark_messages_as_read(
                    shared_conversation_id, user_id
                )

                if success and data and data.get("read_message_ids"):
                    # Get other user ID
                    other_user_id = conversation.get("other_user_id")

                    # Broadcast read receipt
                    await broadcast_messages_read(
                        conversation_id=shared_conversation_id,
                        message_ids=data.get("read_message_ids"),
                        read_by_user_id=user_id,
                        read_at=data.get("read_at"),
                        recipient_user_id=other_user_id
                    )

                    # Send confirmation to the user who marked as read
                    await websocket.send_json({
                        "type": "messages_marked_read",
                        "success": True,
                        "unread_count": 0,
                        "read_message_count": len(data.get("read_message_ids", []))
                    })

            elif message_type == "ping":
                # Respond with pong (client-initiated ping)
                await websocket.send_json({"type": "pong"})

            elif message_type == "pong":
                # Client responded to our server-initiated ping
                # Just acknowledge, no action needed
                pass

    except WebSocketDisconnect:
        print(f"🔌 User {user_id} disconnected from messages: {shared_conversation_id}")
        heartbeat_task.cancel()  # Stop heartbeat task
        # CHANGED: Use Redis-based manager
        await redis_ws_manager.disconnect_from_messages(websocket, shared_conversation_id, user_id)
    except Exception as e:
        print(f"❌ WebSocket error for user {user_id} in conversation {shared_conversation_id}: {e}")
        import traceback
        traceback.print_exc()
        heartbeat_task.cancel()  # Stop heartbeat task
        # CHANGED: Use Redis-based manager
        await redis_ws_manager.disconnect_from_messages(websocket, shared_conversation_id, user_id)


@router.websocket("/ws/conversations")
async def websocket_conversations_endpoint(
    websocket: WebSocket,
    token: str = Query(..., description="JWT access token")
):
    """
    WebSocket endpoint for real-time conversation list updates

    URL: ws://your-domain/api/v1/chat/ws/conversations?token=YOUR_JWT_TOKEN

    Events received:
    - new_conversation: New conversation created
    - conversation_updated: Conversation details updated (pin, mute, favorite, etc.)
    - new_message: New message in any conversation (updates last_message)
    - message_deleted: Message deleted (updates last_message if it was the last one)
    - conversation_deleted: Conversation was deleted/unmatched
    - user_online: Another user came online
    - user_offline: Another user went offline

    Events you can send:
    - ping: {"type": "ping"}
    """
    from app.core.security import verify_token

    # Verify token and get user
    payload = verify_token(token)

    if not payload:
        print(f"❌ Token verification failed for /ws/conversations")
        print(f"   Token preview: {token[:20]}...{token[-20:] if len(token) > 40 else ''}")
        await websocket.accept()
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Invalid token")
        return

    user_id = payload.get("sub")
    if not user_id:
        print(f"❌ No user_id in token payload for /ws/conversations")
        print(f"   Payload: {payload}")
        await websocket.accept()
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Invalid token - no user_id")
        return

    # Connect user (this will accept the WebSocket)
    # Note: connect_to_conversations already updates database in background
    # CHANGED: Use Redis-based manager for multi-worker support
    await redis_ws_manager.connect_to_conversations(websocket, user_id)

    # ==================== HEARTBEAT MECHANISM ====================
    # Send periodic pings to keep connection alive (prevents Cloudflare/Nginx timeout)
    import asyncio

    async def send_heartbeat():
        """Send ping every 30 seconds to keep connection alive"""
        try:
            while True:
                await asyncio.sleep(30)  # Send ping every 30 seconds
                try:
                    await websocket.send_json({
                        "type": "ping",
                        "timestamp": datetime.utcnow().isoformat()
                    })
                except Exception as e:
                    print(f"❌ Heartbeat failed for user {user_id} (conversations): {e}")
                    break  # Exit heartbeat loop if send fails
        except asyncio.CancelledError:
            pass  # Task was cancelled, exit gracefully

    # Start heartbeat task in background
    heartbeat_task = asyncio.create_task(send_heartbeat())

    try:
        while True:
            # Receive messages from client
            data = await websocket.receive_text()
            message = json.loads(data)

            message_type = message.get("type")

            if message_type == "ping":
                # Respond with pong (client-initiated ping)
                await websocket.send_json({"type": "pong"})

            elif message_type == "pong":
                # Client responded to our server-initiated ping
                # Just acknowledge, no action needed
                pass

    except WebSocketDisconnect:
        heartbeat_task.cancel()  # Stop heartbeat task
        # CHANGED: Use Redis-based manager for multi-worker support
        redis_ws_manager.disconnect_from_conversations(websocket, user_id)
    except Exception as e:
        print(f"WebSocket error: {e}")
        heartbeat_task.cancel()  # Stop heartbeat task
        # CHANGED: Use Redis-based manager for multi-worker support
        redis_ws_manager.disconnect_from_conversations(websocket, user_id)


# ==================== HELPER FUNCTIONS FOR BROADCASTING ====================


async def broadcast_new_message(conversation_id: str, message_data: dict, sender_id: str):
    """
    Broadcast new message to conversation participants

    Args:
        conversation_id: Shared conversation_id (e.g., conv_xxx) or document _id
        message_data: Message data to broadcast
        sender_id: ID of the user who sent the message
    """
    print(f"\n{'='*80}")
    print(f"📨 BROADCAST_NEW_MESSAGE CALLED")
    print(f"{'='*80}")
    print(f"   Conversation ID: {conversation_id}")
    print(f"   Sender ID: {sender_id}")
    print(f"   Message ID: {message_data.get('message_id', 'N/A')}")
    print(f"   Message Text: {message_data.get('text', 'N/A')[:50]}...")

    # Serialize datetime objects before sending
    serialized_message = serialize_for_websocket(message_data)

    # Get the shared conversation_id for broadcasting
    db = get_database()
    shared_conversation_id = conversation_id

    # If it's not a shared conversation_id, get it from the database
    if not conversation_id.startswith("conv_"):
        print(f"   🔄 Converting ObjectId to shared conversation_id...")
        try:
            conv = await db.conversations.find_one({"_id": ObjectId(conversation_id)})
            if conv:
                shared_conversation_id = conv.get("conversation_id", conversation_id)
                print(f"   ✅ Shared conversation_id: {shared_conversation_id}")
            else:
                print(f"   ❌ Conversation not found!")
        except Exception as e:
            print(f"   ❌ Error converting: {e}")

    print(f"   📍 Using conversation_id: {shared_conversation_id}")

    # Check if recipient is online and viewing this conversation
    # If yes, automatically mark the message as read
    conversations = await db.conversations.find({
        "conversation_id": shared_conversation_id
    }).to_list(length=2)

    recipient_id = None
    for conv in conversations:
        if conv.get("user_id") != sender_id:
            recipient_id = conv.get("user_id")
            break

    # Check if recipient is online AND connected to this conversation
    # CHANGED: Use Redis-based manager
    recipient_is_viewing = False
    if recipient_id:
        online_users = await redis_ws_manager.get_online_users_in_conversation(shared_conversation_id)
        recipient_is_viewing = recipient_id in online_users

    # If recipient is viewing, auto-mark as read (SYNCHRONOUS - critical operation)
    if recipient_is_viewing and recipient_id:
        try:
            from app.services.chat_service import ChatService
            chat_service = ChatService(db)

            # Mark this specific message as read
            message_id = message_data.get("message_id")
            now = datetime.utcnow()

            # CRITICAL: Wait for database update to complete
            await db.conversations.update_many(
                {
                    "conversation_id": shared_conversation_id,
                    "messages.message_id": message_id
                },
                {
                    "$set": {
                        "messages.$[elem].is_read": True,
                        "messages.$[elem].read_at": now
                    }
                },
                array_filters=[{"elem.message_id": message_id}]
            )

            # Update message data to reflect read status
            serialized_message["is_read"] = True
            serialized_message["read_at"] = now.isoformat()

            # Broadcast read receipt to sender (SYNCHRONOUS - ensure delivery)
            await broadcast_messages_read(
                conversation_id=shared_conversation_id,
                message_ids=[message_id],
                read_by_user_id=recipient_id,
                read_at=now.isoformat(),
                recipient_user_id=sender_id
            )

            print(f"📖 Auto-marked message {message_id} as read (recipient {recipient_id} is online and viewing)")
        except Exception as e:
            print(f"Error auto-marking message as read: {e}")

    # OPTIMIZED: Broadcast to all users in parallel
    import asyncio
    broadcast_tasks = []

    print(f"\n   🚀 STARTING BROADCAST:")
    print(f"   {'─'*76}")

    # 1. Broadcast to message WebSocket (uses shared conversation_id)
    print(f"   1️⃣  Broadcasting new_message to message WebSocket...")
    print(f"      Conversation: {shared_conversation_id}")
    print(f"      Exclude sender: {sender_id}")

    # CHANGED: Use Redis-based manager
    broadcast_tasks.append(
        redis_ws_manager.broadcast_to_conversation(
            shared_conversation_id,
            {
                "type": "new_message",
                "conversation_id": shared_conversation_id,
                "message": serialized_message
            },
            exclude_user_id=sender_id
        )
    )

    # 2. Update conversation list for all participants in parallel
    print(f"   2️⃣  Broadcasting conversation_updated to conversation list WebSocket...")
    if conversations:
        # Send personalized updates to each participant with their own unread_count
        for conv in conversations:
            user_id = conv.get("user_id")
            if user_id:
                # If recipient is viewing, unread_count should be 0
                unread_count = 0 if (user_id == recipient_id and recipient_is_viewing) else conv.get("unread_count", 0)

                print(f"      → User {user_id}: unread_count={unread_count}")

                # Add to parallel broadcast tasks
                # CHANGED: Use Redis-based manager for multi-worker support
                broadcast_tasks.append(
                    redis_ws_manager.send_to_user_conversations(
                        user_id,
                        {
                            "type": "conversation_updated",
                            "conversation_id": shared_conversation_id,
                            "last_message": serialized_message,
                            "unread_count": unread_count,
                            "updated_at": datetime.utcnow().isoformat()
                        }
                    )
                )
    else:
        print(f"      ⚠️  No conversations found!")

    # Execute all broadcasts in parallel (MUCH FASTER)
    print(f"   ⏳ Executing {len(broadcast_tasks)} broadcast task(s)...")
    await asyncio.gather(*broadcast_tasks, return_exceptions=True)
    print(f"   ✅ Broadcast completed!")
    print(f"{'='*80}\n")


async def broadcast_message_edited(conversation_id: str, message_id: str, new_text: str, sender_id: str):
    """Broadcast message edit to conversation participants"""
    # CHANGED: Use Redis-based manager
    await redis_ws_manager.broadcast_to_conversation(
        conversation_id,
        {
            "type": "message_edited",
            "conversation_id": conversation_id,
            "message_id": message_id,
            "new_text": new_text
        },
        exclude_user_id=sender_id
    )


async def broadcast_message_deleted(conversation_id: str, message_id: str, sender_id: str):
    """Broadcast message deletion to conversation participants"""
    # CHANGED: Use Redis-based manager
    await redis_ws_manager.broadcast_to_conversation(
        conversation_id,
        {
            "type": "message_deleted",
            "conversation_id": conversation_id,
            "message_id": message_id
        },
        exclude_user_id=sender_id
    )


async def broadcast_conversation_created(conversation_id: str, participant_ids: List[str], conversation_data: dict):
    """
    Broadcast new conversation to participants (non-blocking - runs in background)

    In bi-directional model, each user gets their own conversation document with their unread_count
    """
    print(f"🔔 broadcast_conversation_created called:")
    print(f"   Conversation ID: {conversation_id}")
    print(f"   Participant IDs: {participant_ids}")

    async def send_to_participants():
        # Get database to fetch each user's conversation document
        db = get_database()

        # Get the shared conversation_id from the conversation_data
        shared_conv_id = conversation_data.get("conversation_id")

        if not shared_conv_id:
            # Fallback: use the conversation_id parameter if not in data
            # This might be a document _id, so we need to fetch the shared conversation_id
            try:
                conv = await db.conversations.find_one({"_id": ObjectId(conversation_id)})
                if conv:
                    shared_conv_id = conv.get("conversation_id")
            except:
                pass

        # Send personalized conversation data to each participant
        for user_id in participant_ids:
            # Fetch user's own conversation document
            user_conv = await db.conversations.find_one({
                "conversation_id": shared_conv_id,
                "user_id": user_id
            })

            if user_conv:
                # Convert ObjectId to string
                user_conv["_id"] = str(user_conv["_id"])

                # Serialize datetime objects before sending
                serialized_data = serialize_for_websocket(user_conv)

                # CHANGED: Use Redis-based manager for multi-worker support
                await redis_ws_manager.send_to_user_conversations(
                    user_id,
                    {
                        "type": "new_conversation",
                        "conversation": serialized_data
                    }
                )
                print(f"   ✅ Sent new_conversation to user {user_id} with unread_count: {user_conv.get('unread_count', 0)}")
            else:
                print(f"   ⚠️  Could not find conversation document for user {user_id}")

    # Create background task (safe in async context)
    import asyncio
    try:
        asyncio.create_task(send_to_participants())
    except Exception as e:
        print(f"❌ Failed to create background task for broadcast_conversation_created: {e}")
        # Fallback: run synchronously if task creation fails
        try:
            await send_to_participants()
        except Exception as e2:
            print(f"❌ Failed to send conversation created broadcast: {e2}")


async def broadcast_conversation_updated(conversation_id: str, participant_ids: List[str], update_type: str, update_data: dict):
    """
    Broadcast conversation update to participants (non-blocking - runs in background)

    update_type can be: pin, unpin, mute, unmute, favorite, unfavorite, block, unblock, clear_chat

    CHANGED: Now uses Redis-based manager for multi-worker support
    """
    # Serialize datetime objects before sending
    serialized_data = serialize_for_websocket(update_data)

    async def send_updates():
        # Get database to fetch unread_count for each user
        db = get_database()

        # Send personalized updates to each participant with their own unread_count
        for user_id in participant_ids:
            # Fetch user's conversation document to get their unread_count
            conv = await db.conversations.find_one({
                "conversation_id": conversation_id,
                "user_id": user_id
            })

            unread_count = conv.get("unread_count", 0) if conv else 0

            # CHANGED: Use Redis-based manager for multi-worker support
            await redis_ws_manager.send_to_user_conversations(
                user_id,
                {
                    "type": "conversation_updated",
                    "conversation_id": conversation_id,
                    "update_type": update_type,
                    "unread_count": unread_count,
                    **serialized_data
                }
            )

    # Create background task (safe in async context)
    import asyncio
    try:
        asyncio.create_task(send_updates())
    except Exception as e:
        print(f"❌ Failed to create background task for broadcast_conversation_updated: {e}")
        # Fallback: run synchronously if task creation fails
        try:
            await send_updates()
        except Exception as e2:
            print(f"❌ Failed to send conversation updated broadcast: {e2}")


async def broadcast_conversation_deleted(conversation_id: str, participant_ids: List[str], delete_type: str = "unmatch"):
    """
    Broadcast conversation deletion/unmatch to participants

    CHANGED: Now uses Redis-based manager for multi-worker support
    """
    async def send_updates():
        for user_id in participant_ids:
            # CHANGED: Use Redis-based manager for multi-worker support
            await redis_ws_manager.send_to_user_conversations(
                user_id,
                {
                    "type": "conversation_deleted",
                    "conversation_id": conversation_id,
                    "delete_type": delete_type
                }
            )

    # Create background task
    import asyncio
    try:
        asyncio.create_task(send_updates())
    except Exception as e:
        print(f"❌ Failed to create background task for broadcast_conversation_deleted: {e}")
        try:
            await send_updates()
        except Exception as e2:
            print(f"❌ Failed to send conversation deleted broadcast: {e2}")


async def broadcast_messages_read(
    conversation_id: str,
    message_ids: List[str],
    read_by_user_id: str,
    read_at: str,
    recipient_user_id: str
):
    """
    Broadcast read receipt to the message sender (SYNCHRONOUS - ensures delivery)

    Args:
        conversation_id: Shared conversation_id (e.g., conv_xxx)
        message_ids: List of message IDs that were marked as read
        read_by_user_id: User ID who read the messages
        read_at: ISO timestamp when messages were read
        recipient_user_id: User ID who sent the messages (will receive the read receipt)
    """
    try:
        # Get database to update unread_count for sender
        db = get_database()

        # Get sender's conversation document to get their updated unread_count
        sender_conv = await db.conversations.find_one({
            "conversation_id": conversation_id,
            "user_id": recipient_user_id
        })

        sender_unread_count = sender_conv.get("unread_count", 0) if sender_conv else 0

        # OPTIMIZED: Send both broadcasts in parallel
        # CHANGED: Use Redis-based manager for message broadcasts
        import asyncio
        await asyncio.gather(
            # Broadcast to message WebSocket (sender will see their messages were read)
            redis_ws_manager.broadcast_to_conversation(
                conversation_id,
                {
                    "type": "messages_read",
                    "conversation_id": conversation_id,
                    "message_ids": message_ids,
                    "read_by_user_id": read_by_user_id,
                    "read_at": read_at
                },
                exclude_user_id=read_by_user_id
            ),
            # Also update conversation list for sender (to update unread_count badge)
            # CHANGED: Use Redis-based manager for multi-worker support
            redis_ws_manager.send_to_user_conversations(
                recipient_user_id,
                {
                    "type": "conversation_updated",
                    "conversation_id": conversation_id,
                    "unread_count": sender_unread_count,
                    "messages_read_by": read_by_user_id,
                    "updated_at": read_at
                }
            ),
            return_exceptions=True
        )

        print(f"📖 Broadcast read receipt: {len(message_ids)} messages read by {read_by_user_id} in {conversation_id}")
    except Exception as e:
        print(f"❌ Error broadcasting read receipts: {e}")
        import traceback
        traceback.print_exc()

