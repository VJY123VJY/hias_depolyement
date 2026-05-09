from fastapi import FastAPI, Request
from storage import storage
import json

app = FastAPI(title="HIAS Truth Layer - Logging Service")

@app.post("/events")
async def capture_event(request: Request):
    """Capture any event without filtering."""
    try:
        event_data = await request.json()
    except Exception:
        event_data = {"raw_data": (await request.body()).decode("utf-8")}
        
    stored_event = storage.append_event(event_data)
    if not stored_event:
        return {"status": "rejected", "message": "Incomplete or invalid event"}
        
    return {"status": "success", "event_hash": stored_event["hash"]}

@app.get("/logs/health")
async def health_check():
    """Returns health and status of the logging service."""
    return storage.get_health()

@app.get("/trace/{trace_id}")
async def get_trace(trace_id: str):
    """Reconstruct the full lifecycle of a specific trace."""
    lifecycle = storage.get_trace_lifecycle(trace_id)
    if not lifecycle:
        return {"status": "not_found", "trace_id": trace_id}
    return {
        "status": "success",
        "trace_id": trace_id,
        "event_count": len(lifecycle),
        "lifecycle": lifecycle
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
