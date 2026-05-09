# HIAS Deployment Recovery Guide (Raspberry Pi)

This document provides step-by-step instructions for recovery and debugging during the live on-site installation.

## 1. Service Management
The HIAS system runs two primary backend services.

### Restart Services
If the dashboard shows "Offline" or events are not appearing:
```bash
# Restart Controller Core (Port 8000)
pkill -f "python app/main.py"
cd /home/pi/HIAS/backend
python app/main.py &

# Restart Truth Layer (Port 8001)
pkill -f "python logs/main.py"
cd /home/pi/HIAS/backend
python logs/main.py &
```

## 2. GPIO & Hardware Recovery
If the relay is not triggering or stays ON:
1. **Physical Reset**: Disconnect and reconnect the relay VCC jumper.
2. **Software Reset**: Restart the `app/main.py` service. It has an `atexit` cleanup handler that will attempt to pull the GPIO LOW and release the pin.
3. **Emergency Release**: If software fails, manually bridge the GND and signal pin on the relay (if normally open) or disconnect power.

## 3. Corrupted Log Handling
If the system detects "corrupted" hash chain status:
1. **Check Logs**: Inspect `backend/logs_data/events.jsonl`.
2. **Manual Intervention**: The system will NOT auto-repair. If a line is corrupted (e.g. partial write during power loss), you may need to delete the corrupted line from the end of the file.
3. **Verification**: Run the integrity check script:
```bash
python scripts/verify_integrity.py
```

## 4. Safe Shutdown
To avoid log corruption or GPIO latching:
1. Stop the services first (`Ctrl+C` or `pkill`).
2. Wait for `[GPIO] Cleanup successful` message.
3. Run `sudo shutdown -h now`.

## 5. Rapid Validation (Health Check)
Verify the installation quickly by visiting:
`http://<pi-ip>:8000/health`

**Expected Output:**
```json
{
  "service_state": "Running",
  "hardware_availability": "Available",
  "truth_layer_connection": "Healthy",
  "hash_chain_integrity": "valid",
  "last_successful_event_timestamp": "..."
}
```

## 6. Integrity Verification Command
To verify the entire audit trail manually:
```bash
python -c "from logs.storage import storage; print(storage.verify_integrity())"
```
