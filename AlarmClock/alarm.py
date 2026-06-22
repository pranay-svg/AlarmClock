import os
import wave
import math
import struct
import time
from datetime import datetime, timedelta
import sqlite3
import pygame
from threading import Thread, Lock

# Lock for thread safety on pygame mixer operations
mixer_lock = Lock()

pygame.mixer.init()

DB_PATH = os.path.join(os.path.dirname(__file__), "alarms.db")

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    # alarms table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS alarms (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            time TEXT NOT NULL,          -- Format "HH:MM:SS"
            label TEXT,
            tone TEXT NOT NULL,
            enabled INTEGER DEFAULT 1,   -- 1 = enabled, 0 = disabled
            repeat_days TEXT DEFAULT "", -- Comma-separated, e.g. "Mon,Tue,Wed"
            snooze_time TEXT DEFAULT ""  -- Format "HH:MM:SS" if currently snoozed
        )
    """)
    # history table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS alarm_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,     -- Format "YYYY-MM-DD HH:MM:SS"
            alarm_id INTEGER,
            action TEXT NOT NULL,        -- "Triggered", "Snoozed", "Dismissed"
            label TEXT
        )
    """)
    conn.commit()
    conn.close()

def generate_wave_file(filename, tone_type):
    os.makedirs(os.path.dirname(filename), exist_ok=True)
    num_channels = 1
    sample_width = 2  # 16-bit
    sample_rate = 44100
    duration = 4.0  # 4 seconds
    num_samples = int(sample_rate * duration)
    
    with wave.open(filename, 'wb') as wav_file:
        wav_file.setnchannels(num_channels)
        wav_file.setsampwidth(sample_width)
        wav_file.setframerate(sample_rate)
        
        frames = bytearray()
        
        for i in range(num_samples):
            t = float(i) / sample_rate
            
            if tone_type == 1:
                # Classic Digital Beep
                beep_cycle = t % 0.4
                if beep_cycle < 0.2:
                    value = math.sin(2 * math.pi * 880 * t)
                else:
                    value = 0.0
            elif tone_type == 2:
                # Melodic Chime
                notes = [523.25, 659.25, 783.99, 1046.50]  # C5, E5, G5, C6
                note_idx = int((t * 2.5) % len(notes))
                freq = notes[note_idx]
                note_t = (t * 2.5) % 1.0
                envelope = math.sin(math.pi * note_t) * math.exp(-1.5 * note_t)
                value = math.sin(2 * math.pi * freq * t) * envelope
            else:
                # Fast Alert Siren
                sweep_freq = 800 + 400 * math.sin(2 * math.pi * 3.5 * t)
                value = math.sin(2 * math.pi * sweep_freq * t)
                
            sample_val = int(value * 32767 * 0.7)
            frames.extend(struct.pack('<h', sample_val))
            
        wav_file.writeframes(frames)

def ensure_default_sounds():
    sounds_dir = os.path.join(os.path.dirname(__file__), "sounds")
    os.makedirs(sounds_dir, exist_ok=True)
    
    tones = {
        "tone1.wav": 1,
        "tone2.wav": 2,
        "tone3.wav": 3
    }
    
    for filename, tone_type in tones.items():
        path = os.path.join(sounds_dir, filename)
        if not os.path.exists(path):
            generate_wave_file(path, tone_type)

# Database operations
def get_all_alarms():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM alarms ORDER BY time ASC")
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]

def add_alarm(time_str, label, tone, enabled=1, repeat_days=""):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO alarms (time, label, tone, enabled, repeat_days) VALUES (?, ?, ?, ?, ?)",
        (time_str, label, tone, enabled, repeat_days)
    )
    conn.commit()
    alarm_id = cursor.lastrowid
    conn.close()
    return alarm_id

def update_alarm(alarm_id, time_str, label, tone, enabled, repeat_days):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE alarms SET time=?, label=?, tone=?, enabled=?, repeat_days=? WHERE id=?",
        (time_str, label, tone, enabled, repeat_days, alarm_id)
    )
    conn.commit()
    conn.close()

def delete_alarm(alarm_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM alarms WHERE id=?", (alarm_id,))
    conn.commit()
    conn.close()

def toggle_alarm(alarm_id, enabled):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("UPDATE alarms SET enabled=?, snooze_time='' WHERE id=?", (enabled, alarm_id))
    conn.commit()
    conn.close()

def snooze_alarm(alarm_id, snooze_time_str):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("UPDATE alarms SET snooze_time=? WHERE id=?", (snooze_time_str, alarm_id))
    conn.commit()
    conn.close()

def clear_snooze(alarm_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("UPDATE alarms SET snooze_time='' WHERE id=?", (alarm_id,))
    conn.commit()
    conn.close()

def log_history(alarm_id, action, label):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO alarm_history (timestamp, alarm_id, action, label) VALUES (?, ?, ?, ?)",
        (timestamp, alarm_id, action, label)
    )
    conn.commit()
    conn.close()

def get_history(limit=20):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM alarm_history ORDER BY timestamp DESC LIMIT ?", (limit,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]

# Audio state variables
ringing_alarm = None
current_playing_tone = None
is_ringing = False
global_volume = 0.7

def play_tone(tone_path, volume=0.7):
    global current_playing_tone, is_ringing
    with mixer_lock:
        try:
            # Fallback if tone path doesn't exist
            if not os.path.exists(tone_path):
                # Search locally
                sounds_dir = os.path.join(os.path.dirname(__file__), "sounds")
                alternative = os.path.join(sounds_dir, os.path.basename(tone_path))
                if os.path.exists(alternative):
                    tone_path = alternative
                else:
                    # Default back to tone1.wav
                    tone_path = os.path.join(sounds_dir, "tone1.wav")
            
            pygame.mixer.music.load(tone_path)
            pygame.mixer.music.set_volume(volume)
            pygame.mixer.music.play(-1)
            is_ringing = True
            current_playing_tone = tone_path
        except Exception as e:
            print(f"Error playing sound {tone_path}: {e}")

def stop_tone():
    global is_ringing, current_playing_tone
    with mixer_lock:
        pygame.mixer.music.stop()
        is_ringing = False
        current_playing_tone = None

def set_volume(volume):
    global global_volume
    global_volume = volume
    with mixer_lock:
        try:
            pygame.mixer.music.set_volume(volume)
        except Exception as e:
            print(f"Error setting volume: {e}")

# Alarm monitor background thread
_monitor_thread = None
_monitor_running = False
_trigger_callback = None # Callback function when alarm triggers

def start_monitor(trigger_callback):
    global _monitor_thread, _monitor_running, _trigger_callback
    _trigger_callback = trigger_callback
    if not _monitor_running:
        _monitor_running = True
        _monitor_thread = Thread(target=_monitor_loop, daemon=True)
        _monitor_thread.start()

def stop_monitor():
    global _monitor_running
    _monitor_running = False

def _monitor_loop():
    global is_ringing, ringing_alarm, global_volume
    # Keeps track of last second checked to avoid double checking
    last_second = ""
    
    while _monitor_running:
        now = datetime.now()
        current_second = now.strftime("%H:%M:%S")
        
        # Only evaluate once per second change
        if current_second != last_second:
            last_second = current_second
            
            # Day representation matching Mon, Tue, etc.
            day_str = now.strftime("%a") # e.g. "Mon", "Tue"
            
            if not is_ringing:
                # Fetch all active alarms
                alarms = get_all_alarms()
                for alarm in alarms:
                    if alarm['enabled']:
                        # Check snooze_time first, otherwise check standard time
                        target_time = alarm['snooze_time'] if alarm['snooze_time'] else alarm['time']
                        
                        # Match current time with target time
                        if current_second == target_time:
                            # If it has repeat days specified, check if today is in it
                            if alarm['repeat_days']:
                                day_list = [d.strip() for d in alarm['repeat_days'].split(',')]
                                if day_str not in day_list:
                                    continue # Skip, day doesn't match
                            
                            # Trigger Alarm!
                            ringing_alarm = alarm
                            log_history(alarm['id'], "Triggered", alarm['label'])
                            
                            # If it was a one-time alarm (no repeat days) and not a snooze trigger, disable it
                            if not alarm['repeat_days'] and not alarm['snooze_time']:
                                toggle_alarm(alarm['id'], 0)
                            
                            # Clear snooze state now that it's ringing
                            if alarm['snooze_time']:
                                clear_snooze(alarm['id'])
                                
                            # Start sound
                            play_tone(alarm['tone'], global_volume)
                            
                            # Call the UI callback if it exists
                            if _trigger_callback:
                                # Execute callback in GUI context
                                _trigger_callback(alarm)
                            break
                            
        time.sleep(0.2)
