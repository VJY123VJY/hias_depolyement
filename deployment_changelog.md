# HIAS Deployment Changelog - v0.3.0-stable

## [v0.3.0-stable] - 2026-05-09
### Added
- **Phase 3: Integrity Verification Automation**: Truth Layer now verifies the hash chain on startup.
- **Phase 5: Health Endpoint**: New `/health` endpoint on Controller Core providing hardware status, truth layer connectivity, and hash chain integrity.
- **GPIO Cleanup**: `atexit` handler in `hardware.py` ensures relay is pulled LOW on service exit.
- **Safe Append**: Implemented `os.fsync()` in `storage.py` to prevent log corruption during power loss.
- **Dockerization**: Added `Dockerfile` and `docker-compose.yml` for unified deployment.

### Improved (Hardening)
- **Phase 1: Startup Reliability**: Automated directory creation for `data/` and `logs_data/`.
- **Phase 1: Reconnect Behavior**: Added retry logic with exponential backoff for Controller -> Truth Layer communication.
- **Phase 2: Event Validation**: Strict field validation for all emitted events (`trace_id`, `timestamp`, `execution_status`, `execution_source`, `type`).
- **Duplicate Prevention**: Adjusted threshold to 500ms for better real-world physical scan stability.

### Fixed
- **Corrupted Log Handling**: Storage service now gracefully ignores partial/broken JSON lines during startup scan.
- **GPIO Initial State**: Explicitly set to `LOW` on init to prevent "floating" relay triggers during boot.

---
**Build Status: STABLE**
**Target Hardware: Raspberry Pi 4/5**
