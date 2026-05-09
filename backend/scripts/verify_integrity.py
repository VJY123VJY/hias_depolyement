import json
import hashlib
import sys
import os

def verify_hash_chain(log_file):
    if not os.path.exists(log_file):
        print(f"Error: {log_file} not found.")
        return False

    print(f"Starting integrity verification for: {log_file}")
    
    valid = True
    expected_prev_hash = "0" * 64
    count = 0

    with open(log_file, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            
            try:
                event = json.loads(line)
            except json.JSONDecodeError as e:
                print(f"Index {count}: JSON Decode Error - {e}")
                valid = False
                continue

            current_hash = event.get("hash")
            stored_prev_hash = event.get("prev_hash")
            
            # Genesis is at index 0 and has prev_hash of 64 zeros
            if count == 0:
                expected_prev_hash = stored_prev_hash

            # Recompute hash
            event_copy = event.copy()
            event_copy.pop("hash", None)
            event_json = json.dumps(event_copy, sort_keys=True)
            recomputed_hash = hashlib.sha256(f"{stored_prev_hash}{event_json}".encode('utf-8')).hexdigest()

            if stored_prev_hash != expected_prev_hash:
                print(f"Index {count}: Hash chain broken! Expected prev_hash {expected_prev_hash}, got {stored_prev_hash}")
                valid = False
            
            if recomputed_hash != current_hash:
                print(f"Index {count}: Hash mismatch! Recomputed {recomputed_hash}, stored {current_hash}")
                valid = False

            expected_prev_hash = current_hash
            count += 1

    if valid:
        print(f"SUCCESS: Hash chain is VALID. Verified {count} events.")
    else:
        print(f"FAILURE: Hash chain is INVALID.")
    
    return valid

if __name__ == "__main__":
    # Correct default path for the script location
    log_path = sys.argv[1] if len(sys.argv) > 1 else "logs_data/events.jsonl"
    verify_hash_chain(log_path)
