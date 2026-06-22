# Premium Alarm Clock

A professional-grade, highly-customizable **Alarm Clock application** built with Python and Tkinter. The application offers a stunning modern UI with both dark and light modes, digital clock, multiple repeating/one-time alarms backed by SQLite persistence, volume adjustments, customizable snooze duration, and real-time activity logs.

## 🌟 Key Features

* **Dynamic Digital Clock**: Features a large, high-contrast clock showcasing current time (HH:MM:SS), date, and day of the week.
* **Modern Themes**: Seamless toggle between a curated **Neon Slate Dark Mode** and **Clean Minimal Light Mode**.
* **Database Driven (SQLite)**: Saves all alarms locally, meaning your alarms persist even if the application is restarted.
* **Multiple Concurrent Alarms**: Schedule and manage any number of alarms with unique options.
* **Advanced Scheduling**: Supports one-time alarms or specific weekly repeat options (e.g. Daily, Weekdays, Weekends, or specific weekdays like Mon, Wed, Fri).
* **Smart Countdown Indicator**: Displays a real-time countdown showing exactly how much time is remaining until the next active alarm triggers.
* **Snooze & Volume Controls**: Fully customizable snooze interval (1-30 minutes) and real-time audio volume control.
* **Auto-Synthesis of Tones**: Automatically synthesizes and creates 3 distinct high-quality alert tones (`.wav` files) in pure Python (Classic Digital Beep, Melodic Chime, Fast Alarm Siren) on first startup.
* **Custom Tone Browsing**: Allows selecting any local `.mp3` or `.wav` audio files directly from the computer to play as custom alarm tones.
* **Live History logs**: Activity log showing real-time feedback on alarm trigger times, snoozes, and dismissals.
* **Immersive Flashing Alert Modal**: Flashes a high-contrast modal with focus grab, ensuring you never miss a warning.

---

## 🛠️ Project Structure

```text
AlarmClock/
│
├── main.py            # Primary Tkinter GUI layout, events, and styling
├── alarm.py           # Core logic: SQLite access, wave synthesizer, and time checking thread
├── sounds/            # Synthesized alarm tones directory
│   ├── tone1.wav
│   ├── tone2.wav
│   └── tone3.wav
│
├── requirements.txt   # Project dependencies (pygame)
└── README.md          # User manual and project documentation
```

---

## 🚀 Installation & Running

### Prerequisites

* **Python 3.8+** installed on your system.

### Steps to Run

1. Clone or copy the project files to your desktop.
2. Open your terminal in the `AlarmClock/` directory and install the requirements:
   ```bash
   pip install -r requirements.txt
   ```
3. Run the application:
   ```bash
   python main.py
   ```

---

## 🏗️ Technical Implementation Details

### Audio Synthesizer
Instead of downloading unverified MP3 files from the internet, the backend programmatically generates standard PCM `.wav` format files inside `sounds/` on first launch. It does this utilizing Python's built-in `wave` and `struct` libraries, creating three separate mathematical sound profiles:
1. **Classic Beep**: 880Hz square-like wave cycle.
2. **Melodic Chime**: Ascending C major triad (`C5`, `E5`, `G5`, `C6`) with an exponential decay envelope.
3. **Fast Siren**: Periodic frequency sweeping from 800Hz to 1200Hz.

### SQLite Database
All configurations are written to a lightweight `alarms.db` file. The database maintains two primary tables:
* `alarms`: Stores the core scheduled times, repeating parameters, snooze details, and tone file paths.
* `alarm_history`: Keeps track of historical triggers, snoozes, and dismissals for audits.

### Multithreading Backend
The checking loop runs inside a separate background thread. Every second, it polls active records and evaluates the current day and time. If a match is detected, it triggers the callback safely executing on Tkinter's main event thread using standard thread-safe protocols (`root.after`).
