# Hardware Abstraction Layer — Real Relay Integration
import time
import threading
import atexit
from app.logger import log_relay

try:
    import RPi.GPIO as GPIO
    GPIO_ENABLED = True
except (ImportError, RuntimeError):
    GPIO_ENABLED = False

# Configuration
RELAY_PIN = 17
TRIGGER_DURATION = 1.5  # Seconds

def gpio_cleanup():
    """Safety cleanup for GPIO on exit."""
    if GPIO_ENABLED:
        try:
            GPIO.output(RELAY_PIN, GPIO.LOW)
            GPIO.cleanup()
            print("[GPIO] Cleanup successful")
        except Exception as e:
            print(f"[GPIO] Cleanup error: {e}")

if GPIO_ENABLED:
    try:
        GPIO.setwarnings(False)
        GPIO.setmode(GPIO.BCM)
        GPIO.setup(RELAY_PIN, GPIO.OUT)
        GPIO.output(RELAY_PIN, GPIO.LOW)
        atexit.register(gpio_cleanup) # Ensure cleanup on exit
    except Exception as e:
        print(f"[GPIO_INIT_ERROR] {e}")
        GPIO_ENABLED = False


def _trigger_logic(trace_id: str, user_id: str):
    """Logic to pulse the relay."""
    status = "FAILED"
    source = "HARDWARE" if GPIO_ENABLED else "SIMULATION"
    
    from app.logger import log_execution_result, log_failure
    
    if GPIO_ENABLED:
        try:
            start_time = time.time()
            GPIO.output(RELAY_PIN, GPIO.HIGH)
            time.sleep(TRIGGER_DURATION)
            GPIO.output(RELAY_PIN, GPIO.LOW)
            
            if time.time() - start_time > TRIGGER_DURATION + 0.5:
                log_failure(trace_id, "RELAY_TIMEOUT", "Relay pulse took longer than expected")
                status = "FAILED"
            else:
                status = "CONFIRMED"
        except Exception as e:
            print(f"[HARDWARE_ERROR] Relay failure: {e}")
            log_failure(trace_id, "HARDWARE_FAILURE", str(e))
            status = "FAILED"
    else:
        # SIMULATION MODE
        print(f"[SIMULATION] Relay ON for {TRIGGER_DURATION}s")
        time.sleep(TRIGGER_DURATION)
        print(f"[SIMULATION] Relay OFF")
        status = "CONFIRMED"
    
    # Log the result of the execution
    log_execution_result(trace_id, user_id, status, source)


def open_gate(trace_id: str, user_id: str) -> None:
    """
    Trigger gate relay to open.
    Runs in a background thread to avoid blocking the API response.
    """
    print(f"[RELAY_TRIGGERED] trace_id={trace_id} | user_id={user_id}")
    
    # Initial log of the trigger intent
    log_relay(trace_id, user_id)

    # Fire and forget trigger to keep API latency low
    threading.Thread(target=_trigger_logic, args=(trace_id, user_id), daemon=True).start()


def close_gate(trace_id: str, user_id: str) -> None:
    """Trigger gate relay to close (placeholder for explicit logic)."""
    print(f"[RELAY_CLOSED] trace_id={trace_id} | user_id={user_id}")
