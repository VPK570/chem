from fastapi import WebSocket
from typing import Set
import json


class ConnectionManager:
    def __init__(self):
        self.active_connections: Set[WebSocket] = set()

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.add(websocket)

    async def disconnect(self, websocket: WebSocket):
        self.active_connections.discard(websocket)

    async def broadcast(self, data: dict):
        payload = json.dumps(data)
        disconnected = set()
        for conn in self.active_connections:
            try:
                await conn.send_text(payload)
            except Exception:
                disconnected.add(conn)
        for conn in disconnected:
            self.active_connections.discard(conn)

    async def send_history(self, websocket: WebSocket, readings: list[dict]):
        await websocket.send_json({"type": "history", "readings": readings})


manager = ConnectionManager()
