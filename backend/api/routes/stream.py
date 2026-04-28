import json
import base64
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from typing import List
from core import get_current_user

router = APIRouter(prefix="/stream", tags=["Stream"])


class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, message: dict):
        disconnected = []
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except:
                disconnected.append(connection)
        for conn in disconnected:
            self.disconnect(conn)


manager = ConnectionManager()


@router.websocket("/ws/feed")
async def websocket_feed(websocket: WebSocket):
    """WebSocket endpoint for streaming frames and recognition events."""
    await manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            message = json.loads(data)
            
            if message.get("type") == "frame":
                response = {
                    "type": "frame_received",
                    "timestamp": message.get("timestamp")
                }
                await websocket.send_json(response)
            
            elif message.get("type") == "recognition_event":
                response = {
                    "type": "recognition_logged",
                    "user_id": message.get("user_id"),
                    "confidence": message.get("confidence")
                }
                await websocket.send_json(response)
                
                await manager.broadcast({
                    "type": "user_recognized",
                    "user_id": message.get("user_id"),
                    "confidence": message.get("confidence"),
                    "name": message.get("name")
                })
                
    except WebSocketDisconnect:
        manager.disconnect(websocket)