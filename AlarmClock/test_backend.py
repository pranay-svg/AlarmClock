import os
import time
from datetime import datetime, timedelta
from alarm import (
    init_db,
    ensure_default_sounds,
    add_alarm,
    get_all_alarms,
    get_history,
    start_monitor,
    stop_monitor,
    stop_tone,
    is_ringing
)

def run_test():
    print("=== ALARM CLOCK BACKEND TEST ===")
    
    # 1. Initialize DB and synthesis sounds
    init_db()
    ensure_default_sounds()
    
    # Check sound files
    sounds_dir = os.path.join(os.path.dirname(__file__), "sounds")
    for tone in ["tone1.wav", "tone2.wav", "tone3.wav"]:
        path = os.path.join(sounds_dir, tone)
        assert os.path.exists(path), f"Audio file {path} was not created!"
        print(f"[OK] Audio file generated: {tone} (Size: {os.path.getsize(path)} bytes)")
        
    # 2. Add an alarm set for 3 seconds from now
    now = datetime.now()
    trigger_time = now + timedelta(seconds=3)
    time_str = trigger_time.strftime("%H:%M:%S")
    
    print(f"Setting test alarm for: {time_str} (Current time: {now.strftime('%H:%M:%S')})")
    alarm_id = add_alarm(time_str, "Test Alarm", "sounds/tone1.wav", 1, "")
    
    # Verify DB write
    alarms = get_all_alarms()
    test_alarm_in_db = [a for a in alarms if a['id'] == alarm_id]
    assert len(test_alarm_in_db) == 1, "Failed to write alarm to database!"
    print("[OK] Alarm successfully persisted in SQLite database")
    
    triggered = False
    
    def test_trigger_callback(alarm):
        nonlocal triggered
        print(f"ALERT: Alarm '{alarm['label']}' triggered successfully at {datetime.now().strftime('%H:%M:%S')}!")
        triggered = True
        stop_tone()
        
    # 3. Start background checker
    print("Starting background alarm monitor thread...")
    start_monitor(test_trigger_callback)
    
    # Wait for alarm to trigger
    timeout = 8 # 8 seconds max
    start_wait = time.time()
    
    while time.time() - start_wait < timeout and not triggered:
        time.sleep(0.5)
        
    # Stop thread
    stop_monitor()
    stop_tone()
    
    assert triggered, "Test alarm did not trigger within the timeout period!"
    print("[OK] Background monitor thread triggered correctly")
    
    # 4. Verify history log
    logs = get_history(5)
    triggered_logs = [l for l in logs if l['alarm_id'] == alarm_id and l['action'] == "Triggered"]
    assert len(triggered_logs) >= 1, "No history log found for trigger!"
    print("[OK] Trigger activity successfully logged to database history")
    
    # 5. Clean up the test alarm from database
    # Let's delete it so we don't pollute the user's alarm list
    from alarm import delete_alarm
    delete_alarm(alarm_id)
    print("[OK] Cleaned up test alarm from DB")
    
    print("\n*** ALL TESTS PASSED SUCCESSFULLY! ***")

if __name__ == "__main__":
    run_test()
