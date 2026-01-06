from fastapi import WebSocket
from typing import Dict, List
import logging

logger = logging.getLogger(__name__)

class ConnectionManager:
    def __init__(self):
        # Maps user_id to a LIST of active WebSocket connections
        self.active_connections: Dict[str, List[WebSocket]] = {}

    async def connect(self, user_id: str, websocket: WebSocket):
        await websocket.accept()
        if user_id not in self.active_connections:
            self.active_connections[user_id] = []
        self.active_connections[user_id].append(websocket)
        logger.info(f"User {user_id} connected. Total connections for user: {len(self.active_connections[user_id])}")

    def disconnect(self, user_id: str, websocket: WebSocket):
        if user_id in self.active_connections:
            if websocket in self.active_connections[user_id]:
                self.active_connections[user_id].remove(websocket)
                # Clean up the key if no more connections
                if not self.active_connections[user_id]:
                    del self.active_connections[user_id]
        logger.info(f"User {user_id} disconnected a session.")

    async def send_personal_message(self, message: dict, user_id: str):
        """Send message to all active sessions (tabs) for a specific user"""
        if user_id in self.active_connections:
            dead_connections = []
            for websocket in self.active_connections[user_id]:
                try:
                    await websocket.send_json(message)
                except Exception:
                    # Connection is likely dead
                    dead_connections.append(websocket)
            
            # Clean up dead connections found during push
            for dead in dead_connections:
                self.disconnect(user_id, dead)

    async def broadcast(self, message: dict):
        """Broadcast to every single connected user on the platform"""
        for user_id, connections in list(self.active_connections.items()):
            dead_connections = []
            for websocket in connections:
                try:
                    await websocket.send_json(message)
                except Exception:
                    dead_connections.append(websocket)
            
            for dead in dead_connections:
                self.disconnect(user_id, dead)

manager = ConnectionManager()
