"""
IMPROVED WebSocket Manager with:
- Connection health monitoring (ping/pong)
- Automatic dead connection cleanup
- Retry mechanism for failed broadcasts
- Better error handling and logging
- Connection state tracking
"""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query, status
from typing import Dict, List, Optional, Set
import json
import asyncio
import logging
from datetime import datetime
from bson import ObjectId
from app.core.database import get_database

logger = logging.getLogger(__name__)
router = APIRouter()


class ImprovedConnectionManager:
    def __init__(self):
        # Message connections: {conversation_id: {user_id: [websockets]}}
        self.message_connections: Dict[str, Dict[str, List[WebSocket]]] = {}
        
        # Conversation list connections: {user_id: [websockets]}
        self.conversation_connections: Dict[str, List[WebSocket]] = {}
        
        # Online users tracking
        self.online_users: Set[str] = set()
        
        # Connection health tracking: {websocket_id: last_pong_time}
        self.connection_health: Dict[int, datetime] = {}
        
        # Start background health check
        asyncio.create_task(self._health_check_loop())
    
    async def _health_check_loop(self):
        """Background task to check connection health every 30 seconds"""
        while True:
            try:
                await asyncio.sleep(30)
                await self._cleanup_dead_connections()
            except Exception as e:
                logger.error(f"Health check error: {e}")
    
    async def _cleanup_dead_connections(self):
        """Remove dead connections that haven't responded to ping"""
        logger.info("🔍 Running connection health check...")
        
        # Check message connections
        for conv_id in list(self.message_connections.keys()):
            for user_id in list(self.message_connections[conv_id].keys()):
                for ws in list(self.message_connections[conv_id][user_id]):
                    if not await self._is_connection_alive(ws):
                        logger.warning(f"Removing dead connection: user={user_id}, conv={conv_id}")
                        self.disconnect_from_messages(ws, conv_id, user_id)
        
        # Check conversation connections
        for user_id in list(self.conversation_connections.keys()):
            for ws in list(self.conversation_connections[user_id]):
                if not await self._is_connection_alive(ws):
                    logger.warning(f"Removing dead conversation connection: user={user_id}")
                    self.disconnect_from_conversations(ws, user_id)
    
    async def _is_connection_alive(self, websocket: WebSocket) -> bool:
        """Check if WebSocket connection is alive by sending ping"""
        try:
            await asyncio.wait_for(
                websocket.send_json({"type": "ping"}),
                timeout=5.0
            )
            return True
        except Exception:
            return False
    
    async def connect_to_messages(self, websocket: WebSocket, conversation_id: str, user_id: str):
        """Connect user to a specific conversation's message stream"""
        await websocket.accept()
        
        if conversation_id not in self.message_connections:
            self.message_connections[conversation_id] = {}
        
        if user_id not in self.message_connections[conversation_id]:
            self.message_connections[conversation_id][user_id] = []
        
        self.message_connections[conversation_id][user_id].append(websocket)
        self.connection_health[id(websocket)] = datetime.utcnow()
        
        # Mark user as online
        was_offline = user_id not in self.online_users
        self.online_users.add(user_id)
        
        logger.info(f"✅ User {user_id} connected to conversation {conversation_id}")
        
        # Update database in background
        if was_offline:
            asyncio.create_task(self._update_user_online_status(user_id, True))
            asyncio.create_task(self._broadcast_user_online(user_id))
    
    def disconnect_from_messages(self, websocket: WebSocket, conversation_id: str, user_id: str):
        """Disconnect user from conversation's message stream"""
        if conversation_id in self.message_connections:
            if user_id in self.message_connections[conversation_id]:
                if websocket in self.message_connections[conversation_id][user_id]:
                    self.message_connections[conversation_id][user_id].remove(websocket)
                
                # Clean up empty lists
                if not self.message_connections[conversation_id][user_id]:
                    del self.message_connections[conversation_id][user_id]
            
            # Clean up empty conversations
            if not self.message_connections[conversation_id]:
                del self.message_connections[conversation_id]
        
        # Remove from health tracking
        if id(websocket) in self.connection_health:
            del self.connection_health[id(websocket)]
        
        # Check if user is still online (has other connections)
        self._check_user_offline(user_id)
        
        logger.info(f"❌ User {user_id} disconnected from conversation {conversation_id}")
    
    async def connect_to_conversations(self, websocket: WebSocket, user_id: str):
        """Connect user to conversation list updates"""
        await websocket.accept()
        
        if user_id not in self.conversation_connections:
            self.conversation_connections[user_id] = []
        
        self.conversation_connections[user_id].append(websocket)
        self.connection_health[id(websocket)] = datetime.utcnow()
        
        # Mark user as online
        was_offline = user_id not in self.online_users
        self.online_users.add(user_id)
        
        logger.info(f"✅ User {user_id} connected to conversation list")
        
        # Update database in background
        if was_offline:
            asyncio.create_task(self._update_user_online_status(user_id, True))
            asyncio.create_task(self._broadcast_user_online(user_id))

    def disconnect_from_conversations(self, websocket: WebSocket, user_id: str):
        """Disconnect user from conversation list"""
        if user_id in self.conversation_connections:
            if websocket in self.conversation_connections[user_id]:
                self.conversation_connections[user_id].remove(websocket)

            # Clean up empty lists
            if not self.conversation_connections[user_id]:
                del self.conversation_connections[user_id]

        # Remove from health tracking
        if id(websocket) in self.connection_health:
            del self.connection_health[id(websocket)]

        # Check if user is still online
        self._check_user_offline(user_id)

        logger.info(f"❌ User {user_id} disconnected from conversation list")

    def _check_user_offline(self, user_id: str):
        """Check if user should be marked offline (no active connections)"""
        # Check if user has any active connections
        has_message_connections = any(
            user_id in users
            for users in self.message_connections.values()
        )
        has_conversation_connections = user_id in self.conversation_connections

        if not has_message_connections and not has_conversation_connections:
            # User is completely offline
            if user_id in self.online_users:
                self.online_users.remove(user_id)
                asyncio.create_task(self._update_user_online_status(user_id, False))
                asyncio.create_task(self._broadcast_user_offline(user_id))

    async def _update_user_online_status(self, user_id: str, is_online: bool):
        """Update user's online status in database"""
        try:
            db = get_database()
            await db.users.update_one(
                {"_id": ObjectId(user_id)},
                {
                    "$set": {
                        "is_online": is_online,
                        "last_seen": datetime.utcnow()
                    }
                }
            )
            logger.info(f"✅ Updated online status for user {user_id}: {is_online}")
        except Exception as e:
            logger.error(f"❌ Failed to update online status for user {user_id}: {e}")

    async def _broadcast_user_online(self, user_id: str):
        """Broadcast user online event to their contacts"""
        try:
            db = get_database()
            # Find all conversations where this user is a participant
            conversations = await db.conversations.find(
                {"other_user_id": user_id}
            ).to_list(length=None)

            # Get unique user IDs who should be notified
            notify_user_ids = set()
            for conv in conversations:
                notify_user_ids.add(conv["user_id"])

            # Broadcast to all contacts
            for contact_id in notify_user_ids:
                await self.send_to_user_conversations(contact_id, {
                    "type": "user_online",
                    "user_id": user_id,
                    "timestamp": datetime.utcnow().isoformat()
                })

            logger.info(f"✅ Broadcasted online status for user {user_id} to {len(notify_user_ids)} contacts")
        except Exception as e:
            logger.error(f"❌ Failed to broadcast online status: {e}")

    async def _broadcast_user_offline(self, user_id: str):
        """Broadcast user offline event to their contacts"""
        try:
            db = get_database()
            # Find all conversations where this user is a participant
            conversations = await db.conversations.find(
                {"other_user_id": user_id}
            ).to_list(length=None)

            # Get unique user IDs who should be notified
            notify_user_ids = set()
            for conv in conversations:
                notify_user_ids.add(conv["user_id"])

            # Broadcast to all contacts
            last_seen = datetime.utcnow().isoformat()
            for contact_id in notify_user_ids:
                await self.send_to_user_conversations(contact_id, {
                    "type": "user_offline",
                    "user_id": user_id,
                    "last_seen": last_seen
                })

            logger.info(f"✅ Broadcasted offline status for user {user_id} to {len(notify_user_ids)} contacts")
        except Exception as e:
            logger.error(f"❌ Failed to broadcast offline status: {e}")

    async def broadcast_to_conversation(
        self,
        conversation_id: str,
        message: dict,
        exclude_user_id: Optional[str] = None,
        max_retries: int = 3
    ):
        """
        Broadcast message to all users in conversation with retry logic

        Args:
            conversation_id: Conversation ID
            message: Message to broadcast
            exclude_user_id: User ID to exclude from broadcast
            max_retries: Maximum number of retries for failed sends
        """
        if conversation_id not in self.message_connections:
            logger.warning(f"No connections for conversation {conversation_id}")
            return

        failed_sends = []

        for user_id, connections in self.message_connections[conversation_id].items():
            if user_id != exclude_user_id:
                for websocket in connections:
                    success = await self._send_with_retry(websocket, message, max_retries)
                    if not success:
                        failed_sends.append((user_id, websocket))

        # Clean up failed connections
        for user_id, websocket in failed_sends:
            logger.warning(f"Removing failed connection: user={user_id}, conv={conversation_id}")
            self.disconnect_from_messages(websocket, conversation_id, user_id)

    async def send_to_user_conversations(self, user_id: str, message: dict, max_retries: int = 3):
        """Send update to user's conversation list connections with retry"""
        if user_id not in self.conversation_connections:
            logger.debug(f"User {user_id} not connected to conversation list")
            return

        failed_sends = []

        for websocket in self.conversation_connections[user_id]:
            success = await self._send_with_retry(websocket, message, max_retries)
            if not success:
                failed_sends.append(websocket)

        # Clean up failed connections
        for websocket in failed_sends:
            logger.warning(f"Removing failed conversation connection: user={user_id}")
            self.disconnect_from_conversations(websocket, user_id)

    async def _send_with_retry(self, websocket: WebSocket, message: dict, max_retries: int) -> bool:
        """
        Send message with retry logic

        Returns:
            bool: True if sent successfully, False if all retries failed
        """
        for attempt in range(max_retries):
            try:
                await asyncio.wait_for(
                    websocket.send_json(message),
                    timeout=5.0
                )
                return True
            except asyncio.TimeoutError:
                logger.warning(f"Send timeout (attempt {attempt + 1}/{max_retries})")
                if attempt < max_retries - 1:
                    await asyncio.sleep(0.1 * (attempt + 1))  # Exponential backoff
            except Exception as e:
                logger.error(f"Send failed (attempt {attempt + 1}/{max_retries}): {e}")
                return False

        return False

    def is_user_online(self, user_id: str) -> bool:
        """Check if user is online"""
        return user_id in self.online_users

    def get_connection_stats(self) -> dict:
        """Get connection statistics for monitoring"""
        total_message_connections = sum(
            len(connections)
            for users in self.message_connections.values()
            for connections in users.values()
        )
        total_conversation_connections = sum(
            len(connections)
            for connections in self.conversation_connections.values()
        )

        return {
            "online_users": len(self.online_users),
            "message_connections": total_message_connections,
            "conversation_connections": total_conversation_connections,
            "active_conversations": len(self.message_connections)
        }


# Global improved connection manager
ws_manager_v3 = ImprovedConnectionManager()


# ==================== MONITORING ENDPOINT ====================

@router.get("/ws/stats")
async def get_websocket_stats():
    """Get WebSocket connection statistics for monitoring"""
    return ws_manager_v3.get_connection_stats()

