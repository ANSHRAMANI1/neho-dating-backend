from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends, Query, status
from typing import Dict, Any, List, Optional
import json
from datetime import datetime
from app.core.database import get_database
from app.services.chat_service import ChatService


router = APIRouter()


# Connection manager to handle WebSocket connections
class ConnectionManager:
    def __init__(self):
        # Store active connections: {user_id: [websocket1, websocket2, ...]}
        self.active_connections: Dict[str, List[WebSocket]] = {}
    
    async def connect(self, websocket: WebSocket, user_id: str):
        """Connect a user's WebSocket"""
        await websocket.accept()
        if user_id not in self.active_connections:
            self.active_connections[user_id] = []
        self.active_connections[user_id].append(websocket)
        
        # Update user online status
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
    
    def disconnect(self, websocket: WebSocket, user_id: str):
        """Disconnect a user's WebSocket"""
        if user_id in self.active_connections:
            if websocket in self.active_connections[user_id]:
                self.active_connections[user_id].remove(websocket)
            
            # If no more connections, mark user as offline
            if not self.active_connections[user_id]:
                del self.active_connections[user_id]
                
                # Update user offline status
                db = get_database()
                import asyncio
                asyncio.create_task(
                    db.users.update_one(
                        {"_id": user_id},
                        {
                            "$set": {
                                "is_online": False,
                                "last_seen": datetime.utcnow()
                            }
                        }
                    )
                )
    
    async def send_personal_message(self, message: dict, user_id: str):
        """Send message to a specific user (all their connections)"""
        if user_id in self.active_connections:
            for connection in self.active_connections[user_id]:
                try:
                    await connection.send_json(message)
                except Exception as e:
                    print(f"Error sending message to {user_id}: {str(e)}")
    
    async def broadcast_to_conversation(self, message: dict, conversation_id: str, exclude_user_id: Optional[str] = None):
        """Broadcast message to all users in a conversation"""
        db = get_database()
        chat_service = ChatService(db)
        
        # Get conversation participants
        conversation = await db.conversations.find_one({"_id": conversation_id})
        if not conversation:
            return
        
        participant_ids = [p["user_id"] for p in conversation["participants"]]
        
        # Send to all participants except excluded user
        for user_id in participant_ids:
            if user_id != exclude_user_id:
                await self.send_personal_message(message, user_id)
    
    def is_user_online(self, user_id: str) -> bool:
        """Check if user is online"""
        return user_id in self.active_connections


# Global connection manager
manager = ConnectionManager()


@router.websocket("/ws")
async def websocket_endpoint(
    websocket: WebSocket,
    token: str = Query(..., description="JWT access token")
):
    """
    WebSocket endpoint for real-time chat
    
    **Connection:**
    ```
    ws://localhost:8000/api/v1/chat/ws?token=YOUR_JWT_TOKEN
    ```
    
    **Message Types (Client -> Server):**
    
    1. **typing** - User is typing
    ```json
    {
        "type": "typing",
        "conversation_id": "conv_id",
        "is_typing": true
    }
    ```
    
    2. **read_receipt** - Mark messages as read
    ```json
    {
        "type": "read_receipt",
        "conversation_id": "conv_id",
        "message_id": "msg_id"
    }
    ```
    
    3. **ping** - Keep connection alive
    ```json
    {
        "type": "ping"
    }
    ```
    
    **Message Types (Server -> Client):**
    
    1. **new_message** - New message received
    ```json
    {
        "type": "new_message",
        "conversation_id": "conv_id",
        "message": {...}
    }
    ```
    
    2. **message_edited** - Message was edited
    ```json
    {
        "type": "message_edited",
        "message_id": "msg_id",
        "new_text": "..."
    }
    ```
    
    3. **message_deleted** - Message was deleted
    ```json
    {
        "type": "message_deleted",
        "message_id": "msg_id",
        "delete_type": "delete_for_everyone"
    }
    ```
    
    4. **typing** - Other user is typing
    ```json
    {
        "type": "typing",
        "conversation_id": "conv_id",
        "user_id": "user_id",
        "user_name": "John",
        "is_typing": true
    }
    ```
    
    5. **read_receipt** - Message was read
    ```json
    {
        "type": "read_receipt",
        "conversation_id": "conv_id",
        "message_id": "msg_id",
        "user_id": "user_id",
        "read_at": "2024-01-01T00:00:00"
    }
    ```
    
    6. **user_online** - User came online
    ```json
    {
        "type": "user_online",
        "user_id": "user_id"
    }
    ```
    
    7. **user_offline** - User went offline
    ```json
    {
        "type": "user_offline",
        "user_id": "user_id",
        "last_seen": "2024-01-01T00:00:00"
    }
    ```
    
    8. **pong** - Response to ping
    ```json
    {
        "type": "pong"
    }
    ```
    """
    
    # Verify token and get user
    from app.core.security import verify_token
    
    try:
        payload = verify_token(token)
        user_id = payload.get("sub")
        
        if not user_id:
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return
    except Exception as e:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    
    # Connect user
    await manager.connect(websocket, user_id)
    
    # Send connection success message
    await websocket.send_json({
        "type": "connected",
        "user_id": user_id,
        "message": "Connected successfully"
    })
    
    try:
        while True:
            # Receive message from client
            data = await websocket.receive_text()
            message = json.loads(data)
            
            message_type = message.get("type")
            
            if message_type == "typing":
                # Broadcast typing indicator to conversation
                conversation_id = message.get("conversation_id")
                is_typing = message.get("is_typing", True)
                
                db = get_database()
                user = await db.users.find_one({"_id": user_id})
                
                await manager.broadcast_to_conversation(
                    {
                        "type": "typing",
                        "conversation_id": conversation_id,
                        "user_id": user_id,
                        "user_name": user.get("name") if user else "User",
                        "is_typing": is_typing
                    },
                    conversation_id,
                    exclude_user_id=user_id
                )
            
            elif message_type == "read_receipt":
                # Broadcast read receipt to conversation
                conversation_id = message.get("conversation_id")
                message_id = message.get("message_id")
                
                await manager.broadcast_to_conversation(
                    {
                        "type": "read_receipt",
                        "conversation_id": conversation_id,
                        "message_id": message_id,
                        "user_id": user_id,
                        "read_at": datetime.utcnow().isoformat()
                    },
                    conversation_id,
                    exclude_user_id=user_id
                )
            
            elif message_type == "ping":
                # Respond with pong
                await websocket.send_json({"type": "pong"})
    
    except WebSocketDisconnect:
        manager.disconnect(websocket, user_id)
    except Exception as e:
        print(f"WebSocket error for user {user_id}: {str(e)}")
        manager.disconnect(websocket, user_id)


# Helper function to broadcast new message (call this from chat endpoints)
async def broadcast_new_message(conversation_id: str, message: dict, sender_id: str):
    """Broadcast new message to all participants"""
    await manager.broadcast_to_conversation(
        {
            "type": "new_message",
            "conversation_id": conversation_id,
            "message": message
        },
        conversation_id,
        exclude_user_id=sender_id
    )


async def broadcast_message_edited(conversation_id: str, message_id: str, new_text: str):
    """Broadcast message edit to all participants"""
    await manager.broadcast_to_conversation(
        {
            "type": "message_edited",
            "conversation_id": conversation_id,
            "message_id": message_id,
            "new_text": new_text
        },
        conversation_id
    )


async def broadcast_message_deleted(conversation_id: str, message_id: str, delete_type: str):
    """Broadcast message deletion to all participants"""
    await manager.broadcast_to_conversation(
        {
            "type": "message_deleted",
            "conversation_id": conversation_id,
            "message_id": message_id,
            "delete_type": delete_type
        },
        conversation_id
    )

