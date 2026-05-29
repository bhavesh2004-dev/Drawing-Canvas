import asyncio
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from backend.services.drawing_engine import DrawingEngine

router = APIRouter()
engine = DrawingEngine()


@router.websocket("/ws/drawing")
async def drawing_stream(websocket: WebSocket) -> None:
    await websocket.accept()
    try:
        while True:
            payload: dict[str, Any] = await websocket.receive_json()
            frame_data = payload.get("frame")
            if not frame_data:
                await websocket.send_json({"type": "error", "message": "Missing frame"})
                continue

            result = engine.process_frame(frame_data)
            await websocket.send_json({"type": "gesture", **result})

            # Yield to event loop; prevents websocket starvation under load.
            await asyncio.sleep(0)
    except WebSocketDisconnect:
        return
