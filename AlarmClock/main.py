import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import datetime, timedelta
import os

# Import database and playback backend
from alarm import (
    ensure_default_sounds,
    init_db,
    get_all_alarms,
    add_alarm,
    delete_alarm,
    toggle_alarm,
    snooze_alarm,
    log_history,
    get_history,
    start_monitor,
    stop_tone,
    set_volume
)

# Initialize database and default audio assets
init_db()
ensure_default_sounds()

# Theme palette configurations
THEMES = {
    "dark": {
        "bg": "#121214",            # primary dark background
        "card_bg": "#1d1d22",       # panels background
        "fg": "#f1f1f4",            # main text
        "fg_muted": "#8a8a98",      # secondary/muted text
        "accent": "#00f2fe",        # bright neon cyan accent
        "accent_hover": "#00c6d4",
        "btn_normal_bg": "#2d2d35",
        "btn_normal_fg": "#f1f1f4",
        "btn_normal_hover": "#3a3a45",
        "green": "#10b981",
        "green_hover": "#059669",
        "red": "#ef4444",
        "red_hover": "#dc2626",
        "orange": "#f59e0b",
        "orange_hover": "#d97706",
        "border": "#282830"
    },
    "light": {
        "bg": "#f3f4f6",
        "card_bg": "#ffffff",
        "fg": "#111827",
        "fg_muted": "#6b7280",
        "accent": "#0284c7",
        "accent_hover": "#0369a1",
        "btn_normal_bg": "#e5e7eb",
        "btn_normal_fg": "#111827",
        "btn_normal_hover": "#d1d5db",
        "green": "#059669",
        "green_hover": "#047857",
        "red": "#dc2626",
        "red_hover": "#b91c1c",
        "orange": "#d97706",
        "orange_hover": "#b45309",
        "border": "#e5e7eb"
    }
}

current_theme = THEMES['dark']

class ScrollableFrame(tk.Frame):
    """Custom Tkinter scrollable frame container."""
    def __init__(self, container, *args, **kwargs):
        super().__init__(container, *args, **kwargs)
        self.canvas = tk.Canvas(self, borderwidth=0, highlightthickness=0)
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.scrollable_frame = tk.Frame(self.canvas)

        self.scrollable_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(
                scrollregion=self.canvas.bbox("all")
            )
        )

        self.canvas_window = self.canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")
        self.canvas.bind('<Configure>', self._on_canvas_configure)
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")
        
    def _on_canvas_configure(self, event):
        self.canvas.itemconfig(self.canvas_window, width=event.width)


def get_next_alarm_string():
    """Calculates next alarm triggering timestamp and remaining time."""
    alarms = get_all_alarms()
    active_alarms = [a for a in alarms if a['enabled']]
    if not active_alarms:
        return "No scheduled alarms"
        
    now = datetime.now()
    next_trigger = None
    next_alarm_label = ""
    
    for a in active_alarms:
        t_str = a['snooze_time'] if a['snooze_time'] else a['time']
        try:
            target_h, target_m, target_s = map(int, t_str.split(':'))
        except ValueError:
            continue
        
        candidates = []
        
        if a['snooze_time']:
            cand = now.replace(hour=target_h, minute=target_m, second=target_s, microsecond=0)
            if cand > now:
                candidates.append(cand)
        elif not a['repeat_days']:
            cand = now.replace(hour=target_h, minute=target_m, second=target_s, microsecond=0)
            if cand <= now:
                cand += timedelta(days=1)
            candidates.append(cand)
        else:
            day_map = {"Mon": 0, "Tue": 1, "Wed": 2, "Thu": 3, "Fri": 4, "Sat": 5, "Sun": 6}
            repeat_days = [day_map[d.strip()] for d in a['repeat_days'].split(',') if d.strip() in day_map]
            
            for day_offset in range(8):
                check_day = now + timedelta(days=day_offset)
                if check_day.weekday() in repeat_days:
                    cand = check_day.replace(hour=target_h, minute=target_m, second=target_s, microsecond=0)
                    if cand > now:
                        candidates.append(cand)
                        break
                        
        if candidates:
            cand_next = min(candidates)
            if next_trigger is None or cand_next < next_trigger:
                next_trigger = cand_next
                next_alarm_label = a['label'] or "Alarm"
                
    if next_trigger:
        diff = next_trigger - now
        hours, remainder = divmod(int(diff.total_seconds()), 3600)
        minutes, seconds = divmod(remainder, 60)
        
        if hours > 0:
            time_part = f"{hours}h {minutes}m"
        else:
            time_part = f"{minutes}m {seconds}s"
            
        return f"🔔 Next Alarm: '{next_alarm_label}' in {time_part} ({next_trigger.strftime('%H:%M:%S')})"
        
    return "No scheduled alarms"


def apply_widget_theme(widget, theme):
    """Recursively updates color styles of tkinter controls to match active theme."""
    w_class = widget.winfo_class()
    
    # Frame & Card widgets
    if w_class in ("Frame", "Labelframe", "TFrame"):
        bg = theme['card_bg'] if getattr(widget, 'is_card', False) else theme['bg']
        widget.config(bg=bg)
        if w_class == "Labelframe":
            widget.config(fg=theme['fg'], labelanchor="nw", font=("Helvetica", 10, "bold"))
            
    # Labels
    elif w_class == "Label":
        bg = theme['card_bg'] if getattr(widget, 'is_card', False) else theme['bg']
        if getattr(widget, 'is_accent', False):
            fg = theme['accent']
        elif getattr(widget, 'is_muted', False):
            fg = theme['fg_muted']
        else:
            fg = theme['fg']
        widget.config(bg=bg, fg=fg)
        
    # Buttons
    elif w_class == "Button":
        btn_type = getattr(widget, 'btn_type', 'normal')
        if btn_type == 'accent':
            widget.config(
                bg=theme['accent'],
                fg=theme['bg'] if theme == THEMES['dark'] else '#ffffff',
                activebackground=theme['accent_hover'],
                activeforeground=theme['bg'] if theme == THEMES['dark'] else '#ffffff'
            )
        elif btn_type == 'green':
            widget.config(bg=theme['green'], fg='#ffffff', activebackground=theme['green_hover'], activeforeground='#ffffff')
        elif btn_type == 'red':
            widget.config(bg=theme['red'], fg='#ffffff', activebackground=theme['red_hover'], activeforeground='#ffffff')
        elif btn_type == 'orange':
            widget.config(bg=theme['orange'], fg='#ffffff', activebackground=theme['orange_hover'], activeforeground='#ffffff')
        else:
            widget.config(
                bg=theme['btn_normal_bg'],
                fg=theme['btn_normal_fg'],
                activebackground=theme['btn_normal_hover'],
                activeforeground=theme['btn_normal_fg']
            )
            
    # Checkbuttons
    elif w_class == "Checkbutton":
        bg = theme['card_bg'] if getattr(widget, 'is_card', False) else theme['bg']
        widget.config(bg=bg, fg=theme['fg'], activebackground=bg, activeforeground=theme['fg'], selectcolor=theme['btn_normal_bg'])
        
    # Scale Slider
    elif w_class == "Scale":
        bg = theme['card_bg'] if getattr(widget, 'is_card', False) else theme['bg']
        widget.config(bg=bg, fg=theme['fg'], activebackground=theme['accent'], highlightthickness=0)
        
    # Entry
    elif w_class == "Entry":
        widget.config(
            bg=theme['btn_normal_bg'],
            fg=theme['fg'],
            insertbackground=theme['fg'],
            relief=tk.FLAT,
            highlightbackground=theme['border'],
            highlightcolor=theme['accent'],
            highlightthickness=1
        )
        
    # Text History Display
    elif w_class == "Text":
        widget.config(
            bg=theme['btn_normal_bg'],
            fg=theme['fg'],
            relief=tk.FLAT,
            highlightbackground=theme['border'],
            highlightthickness=1
        )
        
    # Canvas inside ScrollFrame
    elif w_class == "Canvas":
        widget.config(bg=theme['bg'])
        
    # Recurse children
    for child in widget.winfo_children():
        apply_widget_theme(child, theme)


# Theme Toggling Engine
def toggle_theme():
    global current_theme
    if current_theme == THEMES['dark']:
        current_theme = THEMES['light']
        theme_btn.config(text="🌙 Dark Mode")
    else:
        current_theme = THEMES['dark']
        theme_btn.config(text="☀️ Light Mode")
        
    root.config(bg=current_theme['bg'])
    
    # Configure ttk styles
    style = ttk.Style()
    style.theme_use('clam')
    style.configure('TCombobox', 
                    fieldbackground=current_theme['btn_normal_bg'],
                    background=current_theme['btn_normal_bg'],
                    foreground=current_theme['fg'],
                    arrowcolor=current_theme['fg'])
    style.map('TCombobox',
              fieldbackground=[('readonly', current_theme['btn_normal_bg'])],
              foreground=[('readonly', current_theme['fg'])])
              
    apply_widget_theme(root, current_theme)
    alarms_scroll.canvas.config(bg=current_theme['bg'])
    alarms_scroll.scrollable_frame.config(bg=current_theme['bg'])
    
    refresh_alarms_list()


# CRUD Handlers
def refresh_alarms_list():
    """Renders active alarms list dynamically."""
    for child in alarms_scroll.scrollable_frame.winfo_children():
        child.destroy()
        
    alarms = get_all_alarms()
    
    if not alarms:
        no_alarms = tk.Label(
            alarms_scroll.scrollable_frame,
            text="No alarms configured. Use the creator panel to add alarms.",
            font=("Helvetica", 11, "italic")
        )
        no_alarms.is_muted = True
        no_alarms.pack(pady=30)
        apply_widget_theme(no_alarms, current_theme)
        return
        
    for index, a in enumerate(alarms):
        row = tk.Frame(alarms_scroll.scrollable_frame, bd=0)
        row.is_card = True
        row.pack(fill="x", pady=4, padx=5)
        
        row.grid_columnconfigure(0, weight=3) # time/label
        row.grid_columnconfigure(1, weight=3) # days/tone
        row.grid_columnconfigure(2, weight=2) # switch/actions
        
        # Time & Label Column
        time_text = a['time']
        # Convert time to AM/PM for easier reading
        try:
            time_obj = datetime.strptime(time_text, "%H:%M:%S")
            time_display = time_obj.strftime("%I:%M:%S %p")
        except ValueError:
            time_display = time_text
            
        time_lbl = tk.Label(row, text=time_display, font=("Helvetica", 14, "bold"))
        time_lbl.is_card = True
        time_lbl.grid(row=0, column=0, sticky="w", padx=15, pady=(8, 2))
        
        lbl_text = a['label'] if a['label'] else "Alarm"
        if a['snooze_time']:
            try:
                sz_obj = datetime.strptime(a['snooze_time'], "%H:%M:%S")
                lbl_text += f" (Snoozed: {sz_obj.strftime('%I:%M %p')})"
            except ValueError:
                lbl_text += f" (Snoozed: {a['snooze_time']})"
                
        label_lbl = tk.Label(row, text=lbl_text, font=("Helvetica", 10))
        label_lbl.is_card = True
        label_lbl.is_muted = True
        label_lbl.grid(row=1, column=0, sticky="w", padx=15, pady=(0, 8))
        
        # Repeating days and audio details
        days_str = a['repeat_days']
        if not days_str:
            days_str = "Once"
        else:
            day_list = [d.strip() for d in days_str.split(',')]
            if len(day_list) == 7:
                days_str = "Daily"
            elif set(day_list) == {"Mon", "Tue", "Wed", "Thu", "Fri"}:
                days_str = "Weekdays"
            elif set(day_list) == {"Sat", "Sun"}:
                days_str = "Weekends"
                
        days_lbl = tk.Label(row, text=f"📅 {days_str}", font=("Helvetica", 10))
        days_lbl.is_card = True
        days_lbl.grid(row=0, column=1, sticky="w", padx=10, pady=(8, 2))
        
        tone_name = os.path.basename(a['tone'])
        tone_lbl = tk.Label(row, text=f"🎵 {tone_name}", font=("Helvetica", 10))
        tone_lbl.is_card = True
        tone_lbl.is_muted = True
        tone_lbl.grid(row=1, column=1, sticky="w", padx=10, pady=(0, 8))
        
        # Action controls
        ctrl_frame = tk.Frame(row)
        ctrl_frame.is_card = True
        ctrl_frame.grid(row=0, column=2, rowspan=2, padx=15, pady=5, sticky="e")
        
        btn_text = "ON" if a['enabled'] else "OFF"
        btn_bg = "green" if a['enabled'] else "normal"
        
        toggle_btn = tk.Button(
            ctrl_frame,
            text=btn_text,
            font=("Helvetica", 9, "bold"),
            relief=tk.FLAT,
            bd=0,
            width=6,
            pady=3,
            command=lambda aid=a['id'], en=a['enabled']: toggle_alarm_handler(aid, en)
        )
        toggle_btn.btn_type = btn_bg
        toggle_btn.pack(side="left", padx=4)
        
        del_btn = tk.Button(
            ctrl_frame,
            text="🗑️",
            font=("Helvetica", 9),
            relief=tk.FLAT,
            bd=0,
            padx=5,
            pady=3,
            command=lambda aid=a['id']: delete_alarm_handler(aid)
        )
        del_btn.btn_type = "red"
        del_btn.pack(side="left", padx=4)
        
        row.config(highlightbackground=current_theme['border'], highlightthickness=1)
        
    apply_widget_theme(alarms_scroll.scrollable_frame, current_theme)


def toggle_alarm_handler(alarm_id, current_enabled):
    new_state = 0 if current_enabled else 1
    toggle_alarm(alarm_id, new_state)
    
    # If the user turns off the active ringing alarm, stop playback
    global ringing_alarm
    if ringing_alarm and ringing_alarm['id'] == alarm_id:
        dismiss_active_alarm()
        
    refresh_alarms_list()
    update_next_alarm_label()


def delete_alarm_handler(alarm_id):
    global ringing_alarm
    if ringing_alarm and ringing_alarm['id'] == alarm_id:
        dismiss_active_alarm()
        
    delete_alarm(alarm_id)
    refresh_alarms_list()
    refresh_history_list()
    update_next_alarm_label()


def add_alarm_handler():
    h = hour_var.get()
    m = minute_var.get()
    s = second_var.get()
    
    time_str = f"{h}:{m}:{s}"
    label = label_entry.get().strip()
    tone = tone_var.get()
    
    # Extract selected repeat days
    days = []
    for day, var in day_vars.items():
        if var.get():
            days.append(day)
    repeat_days = ",".join(days)
    
    if tone == "Browse custom...":
        messagebox.showerror("Error", "Please select a valid alarm tone, or browse a custom audio file.")
        return
        
    add_alarm(time_str, label, tone, 1, repeat_days)
    
    # Reset label field
    label_entry.delete(0, tk.END)
    for var in day_vars.values():
        var.set(False)
        
    refresh_alarms_list()
    update_next_alarm_label()
    messagebox.showinfo("Success", f"Alarm set successfully for {time_str}!")


def browse_custom_tone():
    file_path = filedialog.askopenfilename(
        title="Select Sound File",
        filetypes=[("Audio Files", "*.wav *.mp3")]
    )
    if file_path:
        current_vals = list(tone_menu['values'])
        if file_path not in current_vals:
            # Insert before "Browse custom..." option
            current_vals.insert(-1, file_path)
            tone_menu['values'] = current_vals
        tone_var.set(file_path)
    else:
        # Revert back to tone1
        tone_var.set("sounds/tone1.wav")


def tone_selection_changed(event):
    if tone_var.get() == "Browse custom...":
        browse_custom_tone()


def refresh_history_list():
    history_box.config(state="normal")
    history_box.delete("1.0", tk.END)
    
    logs = get_history(20)
    if not logs:
        history_box.insert(tk.END, "No recent history.")
    else:
        for log in logs:
            time_part = log['timestamp'].split(' ')[1]
            action = log['action']
            lbl = log['label'] or "Alarm"
            
            icon = "🔔" if action == "Triggered" else ("💤" if action == "Snoozed" else "✅")
            history_box.insert(tk.END, f"{icon} {time_part} | {action}: {lbl}\n")
            
    history_box.config(state="disabled")


# Ringing state overlay window
ringing_window = None
ringing_alarm = None

def show_alarm_overlay(alarm):
    global ringing_window, ringing_alarm
    ringing_alarm = alarm
    
    if ringing_window is not None:
        # Alarm overlay is already open
        return
        
    ringing_window = tk.Toplevel(root)
    ringing_window.title("Alarm Ringing")
    ringing_window.geometry("520x330")
    
    # Center modal relative to root coordinates
    rx = root.winfo_x()
    ry = root.winfo_y()
    rw = root.winfo_width()
    rh = root.winfo_height()
    ringing_window.geometry(f"+{rx + rw//2 - 260}+{ry + rh//2 - 165}")
    
    ringing_window.attributes("-topmost", True)
    ringing_window.overrideredirect(True) # Borderless window
    ringing_window.focus_force()
    ringing_window.grab_set()
    
    title_lbl = tk.Label(
        ringing_window,
        text="⏰ ALARM ACTIVE!",
        font=("Helvetica", 24, "bold"),
        fg="#ffffff"
    )
    title_lbl.pack(pady=(45, 10))
    
    alarm_desc = alarm['label'] if alarm['label'] else "Time to wake up!"
    desc_lbl = tk.Label(
        ringing_window,
        text=alarm_desc,
        font=("Helvetica", 15),
        fg="#ffffff"
    )
    desc_lbl.pack(pady=5)
    
    # Formatted alarm string
    try:
        t_obj = datetime.strptime(alarm['time'], "%H:%M:%S")
        disp_time = t_obj.strftime("%I:%M:%S %p")
    except ValueError:
        disp_time = alarm['time']
        
    time_lbl = tk.Label(
        ringing_window,
        text=f"Scheduled for {disp_time}",
        font=("Helvetica", 11, "italic"),
        fg="#e5e7eb"
    )
    time_lbl.pack(pady=(0, 35))
    
    btn_panel = tk.Frame(ringing_window)
    btn_panel.pack(fill="x", padx=40, pady=10)
    
    snooze_val_mins = snooze_var.get()
    snooze_btn = tk.Button(
        btn_panel,
        text=f"Snooze ({snooze_val_mins} Min)",
        font=("Helvetica", 11, "bold"),
        relief=tk.FLAT,
        bd=0,
        pady=10,
        bg="#f59e0b",
        fg="#ffffff",
        activebackground="#d97706",
        activeforeground="#ffffff",
        command=lambda: snooze_active_alarm(alarm)
    )
    snooze_btn.pack(side="left", fill="x", expand=True, padx=8)
    
    dismiss_btn = tk.Button(
        btn_panel,
        text="Dismiss",
        font=("Helvetica", 11, "bold"),
        relief=tk.FLAT,
        bd=0,
        pady=10,
        bg="#10b981",
        fg="#ffffff",
        activebackground="#059669",
        activeforeground="#ffffff",
        command=dismiss_active_alarm
    )
    dismiss_btn.pack(side="right", fill="x", expand=True, padx=8)
    
    # Ringing window background flashing cycle
    colors = ["#7f1d1d", "#4c0519"]
    color_idx = 0
    
    def flash():
        nonlocal color_idx
        if ringing_window and ringing_window.winfo_exists():
            bg_color = colors[color_idx]
            ringing_window.config(bg=bg_color)
            title_lbl.config(bg=bg_color)
            desc_lbl.config(bg=bg_color)
            time_lbl.config(bg=bg_color)
            btn_panel.config(bg=bg_color)
            
            color_idx = (color_idx + 1) % len(colors)
            ringing_window.after(550, flash)
            
    flash()


def snooze_active_alarm(alarm):
    global ringing_window
    s_min = int(snooze_var.get())
    snooze_target = datetime.now() + timedelta(minutes=s_min)
    snooze_target_str = snooze_target.strftime("%H:%M:%S")
    
    snooze_alarm(alarm['id'], snooze_target_str)
    log_history(alarm['id'], "Snoozed", alarm['label'])
    
    stop_tone()
    
    if ringing_window:
        ringing_window.grab_release()
        ringing_window.destroy()
        ringing_window = None
        
    refresh_alarms_list()
    refresh_history_list()
    update_next_alarm_label()


def dismiss_active_alarm():
    global ringing_window, ringing_alarm
    if ringing_alarm:
        log_history(ringing_alarm['id'], "Dismissed", ringing_alarm['label'])
        stop_tone()
        
    if ringing_window:
        ringing_window.grab_release()
        ringing_window.destroy()
        ringing_window = None
        
    refresh_alarms_list()
    refresh_history_list()
    update_next_alarm_label()


def trigger_callback_main_thread(alarm):
    """Bridge function to coordinate background trigger event on main GUI thread."""
    root.after(0, show_alarm_overlay, alarm)


# Dynamic status display clocks
def update_digital_clock():
    now = datetime.now()
    time_str = now.strftime("%H:%M:%S")
    date_str = now.strftime("%A, %B %d, %Y")
    
    clock_lbl.config(text=time_str)
    date_lbl.config(text=date_str)
    
    root.after(200, update_digital_clock)


def update_next_alarm_label():
    next_alarm_lbl.config(text=get_next_alarm_string())
    # Periodically run status check
    root.after(5000, update_next_alarm_label)


def volume_slider_changed(val):
    v = float(val) / 100.0
    set_volume(v)


# Root layout setup
root = tk.Tk()
root.title("Premium Alarm Clock")
root.geometry("880x685")
root.resizable(False, False)

# Main Application Frame layout
main_container = tk.Frame(root)
main_container.pack(fill="both", expand=True, padx=20, pady=15)

# TOP HEADER Frame
header_frame = tk.Frame(main_container)
header_frame.pack(fill="x", pady=(0, 15))

title_label = tk.Label(header_frame, text="⏰ PREMIUM ALARM CLOCK", font=("Helvetica", 16, "bold"))
title_label.pack(side="left")

theme_btn = tk.Button(
    header_frame,
    text="☀️ Light Mode",
    font=("Helvetica", 9, "bold"),
    relief=tk.FLAT,
    bd=0,
    padx=12,
    pady=6,
    command=toggle_theme
)
theme_btn.pack(side="right")

# CONTENT FRAME (Two-Columns layout)
content_frame = tk.Frame(main_container)
content_frame.pack(fill="both", expand=True)
content_frame.grid_columnconfigure(0, weight=1, minsize=410)
content_frame.grid_columnconfigure(1, weight=1, minsize=410)

# LEFT COLUMN FRAME
left_column = tk.Frame(content_frame)
left_column.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

# Clock Display Panel
clock_panel = tk.LabelFrame(left_column, text="Current Time", padx=15, pady=15)
clock_panel.is_card = True
clock_panel.pack(fill="x", pady=(0, 12))

clock_lbl = tk.Label(clock_panel, text="00:00:00", font=("Helvetica", 36, "bold"), fg="#00f2fe")
clock_lbl.is_card = True
clock_lbl.is_accent = True
clock_lbl.pack()

date_lbl = tk.Label(clock_panel, text="Saturday, June 20, 2026", font=("Helvetica", 11))
date_lbl.is_card = True
date_lbl.is_muted = True
date_lbl.pack(pady=(4, 0))

# Next Active Alarm indicator
next_alarm_lbl = tk.Label(clock_panel, text="Searching schedules...", font=("Helvetica", 10, "italic"))
next_alarm_lbl.is_card = True
next_alarm_lbl.pack(pady=(8, 0))

# System configuration settings
settings_panel = tk.LabelFrame(left_column, text="Quick Configuration", padx=15, pady=12)
settings_panel.is_card = True
settings_panel.pack(fill="x", pady=(0, 12))

# Volume Slider
vol_frame = tk.Frame(settings_panel)
vol_frame.is_card = True
vol_frame.pack(fill="x", pady=2)

tk.Label(vol_frame, text="🔊 Alarm Volume:", font=("Helvetica", 10)).pack(side="left")
vol_slider = tk.Scale(vol_frame, from_=0, to=100, orient="horizontal", command=volume_slider_changed)
vol_slider.is_card = True
vol_slider.set(70) # default volume
vol_slider.pack(side="right", fill="x", expand=True, padx=(10, 0))

# Snooze configuration
snooze_frame = tk.Frame(settings_panel)
snooze_frame.is_card = True
snooze_frame.pack(fill="x", pady=(10, 2))

tk.Label(snooze_frame, text="💤 Snooze Duration (min):", font=("Helvetica", 10)).pack(side="left")
snooze_var = tk.StringVar(value="5")
snooze_cb = ttk.Combobox(snooze_frame, textvariable=snooze_var, values=["1", "2", "5", "10", "15", "20", "30"], width=5, state="readonly")
snooze_cb.pack(side="right")

# History Log panel
history_panel = tk.LabelFrame(left_column, text="Activity Logs", padx=15, pady=10)
history_panel.is_card = True
history_panel.pack(fill="both", expand=True)

history_box = tk.Text(history_panel, font=("Consolas", 9), height=8)
history_box.pack(fill="both", expand=True)


# RIGHT COLUMN FRAME (Creator panel)
right_column = tk.Frame(content_frame)
right_column.grid(row=0, column=1, sticky="nsew", padx=(10, 0))

creator_panel = tk.LabelFrame(right_column, text="Create Alarm", padx=15, pady=15)
creator_panel.is_card = True
creator_panel.pack(fill="both", expand=True)

# Time Selectors
time_select_frame = tk.Frame(creator_panel)
time_select_frame.is_card = True
time_select_frame.pack(fill="x", pady=(0, 10))

# Hours dropdown
tk.Label(time_select_frame, text="Hour", font=("Helvetica", 9, "bold")).grid(row=0, column=0, padx=5, pady=(0, 2))
hour_var = tk.StringVar()
hour_menu = ttk.Combobox(time_select_frame, textvariable=hour_var, values=[f"{i:02}" for i in range(24)], width=5, state="readonly")
hour_menu.grid(row=1, column=0, padx=5)

# Minutes dropdown
tk.Label(time_select_frame, text="Min", font=("Helvetica", 9, "bold")).grid(row=0, column=1, padx=5, pady=(0, 2))
minute_var = tk.StringVar()
minute_menu = ttk.Combobox(time_select_frame, textvariable=minute_var, values=[f"{i:02}" for i in range(60)], width=5, state="readonly")
minute_menu.grid(row=1, column=1, padx=5)

# Seconds dropdown
tk.Label(time_select_frame, text="Sec", font=("Helvetica", 9, "bold")).grid(row=0, column=2, padx=5, pady=(0, 2))
second_var = tk.StringVar()
second_menu = ttk.Combobox(time_select_frame, textvariable=second_var, values=[f"{i:02}" for i in range(60)], width=5, state="readonly")
second_menu.grid(row=1, column=2, padx=5)

# Initialize selector fields to current time
now = datetime.now()
hour_menu.set(f"{now.hour:02}")
minute_menu.set(f"{now.minute:02}")
second_menu.set(f"{now.second:02}")

# Alarm label configuration
label_frame = tk.Frame(creator_panel)
label_frame.is_card = True
label_frame.pack(fill="x", pady=8)

tk.Label(label_frame, text="🏷️ Alarm Label:", font=("Helvetica", 10)).pack(side="left")
label_entry = tk.Entry(label_frame, font=("Helvetica", 10))
label_entry.pack(side="right", fill="x", expand=True, padx=(10, 0))

# Tone Selection drop menu
tone_frame = tk.Frame(creator_panel)
tone_frame.is_card = True
tone_frame.pack(fill="x", pady=8)

tk.Label(tone_frame, text="🎵 Ring Tone:", font=("Helvetica", 10)).pack(side="left")
tone_var = tk.StringVar(value="sounds/tone1.wav")
tone_menu = ttk.Combobox(
    tone_frame,
    textvariable=tone_var,
    values=["sounds/tone1.wav", "sounds/tone2.wav", "sounds/tone3.wav", "Browse custom..."],
    state="readonly"
)
tone_menu.pack(side="right", fill="x", expand=True, padx=(10, 0))
tone_menu.bind("<<ComboboxSelected>>", tone_selection_changed)

# Repeat days configuration checkboxes
days_frame = tk.Frame(creator_panel)
days_frame.is_card = True
days_frame.pack(fill="x", pady=(12, 10))

tk.Label(days_frame, text="📅 Repeat Options:", font=("Helvetica", 10)).pack(anchor="w", pady=(0, 5))

days_row = tk.Frame(days_frame)
days_row.is_card = True
days_row.pack(fill="x")

day_vars = {}
for idx, day in enumerate(["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]):
    var = tk.BooleanVar(value=False)
    day_vars[day] = var
    cb = tk.Checkbutton(days_row, text=day, variable=var, font=("Helvetica", 9))
    cb.is_card = True
    cb.pack(side="left", expand=True)

# Add Alarm Action button
add_btn = tk.Button(
    creator_panel,
    text="➕ ADD ALARM",
    font=("Helvetica", 11, "bold"),
    relief=tk.FLAT,
    bd=0,
    pady=10,
    command=add_alarm_handler
)
add_btn.btn_type = "accent"
add_btn.pack(fill="x", side="bottom")


# BOTTOM PANEL FRAME (Scrollable Alarms List)
bottom_row = tk.Frame(main_container)
bottom_row.pack(fill="both", expand=True, pady=(15, 0))

list_panel = tk.LabelFrame(bottom_row, text="Scheduled Alarms List", padx=10, pady=10)
list_panel.is_card = True
list_panel.pack(fill="both", expand=True)

alarms_scroll = ScrollableFrame(list_panel)
alarms_scroll.pack(fill="both", expand=True)


# Initialize GUI Styling & Start background components
toggle_theme() # apply default theme layout colors
refresh_alarms_list()
refresh_history_list()

update_digital_clock()
update_next_alarm_label()

# Bind close window protocols
def on_close():
    stop_tone()
    root.destroy()

root.protocol("WM_DELETE_WINDOW", on_close)

# Start backend monitors
start_monitor(trigger_callback_main_thread)

root.mainloop()
