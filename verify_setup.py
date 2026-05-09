import os

def verify():
    required_dirs = [
        "backend/app",
        "backend/logs",
        "backend/data",
        "backend/scripts",
        "Review-Packets"
    ]
    
    print("Checking HIAS Stabilization Build Structure...")
    all_pass = True
    for d in required_dirs:
        if os.path.exists(d):
            print(f"[OK] {d}")
        else:
            print(f"[MISSING] {d}")
            all_pass = False
            
    if all_pass:
        print("\nStructure is VALID. Ready for deployment.")
    else:
        print("\nStructure is INCOMPLETE. Please check the logs.")

if __name__ == "__main__":
    verify()
