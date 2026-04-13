"""
Redis-based WebSocket Connection Manager

This manager stores WebSocket connection metadata in Redis to support
multiple FastAPI workers/instances. The actual WebSocket objects are
stored in-memory per worker, but connection tracking is shared via Redis.

Architecture:
- Redis stores: conversation_id -> set of (worker_id, user_id) tuples
- Each worker maintains: local WebSocket connections
- Broadcasting: Publish to Redis pub/sub, all workers receive and send to their local connections
"""

import json
import asyncio
import socket
from typing import Dict, List, Set, Optional
from fastapi import WebSocket
from datetime import datetime
from app.core.redis_client import redis_client


class RedisWebSocketManager:
    """WebSocket manager with Redis-based connection tracking"""
    
    def __init__(self):
        # Local in-memory storage (per worker)
        self.message_connections: Dict[str, Dict[str, List[WebSocket]]] = {}
        self.conversation_connections: Dict[str, List[WebSocket]] = {}
        self.online_users: Set[str] = set()
        
        # Worker identification
        self.worker_id = f"{socket.gethostname()}_{id(self)}"
        
        # Redis pub/sub
        self.pubsub = None
        self.pubsub_task = None
        
        print(f"🔧 RedisWebSocketManager initialized with worker_id: {self.worker_id}")
    
    async def start_pubsub(self):
        """Start Redis pub/sub listener for broadcasts"""
        if not redis_client.enabled or not redis_client.client:
            print("⚠️  Redis not available, pub/sub disabled")
            return
        
        try:
            self.pubsub = redis_client.client.pubsub()
            await self.pubsub.subscribe("websocket:broadcast")
            
            # Start background task to listen for messages
            self.pubsub_task = asyncio.create_task(self._pubsub_listener())
            print(f"✅ Redis pub/sub started for worker {self.worker_id}")
        except Exception as e:
            print(f"❌ Failed to start Redis pub/sub: {e}")
    
    async def stop_pubsub(self):
        """Stop Redis pub/sub listener"""
        if self.pubsub_task:
            self.pubsub_task.cancel()
        if self.pubsub:
            await self.pubsub.unsubscribe("websocket:broadcast")
            await self.pubsub.close()
    
    async def _pubsub_listener(self):
        """Background task to listen for Redis pub/sub messages"""
        try:
            async for message in self.pubsub.listen():
                if message["type"] == "message":
                    try:
                        data = json.loads(message["data"])
                        broadcast_type = data.get("broadcast_type", "conversation")

                        if broadcast_type == "conversation":
                            await self._handle_broadcast_message(data)
                        elif broadcast_type == "conversation_update":
                            await self._handle_conversation_update_message(data)
                    except Exception as e:
                        print(f"Error handling pub/sub message: {e}")
        except asyncio.CancelledError:
            pass
        except Exception as e:
            print(f"Pub/sub listener error: {e}")

    async def _handle_broadcast_message(self, data: dict):
        """Handle broadcast message from Redis pub/sub (for message conversations)"""
        conversation_id = data.get("conversation_id")
        message = data.get("message")
        exclude_user_id = data.get("exclude_user_id")

        # Send to local connections for this conversation
        if conversation_id in self.message_connections:
            for user_id, connections in self.message_connections[conversation_id].items():
                if user_id != exclude_user_id:
                    for websocket in connections:
                        try:
                            await websocket.send_json(message)
                        except Exception as e:
                            print(f"Error sending to local connection: {e}")

    async def _handle_conversation_update_message(self, data: dict):
        """Handle conversation update broadcast from Redis pub/sub (for conversation list)"""
        user_id = data.get("user_id")
        message = data.get("message")

        # Send to local connections for this user's conversation list
        if user_id in self.conversation_connections:
            for websocket in self.conversation_connections[user_id]:
                try:
                    await websocket.send_json(message)
                    print(f"   📤 [Redis] Sent {message.get('type')} to user {user_id} conversation list")
                except Exception as e:
                    print(f"   ❌ [Redis] Error sending to user {user_id} conversations: {e}")
    
    # ==================== CONNECTION MANAGEMENT ====================
    
    async def connect_to_messages(self, websocket: WebSocket, conversation_id: str, user_id: str):
        """Connect user to a specific conversation's message stream"""
        print(f"\n🟢 REDIS CONNECT_TO_MESSAGES")
        print(f"   Worker: {self.worker_id}")
        print(f"   User: {user_id}")
        print(f"   Conversation: {conversation_id}")
        
        await websocket.accept()
        
        # Store in local memory
        if conversation_id not in self.message_connections:
            self.message_connections[conversation_id] = {}
        
        if user_id not in self.message_connections[conversation_id]:
            self.message_connections[conversation_id][user_id] = []
        
        self.message_connections[conversation_id][user_id].append(websocket)
        self.online_users.add(user_id)
        
        # Register in Redis
        if redis_client.enabled:
            try:
                # Add to Redis set: conversation:{conv_id}:connections
                connection_key = f"websocket:conversation:{conversation_id}:connections"
                connection_value = f"{self.worker_id}:{user_id}"
                await redis_client.client.sadd(connection_key, connection_value)
                await redis_client.client.expire(connection_key, 3600)  # 1 hour TTL
                
                # Track user's worker
                user_worker_key = f"websocket:user:{user_id}:worker"
                await redis_client.client.set(user_worker_key, self.worker_id, ex=3600)
                
                print(f"   ✅ Registered in Redis: {connection_value}")
            except Exception as e:
                print(f"   ⚠️  Redis registration failed: {e}")
        
        print(f"   📊 Local connections: {list(self.message_connections[conversation_id].keys())}")
    
    async def disconnect_from_messages(self, websocket: WebSocket, conversation_id: str, user_id: str):
        """Disconnect user from conversation's message stream"""
        print(f"\n🔴 REDIS DISCONNECT_FROM_MESSAGES")
        print(f"   Worker: {self.worker_id}")
        print(f"   User: {user_id}")
        print(f"   Conversation: {conversation_id}")
        
        # Remove from local memory
        if conversation_id in self.message_connections:
            if user_id in self.message_connections[conversation_id]:
                if websocket in self.message_connections[conversation_id][user_id]:
                    self.message_connections[conversation_id][user_id].remove(websocket)
                
                if not self.message_connections[conversation_id][user_id]:
                    del self.message_connections[conversation_id][user_id]
            
            if not self.message_connections[conversation_id]:
                del self.message_connections[conversation_id]
        
        # Remove from Redis
        if redis_client.enabled:
            try:
                connection_key = f"websocket:conversation:{conversation_id}:connections"
                connection_value = f"{self.worker_id}:{user_id}"
                await redis_client.client.srem(connection_key, connection_value)
                print(f"   ✅ Removed from Redis: {connection_value}")
            except Exception as e:
                print(f"   ⚠️  Redis removal failed: {e}")

    async def connect_to_conversations(self, websocket: WebSocket, user_id: str):
        """Connect user to conversation list stream"""
        print(f"\n🟢 REDIS CONNECT_TO_CONVERSATIONS")
        print(f"   Worker: {self.worker_id}")
        print(f"   User: {user_id}")

        await websocket.accept()

        # Store in local memory
        if user_id not in self.conversation_connections:
            self.conversation_connections[user_id] = []

        self.conversation_connections[user_id].append(websocket)
        self.online_users.add(user_id)

        # Register in Redis
        if redis_client.enabled:
            try:
                # Track which workers have connections for this user
                connection_key = f"websocket:user:{user_id}:conversation_workers"
                await redis_client.client.sadd(connection_key, self.worker_id)
                await redis_client.client.expire(connection_key, 3600)  # 1 hour TTL

                print(f"   ✅ Registered in Redis: user {user_id} on worker {self.worker_id}")
            except Exception as e:
                print(f"   ⚠️  Redis registration failed: {e}")

        # Update user online status in database (background task)
        from app.core.database import get_database

        async def update_online_status():
            try:
                db = get_database()
                await db.users.update_one(
                    {"_id": user_id},
                    {
                        "$set": {
                            "is_online": True,
                            "last_seen": datetime.utcnow()
                        }
                    }
                )
            except Exception as e:
                print(f"   ⚠️  Failed to update online status: {e}")

        asyncio.create_task(update_online_status())

        print(f"   📊 Local connections: {len(self.conversation_connections[user_id])}")

    def disconnect_from_conversations(self, websocket: WebSocket, user_id: str):
        """Disconnect user from conversation list stream"""
        print(f"\n🔴 REDIS DISCONNECT_FROM_CONVERSATIONS")
        print(f"   Worker: {self.worker_id}")
        print(f"   User: {user_id}")

        # Remove from local memory
        if user_id in self.conversation_connections:
            if websocket in self.conversation_connections[user_id]:
                self.conversation_connections[user_id].remove(websocket)

            if not self.conversation_connections[user_id]:
                del self.conversation_connections[user_id]

                # Remove from Redis if no more connections for this user on this worker
                if redis_client.enabled:
                    async def cleanup_redis():
                        try:
                            connection_key = f"websocket:user:{user_id}:conversation_workers"
                            await redis_client.client.srem(connection_key, self.worker_id)
                            print(f"   ✅ Removed from Redis: user {user_id} on worker {self.worker_id}")
                        except Exception as e:
                            print(f"   ⚠️  Redis removal failed: {e}")

                    asyncio.create_task(cleanup_redis())

        # Check if user is still online
        self._check_user_offline(user_id)

    def _check_user_offline(self, user_id: str):
        """Check if user should be marked as offline"""
        # User is offline if they have no connections
        has_message_connections = any(
            user_id in users for users in self.message_connections.values()
        )
        has_conversation_connections = user_id in self.conversation_connections

        if not has_message_connections and not has_conversation_connections:
            self.online_users.discard(user_id)

            # Update database (background task)
            from app.core.database import get_database

            async def update_offline_status():
                try:
                    db = get_database()
                    await db.users.update_one(
                        {"_id": user_id},
                        {
                            "$set": {
                                "is_online": False,
                                "last_seen": datetime.utcnow()
                            }
                        }
                    )
                    print(f"   ✅ User {user_id} marked as offline")
                except Exception as e:
                    print(f"   ⚠️  Failed to update offline status: {e}")

            asyncio.create_task(update_offline_status())

    # ==================== BROADCASTING ====================

    async def broadcast_to_conversation(
        self,
        conversation_id: str,
        message: dict,
        exclude_user_id: Optional[str] = None
    ):
        """Broadcast message to all users in conversation across all workers"""
        message_type = message.get("type", "unknown")

        print(f"\n{'='*80}")
        print(f"📡 REDIS BROADCAST_TO_CONVERSATION")
        print(f"{'='*80}")
        print(f"   Worker: {self.worker_id}")
        print(f"   Message type: {message_type}")
        print(f"   Conversation: {conversation_id}")
        print(f"   Exclude user: {exclude_user_id}")

        # Check if we need to use Redis pub/sub or just local connections
        use_pubsub = False

        if redis_client.enabled:
            try:
                # Get all connections from Redis
                connection_key = f"websocket:conversation:{conversation_id}:connections"
                connections = await redis_client.client.smembers(connection_key)

                if connections:
                    print(f"   📊 Redis connections: {connections}")

                    # Check if all connections are on THIS worker
                    all_local = all(conn.startswith(f"{self.worker_id}:") for conn in connections)

                    if all_local:
                        print(f"   ✅ All connections on this worker - using local send only")
                        use_pubsub = False
                    else:
                        print(f"   🌐 Connections across multiple workers - using Redis pub/sub")
                        use_pubsub = True

                        # Publish to Redis pub/sub for all workers to receive
                        broadcast_data = {
                            "conversation_id": conversation_id,
                            "message": message,
                            "exclude_user_id": exclude_user_id
                        }
                        await redis_client.client.publish(
                            "websocket:broadcast",
                            json.dumps(broadcast_data)
                        )
                        print(f"   ✅ Published to Redis pub/sub")
                else:
                    print(f"   ⚠️  No connections in Redis for conversation {conversation_id}")
            except Exception as e:
                print(f"   ❌ Redis broadcast error: {e}")

        # Send to local connections if:
        # 1. Redis is disabled (fallback), OR
        # 2. All connections are local (no need for pub/sub)
        if not use_pubsub:
            await self._send_to_local_connections(conversation_id, message, exclude_user_id)
        else:
            print(f"   ⏭️  Skipping local send (will be handled by pub/sub listener)")

        print(f"{'='*80}\n")

    async def _send_to_local_connections(
        self,
        conversation_id: str,
        message: dict,
        exclude_user_id: Optional[str] = None
    ):
        """Send message to local WebSocket connections"""
        if conversation_id not in self.message_connections:
            print(f"   ⚠️  No local connections for conversation {conversation_id}")
            return

        message_type = message.get("type", "unknown")
        send_tasks = []
        dead_connections = []

        for user_id, connections in list(self.message_connections[conversation_id].items()):
            if user_id != exclude_user_id:
                print(f"   📤 Sending to local user {user_id} ({len(connections)} connection(s))")
                for idx, websocket in enumerate(connections):
                    async def send_to_ws(ws, msg, uid, conv_id, conn_idx):
                        try:
                            await ws.send_json(msg)
                            print(f"      ✅ Sent {message_type} to user {uid} connection #{conn_idx}")
                            return True
                        except Exception as e:
                            print(f"      ❌ Error sending to user {uid}: {e}")
                            dead_connections.append((conv_id, uid, ws))
                            return False

                    send_tasks.append(send_to_ws(websocket, message, user_id, conversation_id, idx+1))

        if send_tasks:
            results = await asyncio.gather(*send_tasks, return_exceptions=True)
            success_count = sum(1 for r in results if r is True)
            print(f"   📊 Local send results: {success_count}/{len(send_tasks)} succeeded")

        # Clean up dead connections
        for conv_id, uid, ws in dead_connections:
            await self.disconnect_from_messages(ws, conv_id, uid)

    async def send_to_user_conversations(self, user_id: str, message: dict):
        """
        Send update to user's conversation list connections (Redis-aware)

        This method supports multi-worker scenarios by using Redis pub/sub
        to broadcast conversation updates across all workers.
        """
        message_type = message.get("type", "unknown")

        print(f"\n{'='*80}")
        print(f"📡 SEND_TO_USER_CONVERSATIONS")
        print(f"{'='*80}")
        print(f"   Worker: {self.worker_id}")
        print(f"   Message type: {message_type}")
        print(f"   User ID: {user_id}")

        # Check if we need to use Redis pub/sub
        use_pubsub = False

        if redis_client.enabled and redis_client.client:
            try:
                # Check if user has connections on other workers
                connection_key = f"websocket:user:{user_id}:conversation_workers"
                workers = await redis_client.client.smembers(connection_key)

                if workers:
                    # Decode worker IDs
                    worker_ids = [w.decode() if isinstance(w, bytes) else w for w in workers]
                    print(f"   Workers with connections: {worker_ids}")

                    # Check if all connections are on this worker
                    all_local = len(worker_ids) == 1 and worker_ids[0] == self.worker_id

                    if all_local:
                        print(f"   ✅ All connections on this worker - using local send only")
                        use_pubsub = False
                    else:
                        print(f"   🌐 Connections across multiple workers - using Redis pub/sub")
                        use_pubsub = True

                        # Publish to Redis pub/sub for all workers to receive
                        broadcast_data = {
                            "broadcast_type": "conversation_update",
                            "user_id": user_id,
                            "message": message
                        }
                        await redis_client.client.publish(
                            "websocket:broadcast",
                            json.dumps(broadcast_data)
                        )
                        print(f"   ✅ Published to Redis pub/sub")
                else:
                    print(f"   ⚠️  No connections in Redis for user {user_id}")
            except Exception as e:
                print(f"   ❌ Redis check error: {e}")

        # Always send to local connections (even if using pub/sub, for immediate delivery)
        if user_id in self.conversation_connections:
            local_count = len(self.conversation_connections[user_id])
            print(f"   📤 Sending to {local_count} local connection(s)")

            for websocket in self.conversation_connections[user_id]:
                try:
                    await websocket.send_json(message)
                    print(f"   ✅ Sent {message_type} to user {user_id} conversation list")
                except Exception as e:
                    print(f"   ❌ Error sending to user {user_id} conversations: {e}")
        else:
            print(f"   ⚠️  No local connections for user {user_id}")

        print(f"{'='*80}\n")

    def is_user_online(self, user_id: str) -> bool:
        """Check if user is online (has any active connections)"""
        return user_id in self.online_users

    async def get_online_users_in_conversation(self, conversation_id: str) -> List[str]:
        """Get list of online users in a conversation"""
        if redis_client.enabled:
            try:
                connection_key = f"websocket:conversation:{conversation_id}:connections"
                connections = await redis_client.client.smembers(connection_key)
                # Extract user IDs from "worker_id:user_id" format
                user_ids = set()
                for conn in connections:
                    if ":" in conn:
                        _, user_id = conn.split(":", 1)
                        user_ids.add(user_id)
                return list(user_ids)
            except Exception as e:
                print(f"Error getting online users from Redis: {e}")

        # Fallback to local connections
        if conversation_id in self.message_connections:
            return list(self.message_connections[conversation_id].keys())
        return []


# Global Redis-based WebSocket manager
redis_ws_manager = RedisWebSocketManager()

