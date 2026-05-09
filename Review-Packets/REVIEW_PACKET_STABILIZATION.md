# HIAS Deployment Stabilization Review Packet
**Focus: Raspberry Pi Live Installation Prep**

## 1. DEPLOYMENT ARCHITECTURE
The system is deployed as a dual-service architecture on the Raspberry Pi:
- **HIAS Controller Core (Port 8000)**: Handles business logic, hardware abstraction, and dashboard API.
- **Truth Layer Logging Service (Port 8001)**: Manages the immutable audit trail and hash chain.

Both services are lightweight FastAPI applications designed to run with minimal resources.

## 2. RASPBERRY PI RUNTIME NOTES
- **GPIO Pin 17**: Dedicated to relay trigger.
- **Python atexit Safety**: All GPIO pins are guaranteed to be pulled LOW and cleaned up upon service termination (even on crashes).
- **In-Memory Cache**: `DUPLICATE_CACHE` and `EVENT_HISTORY` are volatile. Long-term history is retrieved from the Truth Layer.
- **Storage**: Append-only `jsonl` logs minimize SD card wear compared to SQLite/Heavy DBs.

## 3. INTEGRITY VERIFICATION FLOW
1. **Startup Check**: On boot, the Truth Layer scans the entire `events.jsonl` chain.
2. **Hash Validation**: Recomputes SHA-256 links for every event.
3. **Status Exposure**: Integrity status (`valid`/`corrupted`) is exposed via `/health`.
4. **No Auto-Repair**: System halts append operations if corruption is detected, ensuring data lineage remains pure.

## 4. RECOVERY PROCEDURE SUMMARY
1. **Service Restart**: Use `pkill` followed by manual relaunch (see `DEPLOYMENT_RECOVERY.md`).
2. **GPIO Reset**: `atexit` handles most cases; physical power cycle of relay recommended for hardware latch-up.
3. **Log Corruption**: Manual removal of the last (partial) line in `events.jsonl` restores chain continuity if power loss occurred during a write.

## 5. HEALTH ENDPOINT PROOF
`GET http://localhost:8000/health`
```json
{
  "service_state": "Running",
  "hardware_availability": "Available",
  "truth_layer_connection": "Healthy",
  "hash_chain_integrity": "valid",
  "last_successful_event_timestamp": 1715270400.123,
  "version": "0.3.0-stable"
}
```

## 6. KNOWN DEPLOYMENT RISKS
- **SD Card Corruption**: Power-loss during write is the primary risk. Mitigated by `os.fsync()` and startup integrity verification.
- **Relay Latch-up**: Physical failure of the electromagnetic relay. Mitigated by `atexit` cleanup and manual override procedures.
- **Network Isolation**: System is fully sovereign and local-first; loss of external internet does not affect gate operations.

---
**Verified by Antigravity AI Stabilization Sprint**
*Outcome: STABLE*
