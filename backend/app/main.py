import asyncio
import json
import os
from datetime import datetime
from collections import deque
from typing import List, Optional
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from app.schemas import (
    AccessInput, ControllerEvent, Decision, Reason, Direction, Method, ReviewAction
)
from app.engine import evaluate, VALID_USERS, save_users
from app.hardware import open_gate, GPIO_ENABLED
from app.logger import log_event

app = FastAPI(title="HIAS Controller Core", version="0.3.0-stable")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- In-Memory Storage ---
EVENT_HISTORY = deque(maxlen=100)
SSE_CLIENTS: List[asyncio.Queue] = []
DUPLICATE_CACHE = {}  # (user_id, device_id) -> timestamp
DUPLICATE_THRESHOLD = 0.5  # Ignore same scan within 500ms
REVIEW_QUEUE = {}  # trace_id -> ControllerEvent

SETTINGS_FILE = "data/settings.json"

def load_settings():
    os.makedirs("data", exist_ok=True)
    defaults = {
        "emergency_mode": False,
        "access_window_start": "07:00",
        "access_window_end": "21:00",
        "require_admin_approval": False
    }
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, "r") as f:
                return json.load(f)
        except:
            pass
    return defaults

def save_settings(s):
    with open(SETTINGS_FILE, "w") as f:
        json.dump(s, f, indent=4)

SYSTEM_SETTINGS = load_settings()
if not os.path.exists(SETTINGS_FILE):
    save_settings(SYSTEM_SETTINGS)


async def broadcast_event(event: ControllerEvent):
    """Push event to all connected SSE clients."""
    data = event.model_dump_json()
    for queue in SSE_CLIENTS:
        await queue.put(data)


def process_access_request(user_id: str, method: Method, device_id: str) -> Optional[ControllerEvent]:
    """Core logic for processing access requests from any source."""
    # 1. Duplicate Prevention
    now = asyncio.get_event_loop().time()
    dup_key = (user_id, device_id)
    if dup_key in DUPLICATE_CACHE:
        if now - DUPLICATE_CACHE[dup_key] < DUPLICATE_THRESHOLD:
            print(f"[IGNORING_DUPLICATE] user_id={user_id} | device_id={device_id}")
            return None
    DUPLICATE_CACHE[dup_key] = now

    # 2. Enrichment & Decision
    decision, reason, name = evaluate(user_id, SYSTEM_SETTINGS)

    # 3. Infer Direction from device_id
    direction = Direction.IN if "in" in device_id.lower() else Direction.OUT

    # 4. Build Canonical Event
    event = ControllerEvent(
        user_id=user_id,
        name=name,
        direction=direction,
        method=method,
        decision=decision,
        reason=reason,
        device_id=device_id
    )

    # 5. Trigger Hardware if ALLOWed
    if decision == Decision.ALLOW:
        open_gate(event.trace_id, event.user_id)

    # 6. Log & Store for history
    log_event(event.model_dump())
    EVENT_HISTORY.append(event)

    return event


@app.get("/health")
async def health_check():
    """
    Phase 5: Minimal Health Endpoint
    Returns service state, hardware availability, hash-chain verification status.
    """
    import requests
    
    # 1. Hardware Availability
    hw_status = "Available" if GPIO_ENABLED else "Simulated"
    
    # 2. Hash-Chain Verification (from Truth Layer)
    truth_layer_status = "Unknown"
    integrity_status = "Unknown"
    last_event_ts = "None"
    
    try:
        resp = requests.get("http://127.0.0.1:8001/logs/health", timeout=1.0)
        if resp.status_code == 200:
            data = resp.json()
            truth_layer_status = "Healthy"
            integrity_status = data.get("integrity_status", "Unknown")
            last_event_ts = data.get("last_event_timestamp", "None")
    except Exception:
        truth_layer_status = "Offline"

    return {
        "service_state": "Running",
        "hardware_availability": hw_status,
        "truth_layer_connection": truth_layer_status,
        "hash_chain_integrity": integrity_status,
        "last_successful_event_timestamp": last_event_ts,
        "version": "0.3.0-stable"
    }


@app.post("/access/event", response_model=ControllerEvent)
async def access_event(payload: AccessInput):
    """Ingest device input (RFID/FACE)."""
    event = process_access_request(payload.user_id, payload.method, payload.device_id)
    if not event:
        raise HTTPException(status_code=429, detail="Duplicate scan ignored")
    await broadcast_event(event)
    return event


@app.get("/events")
async def get_events(limit: int = 10):
    """Returns last N events for dashboard initial load."""
    return list(EVENT_HISTORY)[-limit:]


@app.get("/events/stream")
async def event_stream(request: Request):
    """SSE stream for real-time dashboard updates."""
    queue = asyncio.Queue()
    SSE_CLIENTS.append(queue)

    async def event_generator():
        try:
            while True:
                if await request.is_disconnected():
                    break
                data = await queue.get()
                yield f"data: {data}\n\n"
        except asyncio.CancelledError:
            pass
        finally:
            if queue in SSE_CLIENTS:
                SSE_CLIENTS.remove(queue)

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@app.post("/manual/override", response_model=ControllerEvent)
async def manual_override():
    """Manually trigger relay and log event."""
    event = process_access_request("S100", Method.MANUAL, "manual_console_01")
    if event:
        await broadcast_event(event)
    return event


@app.get("/settings")
async def get_settings():
    return SYSTEM_SETTINGS


@app.post("/settings")
async def update_settings(new_settings: dict):
    global SYSTEM_SETTINGS
    SYSTEM_SETTINGS.update(new_settings)
    save_settings(SYSTEM_SETTINGS)
    return SYSTEM_SETTINGS


@app.get("/system/devices")
async def get_system_devices():
    """Returns status of hardware components and internal services."""
    health = await health_check()
    
    return [
        {"name": "HIAS Controller Core", "status": "Healthy", "type": "software"},
        {"name": "Truth Layer (Logs)", "status": health["truth_layer_connection"], "integrity": health["hash_chain_integrity"], "type": "software"},
        {"name": "Face Recognition Node", "status": "Healthy", "type": "hardware"},
        {"name": "RFID Reader Grid", "status": "Healthy", "type": "hardware"},
        {"name": "Relay Control Unit", "status": health["hardware_availability"], "type": "hardware"}
    ]


@app.get("/review/queue")
async def get_review_queue():
    return list(REVIEW_QUEUE.values())


@app.post("/review/action")
async def process_review_action(data: ReviewAction):
    if data.trace_id not in REVIEW_QUEUE:
        raise HTTPException(status_code=404, detail="Event not found in queue")
    
    event = REVIEW_QUEUE.pop(data.trace_id)
    
    if data.action == "confirm":
        event.decision = Decision.ALLOW
        open_gate(event.trace_id, event.user_id)
    else:
        event.decision = Decision.DENY
        
    log_event(event.model_dump())
    EVENT_HISTORY.append(event)
    await broadcast_event(event)
    
    return {"status": "success", "decision": event.decision}


@app.post("/simulate/review")
async def simulate_review_event():
    event = process_access_request("S002", Method.FACE, "cam_01")
    if event:
        event.decision = Decision.REVIEW
        event.reason = Reason.UNKNOWN 
        REVIEW_QUEUE[event.trace_id] = event
    return event


@app.post("/replay/{trace_id}")
async def replay_trace(trace_id: str):
    import requests
    try:
        response = requests.get(f"http://127.0.0.1:8001/trace/{trace_id}", timeout=2)
        if response.status_code != 200:
            raise HTTPException(status_code=404, detail="Trace not found in truth layer")
        
        data = response.json()
        if data["status"] != "success":
            raise HTTPException(status_code=404, detail="Trace not found")
        
        lifecycle = data["lifecycle"]
        for event_wrapper in lifecycle:
            raw_event = event_wrapper["data"]
            for queue in SSE_CLIENTS:
                await queue.put(json.dumps(raw_event))
            await asyncio.sleep(0.1) 
            
        return {"status": "replayed", "event_count": len(lifecycle)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/users")
async def get_all_users():
    return [
        {"user_id": uid, "name": name, "role": "Resident" if uid != "S100" else "Admin"}
        for uid, name in VALID_USERS.items()
    ]


@app.post("/users")
async def enroll_user(user: dict):
    user_id = user.get("user_id")
    name = user.get("name")
    
    if not user_id or not name:
        raise HTTPException(status_code=400, detail="User ID and Name are required")
    
    if user_id in VALID_USERS:
        raise HTTPException(status_code=400, detail="User ID already exists")
    
    VALID_USERS[user_id] = name
    save_users(VALID_USERS)
    return {"status": "success", "user_id": user_id}


# --- Serve Frontend (If Built) ---
frontend_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../frontend/dist"))
if os.path.exists(frontend_path):
    app.mount("/", StaticFiles(directory=frontend_path, html=True), name="frontend")
else:
    @app.get("/")
    async def index_placeholder():
        return {"message": "Frontend not built yet. HIAS Controller Core is running."}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
