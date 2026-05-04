"""
WebSocket Connection Manager
"""
from typing import Dict, Set
from fastapi import WebSocket
from loguru import logger


class ConnectionManager:
    """Manage WebSocket connections"""

    def __init__(self):
        # Active connections: client_id -> WebSocket
        self.active_connections: Dict[str, WebSocket] = {}
        
        # Subscriptions
        self.group_subscriptions: Dict[int, Set[str]] = {}  # group_id -> set of client_ids
        self.conversation_subscriptions: Dict[int, Set[str]] = {}  # conversation_id -> set of client_ids

    async def connect(self, client_id: str, websocket: WebSocket):
        """Connect a new client"""
        await websocket.accept()
        self.active_connections[client_id] = websocket
        logger.info(f"Client {client_id} connected. Total connections: {len(self.active_connections)}")

    def disconnect(self, client_id: str):
        """Disconnect a client"""
        if client_id in self.active_connections:
            del self.active_connections[client_id]
            
        # Remove from all subscriptions
        for group_clients in self.group_subscriptions.values():
            group_clients.discard(client_id)
        for conv_clients in self.conversation_subscriptions.values():
            conv_clients.discard(client_id)
            
        logger.info(f"Client {client_id} disconnected. Total connections: {len(self.active_connections)}")

    def subscribe_group(self, client_id: str, group_id: int):
        """Subscribe client to group updates"""
        if group_id not in self.group_subscriptions:
            self.group_subscriptions[group_id] = set()
        self.group_subscriptions[group_id].add(client_id)
        logger.debug(f"Client {client_id} subscribed to group {group_id}")

    def subscribe_conversation(self, client_id: str, conversation_id: int):
        """Subscribe client to conversation updates"""
        if conversation_id not in self.conversation_subscriptions:
            self.conversation_subscriptions[conversation_id] = set()
        self.conversation_subscriptions[conversation_id].add(client_id)
        logger.debug(f"Client {client_id} subscribed to conversation {conversation_id}")

    async def send_personal_message(self, client_id: str, message: dict):
        """Send message to specific client"""
        if client_id in self.active_connections:
            websocket = self.active_connections[client_id]
            try:
                await websocket.send_json(message)
            except Exception as e:
                logger.error(f"Failed to send message to {client_id}: {e}")
                self.disconnect(client_id)

    async def broadcast_to_group(self, group_id: int, message: dict):
        """Broadcast message to all clients subscribed to a group"""
        if group_id in self.group_subscriptions:
            disconnected_clients = []
            for client_id in self.group_subscriptions[group_id]:
                if client_id in self.active_connections:
                    try:
                        await self.active_connections[client_id].send_json(message)
                    except Exception as e:
                        logger.error(f"Failed to broadcast to {client_id}: {e}")
                        disconnected_clients.append(client_id)
            
            # Clean up disconnected clients
            for client_id in disconnected_clients:
                self.disconnect(client_id)

    async def broadcast_to_conversation(self, conversation_id: int, message: dict):
        """Broadcast message to all clients subscribed to a conversation"""
        if conversation_id in self.conversation_subscriptions:
            disconnected_clients = []
            for client_id in self.conversation_subscriptions[conversation_id]:
                if client_id in self.active_connections:
                    try:
                        await self.active_connections[client_id].send_json(message)
                    except Exception as e:
                        logger.error(f"Failed to broadcast to {client_id}: {e}")
                        disconnected_clients.append(client_id)
            
            # Clean up disconnected clients
            for client_id in disconnected_clients:
                self.disconnect(client_id)

    async def broadcast_all(self, message: dict):
        """Broadcast message to all connected clients"""
        disconnected_clients = []
        for client_id, websocket in self.active_connections.items():
            try:
                await websocket.send_json(message)
            except Exception as e:
                logger.error(f"Failed to broadcast to {client_id}: {e}")
                disconnected_clients.append(client_id)
        
        # Clean up disconnected clients
        for client_id in disconnected_clients:
            self.disconnect(client_id)
