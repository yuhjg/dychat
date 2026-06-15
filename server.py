import asyncio
import websockets
import json
import logging
from typing import Dict, List, Set, Optional
from dataclasses import dataclass, asdict
import uuid

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class User:
    id: str
    username: str
    websocket: websockets.WebSocketServerProtocol
    current_group: Optional[str] = None


@dataclass
class Group:
    id: str
    name: str
    members: Set[str]


class ChatServer:
    def __init__(self):
        self.users: Dict[str, User] = {}
        self.groups: Dict[str, Group] = {}
        self.forward_url: Optional[str] = None
        
        self._init_default_groups()
    
    def _init_default_groups(self):
        default_group = Group(
            id="general",
            name="General",
            members=set()
        )
        self.groups["general"] = default_group
    
    async def register_user(self, websocket: websockets.WebSocketServerProtocol, username: str) -> User:
        user_id = str(uuid.uuid4())
        user = User(
            id=user_id,
            username=username,
            websocket=websocket
        )
        self.users[user_id] = user
        logger.info(f"User registered: {username} (ID: {user_id})")
        return user
    
    async def unregister_user(self, user: User):
        if user.id in self.users:
            del self.users[user.id]
            if user.current_group:
                await self.leave_group(user, user.current_group)
            logger.info(f"User unregistered: {user.username}")
    
    async def join_group(self, user: User, group_id: str):
        if group_id not in self.groups:
            group = Group(
                id=group_id,
                name=group_id,
                members=set()
            )
            self.groups[group_id] = group
        
        if user.current_group and user.current_group != group_id:
            await self.leave_group(user, user.current_group)
        
        self.groups[group_id].members.add(user.id)
        user.current_group = group_id
        logger.info(f"User {user.username} joined group {group_id}")
        
        await self.send_message_to_user(
            user,
            "system",
            f"You have joined group {self.groups[group_id].name}"
        )
        
        await self.broadcast_to_group(
            group_id,
            "system",
            f"{user.username} has joined the group",
            exclude_user=user
        )
    
    async def leave_group(self, user: User, group_id: str):
        if group_id in self.groups and user.id in self.groups[group_id].members:
            self.groups[group_id].members.remove(user.id)
            if not self.groups[group_id].members and group_id != "general":
                del self.groups[group_id]
            logger.info(f"User {user.username} left group {group_id}")
    
    async def send_message_to_user(self, target_user: User, sender: str, content: str):
        message = {
            "type": "message",
            "sender": sender,
            "content": content,
            "timestamp": asyncio.get_event_loop().time()
        }
        try:
            await target_user.websocket.send(json.dumps(message))
        except Exception as e:
            logger.error(f"Error sending message to {target_user.username}: {e}")
    
    async def broadcast_to_group(self, group_id: str, sender: str, content: str, exclude_user: Optional[User] = None):
        if group_id not in self.groups:
            return
        
        logger.info(f"Broadcasting to group {group_id} from {sender}: {content[:50]}...")
        
        message = {
            "type": "message",
            "sender": sender,
            "group_id": group_id,
            "content": content,
            "timestamp": asyncio.get_event_loop().time()
        }
        
        group = self.groups[group_id]
        tasks = []
        for user_id in group.members:
            if user_id in self.users:
                user = self.users[user_id]
                if exclude_user and user.id == exclude_user.id:
                    continue
                tasks.append(self._safe_send(user.websocket, json.dumps(message)))
        
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
    
    async def _safe_send(self, websocket, message):
        try:
            await websocket.send(message)
        except Exception as e:
            logger.error(f"Error sending message: {e}")
    
    async def handle_message(self, user: User, message_dict: dict):
        msg_type = message_dict.get("type")
        
        if msg_type == "join":
            group_id = message_dict.get("group_id", "general")
            await self.join_group(user, group_id)
        
        elif msg_type == "message":
            content = message_dict.get("content", "")
            if user.current_group:
                await self.broadcast_to_group(user.current_group, user.username, content)
            else:
                await self.send_message_to_user(user, "system", "Please join a group first")
        
        elif msg_type == "list_groups":
            groups_list = [{"id": g.id, "name": g.name} for g in self.groups.values()]
            response = {
                "type": "groups_list",
                "groups": groups_list
            }
            await user.websocket.send(json.dumps(response))
    
    async def handle_connection(self, websocket: websockets.WebSocketServerProtocol, path: str):
        user: Optional[User] = None
        try:
            async for message in websocket:
                try:
                    message_dict = json.loads(message)
                    if not user and message_dict.get("type") == "login":
                        username = message_dict.get("username", "Anonymous")
                        user = await self.register_user(websocket, username)
                        
                        response = {
                            "type": "login_success",
                            "user_id": user.id,
                            "username": user.username
                        }
                        await websocket.send(json.dumps(response))
                        
                        await self.join_group(user, "general")
                    elif user:
                        await self.handle_message(user, message_dict)
                except json.JSONDecodeError:
                    logger.error(f"Invalid JSON message: {message}")
        
        except websockets.exceptions.ConnectionClosed:
            logger.info("Connection closed")
        finally:
            if user:
                await self.unregister_user(user)


async def main():
    server = ChatServer()
    async with websockets.serve(server.handle_connection, "0.0.0.0", 8765):
        logger.info("WebSocket server started on ws://0.0.0.0:8765")
        await asyncio.Future()


if __name__ == "__main__":
    asyncio.run(main())
