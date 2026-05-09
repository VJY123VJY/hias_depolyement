import json
import hashlib
import os
import time
import asyncio
from typing import Dict, Any, List

LOG_FILE = "logs_data/events.jsonl"

class LogStorage:
    def __init__(self):
        os.makedirs("logs_data", exist_ok=True)
        self.listeners = []
        self.integrity_status = "unknown"
        self._init_storage()

    def _init_storage(self):
        if not os.path.exists(LOG_FILE):
            genesis = {
                "event_id": "genesis",
                "timestamp": time.time(),
                "data": {"message": "System init", "type": "genesis"},
                "prev_hash": "0" * 64,
            }
            genesis_json = json.dumps(genesis, sort_keys=True)
            genesis_hash = hashlib.sha256(f"{'0'*64}{genesis_json}".encode('utf-8')).hexdigest()
            genesis["hash"] = genesis_hash
            with open(LOG_FILE, "w", encoding="utf-8") as f:
                f.write(json.dumps(genesis) + "\n")
            self.last_hash = genesis_hash
            self.total_events = 1
            self.last_event_timestamp = genesis["timestamp"]
            self.integrity_status = "valid"
        else:
            # Load and verify the chain
            self.total_events = 0
            self.last_hash = "0" * 64
            self.last_event_timestamp = 0
            
            # Phase 3: Integrity Verification Automation
            valid, message = self.verify_integrity()
            self.integrity_status = "valid" if valid else "corrupted"
            print(f"[INTEGRITY_CHECK] {message}")
            
            # Recovery of counters after verification
            if os.path.exists(LOG_FILE):
                with open(LOG_FILE, "r", encoding="utf-8") as f:
                    for line in f:
                        if line.strip():
                            try:
                                last_log = json.loads(line)
                                self.last_hash = last_log.get("hash", self.last_hash)
                                self.last_event_timestamp = last_log.get("timestamp", self.last_event_timestamp)
                                self.total_events += 1
                            except json.JSONDecodeError:
                                print(f"[STORAGE_WARNING] Corrupted line detected and ignored during startup.")

    def verify_integrity(self) -> (bool, str):
        """
        Validates the hash chain integrity of the log file.
        Returns (is_valid, message).
        """
        if not os.path.exists(LOG_FILE):
            return True, "No log file exists yet."
            
        expected_prev_hash = "0" * 64
        line_num = 1
        
        try:
            with open(LOG_FILE, "r", encoding="utf-8") as f:
                for line in f:
                    if not line.strip():
                        continue
                    
                    try:
                        event = json.loads(line)
                    except json.JSONDecodeError:
                        return False, f"Line {line_num}: JSON Decode Error (Corruption detected)"
                    
                    # Verify prev_hash link
                    if line_num > 1: # Skip genesis prev_hash check if genesis handled differently
                        if event.get("prev_hash") != expected_prev_hash:
                            return False, f"Line {line_num}: Hash link broken. Expected {expected_prev_hash}, got {event.get('prev_hash')}"
                    
                    # Verify current hash
                    actual_hash = event.get("hash")
                    # Recompute hash
                    event_copy = event.copy()
                    event_copy.pop("hash", None)
                    event_json = json.dumps(event_copy, sort_keys=True)
                    computed_hash = hashlib.sha256(f"{event.get('prev_hash')}{event_json}".encode('utf-8')).hexdigest()
                    
                    if actual_hash != computed_hash:
                        return False, f"Line {line_num}: Hash mismatch. Data tampered or corrupted."
                    
                    expected_prev_hash = actual_hash
                    line_num += 1
                    
            return True, f"Integrity verified for {line_num - 1} events."
        except Exception as e:
            return False, f"Integrity check failed: {str(e)}"

    def append_event(self, event_data: Dict[str, Any]):
        # Phase 2: Reject incomplete events
        required_fields = ["trace_id", "timestamp", "execution_status", "execution_source", "type"]
        for field in required_fields:
            if field not in event_data:
                print(f"[STORAGE_REJECT] Event missing required field: {field}")
                # We still append it but maybe flag it? The prompt says "Reject incomplete events"
                # so let's raise or return error.
                return None

        timestamp = time.time()
        event = {
            "timestamp": timestamp,
            "data": event_data,
            "prev_hash": self.last_hash
        }
        event_json = json.dumps(event, sort_keys=True)
        current_hash = hashlib.sha256(f"{self.last_hash}{event_json}".encode('utf-8')).hexdigest()
        event["hash"] = current_hash
        
        # Safe append behavior: ensure directory and file handle are clean
        try:
            with open(LOG_FILE, "a", encoding="utf-8") as f:
                f.write(json.dumps(event) + "\n")
                f.flush()
                os.fsync(f.fileno()) # Ensure write to disk
        except Exception as e:
            print(f"[STORAGE_CRITICAL] Write failure: {e}")
            return None
        
        self.last_hash = current_hash
        self.total_events += 1
        self.last_event_timestamp = timestamp

        self._notify_listeners(event)
        
        return event

    def get_health(self):
        return {
            "last_event_timestamp": self.last_event_timestamp,
            "total_events": self.total_events,
            "integrity_status": self.integrity_status,
            "system_status": "healthy" if self.integrity_status == "valid" else "degraded"
        }

    async def subscribe(self):
        queue = asyncio.Queue()
        self.listeners.append(queue)
        try:
            while True:
                event = await queue.get()
                yield event
        finally:
            if queue in self.listeners:
                self.listeners.remove(queue)

    def _notify_listeners(self, event):
        for queue in self.listeners:
            queue.put_nowait(event)

    def get_trace_lifecycle(self, trace_id: str):
        lifecycle = []
        if not os.path.exists(LOG_FILE):
            return lifecycle
            
        with open(LOG_FILE, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    try:
                        event = json.loads(line)
                        if event.get("data", {}).get("trace_id") == trace_id:
                            lifecycle.append(event)
                    except:
                        continue
        return lifecycle

storage = LogStorage()
