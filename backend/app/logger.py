# Event logger — trace_id-aware audit trail
# Vijay Dhawan (Logs/Trace module) consumes these outputs

import json
import os
import requests
import time
from datetime import datetime
from typing import Dict, Any

LOGS_SERVICE_URL = "http://127.0.0.1:8001/events"
MAX_RETRIES = 3
RETRY_DELAY = 1  # second

def validate_event(event: Dict[str, Any]) -> bool:
    """
    Ensure every emitted event contains:
    * trace_id
    * timestamp
    * execution_status
    * execution_source
    * event_type
    """
    required_fields = ["trace_id", "timestamp", "execution_status", "execution_source", "type"]
    for field in required_fields:
        if field not in event:
            print(f"[EVENT_VALIDATION_REJECT] Missing field '{field}': {event}")
            return False
    return True

def _send_with_retry(url: str, data: Dict[str, Any]) -> bool:
    """Helper to send POST requests with simple retry logic."""
    for attempt in range(MAX_RETRIES):
        try:
            response = requests.post(url, json=data, timeout=2)
            if response.status_code == 200:
                return True
        except Exception as e:
            print(f"[RETRY_ATTEMPT_{attempt+1}] Failed to send to {url}: {e}")
        time.sleep(RETRY_DELAY)
    return False

def log_event(event: dict) -> None:
    """
    Forward a canonical controller event to the Truth Layer (Logging Service).
    Enforces validation and reliability.
    """
    # Map 'type' if missing for compatibility with Phase 2 requirements
    if "type" not in event:
        event["type"] = "CONTROLLER_EVENT"
    
    # Ensure all required fields exist
    event.setdefault("timestamp", datetime.now().isoformat())
    event.setdefault("execution_status", "COMPLETED")
    event.setdefault("execution_source", "CONTROLLER")
    
    if not validate_event(event):
        return

    if not _send_with_retry(LOGS_SERVICE_URL, event):
        print(f"[EVENT_LOG_FAIL] Persistent failure sending event to Truth Layer: trace_id={event.get('trace_id')}")
    
    print(f"[EVENT_LOG] trace_id={event.get('trace_id')} | "
          f"decision={event.get('decision')} | "
          f"user_id={event.get('user_id')}")


def log_relay(trace_id: str, user_id: str) -> None:
    """
    Forward a relay trigger intent to the Truth Layer.
    """
    relay_entry = {
        "type": "RELAY_TRIGGER",
        "trace_id": trace_id,
        "user_id": user_id,
        "timestamp": datetime.now().isoformat(),
        "execution_status": "PENDING",
        "execution_source": "SYSTEM"
    }
    if validate_event(relay_entry):
        _send_with_retry(LOGS_SERVICE_URL, relay_entry)


def log_execution_result(trace_id: str, user_id: str, status: str, source: str) -> None:
    """
    Forward the physical execution result (CONFIRMED/FAILED) to the Truth Layer.
    """
    execution_entry = {
        "type": "RELAY_EXECUTION",
        "trace_id": trace_id,
        "user_id": user_id,
        "timestamp": datetime.now().isoformat(),
        "execution_status": status,
        "execution_source": source
    }
    if validate_event(execution_entry):
        _send_with_retry(LOGS_SERVICE_URL, execution_entry)

def log_failure(trace_id: str, error_type: str, message: str) -> None:
    """
    Log system failures (RELAY_TIMEOUT, HARDWARE_FAILURE, etc.)
    """
    failure_entry = {
        "type": error_type,
        "trace_id": trace_id,
        "timestamp": datetime.now().isoformat(),
        "message": message,
        "execution_status": "FAILED",
        "execution_source": "HARDWARE"
    }
    if validate_event(failure_entry):
        _send_with_retry(LOGS_SERVICE_URL, failure_entry)
