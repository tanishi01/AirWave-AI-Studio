"""Free web host entry point. No device capture or shared user recordings."""
import asyncio
import tempfile
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from app.api import routes
from app.storage.database import init_database
from app.diagnostics.evaluation import VisionLabEvaluator
from app.gestures.classifier import GestureMLClassifier
from app.music.motion_score import MotionScoreTracker

init_database()
app = FastAPI()
classifier = GestureMLClassifier()
report = VisionLabEvaluator(classifier).run_benchmark()
for route in routes.router.routes:
    if route.path in {"/api/presets", "/api/exercises", "/api/exercises/score", "/api/progressions"}:
        app.add_api_route(route.path, route.endpoint, methods=list(route.methods))

@app.get("/api/scales")
def scales(root: str="C", scale_type: str="major"):
    return routes.list_scales(root, scale_type)

@app.get("/api/status")
def status():
    return {"status":"ok", "camera":{"is_running":False,"source":"browser"}}

@app.post("/api/visionlab/evaluate")
def evaluate():
    return report

@app.websocket("/ws/stream")
async def stream(ws: WebSocket):
    if ws.headers.get("origin") not in {"https://"+ws.headers["host"],"http://"+ws.headers["host"],"https://airwave-ai-studio.vercel.app"}:
        return await ws.close()
    await ws.accept()
    tracker = MotionScoreTracker()
    try:
        while True:
            data = await ws.receive_json()
            if data.get("action") == "set_motionscore_preset":
                tracker.set_preset(data["preset_id"])
            elif data.get("action") == "motion":
                hand = data["hand"]
                if len(hand) != 21:
                    return await ws.close(1008)
                gesture, confidence = classifier.predict(hand)
                await ws.send_json({"type":"motion", "motionscore":tracker.update(hand[8]),
                                    "gesture":gesture,"confidence":float(confidence)})
    except WebSocketDisconnect:
        pass

class Event(BaseModel):
    timestamp: float = Field(ge=0, le=120)
    type: Literal["note_on","note_off","theremin_update"]
    note: int = Field(default=60,ge=0,le=127)
    velocity: float = Field(default=.8,ge=0,le=1)
    freq: float = Field(default=440,ge=1,le=22000)
    amplitude: float = Field(default=0,ge=0,le=1)
    is_muted: bool = False

lock = asyncio.Lock()

def convert(fmt, events):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder)/("session."+fmt)
        export = routes.export_session_to_wav if fmt=="wav" else routes.export_session_to_midi_file
        if not export([e.model_dump() for e in events], str(path)):
            raise HTTPException(422,"No playable events")
        return Response(path.read_bytes(), media_type="audio/"+fmt)

@app.post("/api/export/{fmt}")
async def sound(fmt: Literal["wav","midi"], events: list[Event]):
    if not 1 <= len(events) <= 6000:
        raise HTTPException(422,"Invalid recording length")
    if lock.locked():
        raise HTTPException(429,"Another export is running")
    async with lock:
        return await asyncio.to_thread(convert, fmt, events)

app.mount("/", StaticFiles(directory="web/dist", html=True))
