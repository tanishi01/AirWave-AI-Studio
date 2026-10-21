"""AIRWAVE AI - API: WebSocket Stream & Real-Time Interaction Hub

Handles bidirectional streaming of camera landmarks, gestures, active notes,
continuous theremin coordinates, MotionScore dynamics, and client actions.
"""

from fastapi import WebSocket, WebSocketDisconnect
from typing import List, Dict, Any, Set
import asyncio
import json


class ConnectionManager:
    """Manages active WebSocket connections."""

    def __init__(self):
        self.active_connections: Set[WebSocket] = set()

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.add(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active_connections.discard(websocket)

    async def broadcast(self, message: Dict[str, Any]):
        """Broadcast payload to all connected clients."""
        dead_connections = []
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception:
                dead_connections.append(connection)
        for dead in dead_connections:
            self.active_connections.discard(dead)


manager = ConnectionManager()
