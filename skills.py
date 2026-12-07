"""
JARVIS - Skills Module
All the things Jarvis can DO (open apps, play videos, system control, etc.)
"""

import os
import subprocess
import webbrowser
import datetime
import urllib.parse
import glob
import ctypes
from config import APPS, WEBSITES, LOCAL_MUSIC_FOLDER, LOCAL_VIDEO_FOLDER, AUTO_MIRROR_USB

try:
    from memory_manager import (
        remember_fact, recall_memories, format_memories_for_speech,
        forget_memory, clear_all_memories, open_log_file, log_activity
    )
except ImportError:
    remember_fact = lambda x: "Memory module unavailable."
    recall_memories = lambda q=None: []
    format_memories_for_speech = lambda q=None: "Memory system offline."
    forget_memory = lambda q: (False, "Memory system offline.")
    clear_all_memories = lambda: "Memory system offline."
    open_log_file = lambda w="chat": (False, "Memory log unavailable.")
    log_activity = lambda e, d="": None

try:
    from security_vault import (
        encrypt_text, decrypt_text, encrypt_file, decrypt_file,
        get_vault_status, get_or_create_master_key
    )
except ImportError:
    encrypt_text = lambda t, p=None: "Encryption vault unavailable."
    decrypt_text = lambda t, p=None: (False, "Encryption vault unavailable.")
    encrypt_file = lambda f, o=None, p=None: (False, "Encryption vault unavailable.")
    decrypt_file = lambda f, o=None, p=None: (False, "Encryption vault unavailable.")
    get_vault_status = lambda: {"engine": "Unavailable"}
    get_or_create_master_key = lambda: b""

try:
    from screen_mirror import (
        show_screen, capture_screen, analyze_screen_with_ai,
        start_screen_mirroring, stop_screen_mirroring,
        open_windows_projection, is_mirroring_active, get_mirroring_url,
        mirror_connected_device, get_connected_devices
    )
except ImportError:
    show_screen = lambda: "Screen mirror module unavailable."
    capture_screen = lambda p=None: (False, "Screen mirror module unavailable.")
    analyze_screen_with_ai = lambda p="": "Screen vision unavailable."
    start_screen_mirroring = lambda p=8765, b=True: (False, "Screen mirror unavailable.")
    stop_screen_mirroring = lambda: (False, "Screen mirror unavailable.")
    open_windows_projection = lambda: "Projection unavailable."
    is_mirroring_active = lambda: False
    get_mirroring_url = lambda: ""
    mirror_connected_device = lambda: (False, "Connected device mirror unavailable.")
    get_connected_devices = lambda: []

try:
    from stock_agent import handle_stock_command, get_stock_report, get_market_overview
except ImportError:
    handle_stock_command = lambda t: (False, "")
    get_stock_report = lambda c: "Stock market system unavailable."
    get_market_overview = lambda: "Stock market system unavailable."

try:
    from flight_radar import handle_flight_command, get_overhead_planes_report, get_plane_frequency_report
except ImportError:
    handle_flight_command = lambda t: (False, "")
    get_overhead_planes_report = lambda c=None: "Flight radar module unavailable."
    get_plane_frequency_report = lambda: "Flight radar module unavailable."

try:
    from device_tracker import handle_device_or_call_command, find_phone_signal, lookup_phone_number
except ImportError:
    handle_device_or_call_command = lambda t: (False, "")
    find_phone_signal = lambda open_google_fallback=False: "Device tracker unavailable."
    lookup_phone_number = lambda n: "Call tracker unavailable."

try:
    from local_llm import get_offline_status, start_llama_server
    from brain import is_offline_mode, set_offline_mode
except ImportError:
    get_offline_status = lambda: "Offline status unavailable."
    start_llama_server = lambda: (False, "Local LLM module unavailable.")
    is_offline_mode = lambda: False
    set_offline_mode = lambda f: None

try:
    from emergency_radio import handle_radio_command, refresh_emergency_cache
except ImportError:
    handle_radio_command = lambda t: (False, "")
    refresh_emergency_cache = lambda: None

try:
    from translator import handle_translate_command
except ImportError:
    handle_translate_command = lambda t: (False, "")

try:
    from health_monitor import handle_health_command, start_health_server, stop_health_server, get_health_status
except ImportError:
    handle_health_command = lambda t: (False, "")
    start_health_server = lambda h="0.0.0.0", p=8766: (False, "Health monitor unavailable.")
    stop_health_server = lambda: (False, "Health monitor unavailable.")
    get_health_status = lambda: "Health monitor unavailable."


# ─────────────────────────────────────────────
#  APP CONTROL
# ─────────────────────────────────────────────

def open_anything(target: str) -> str:
    """
    Intelligently opens anything on the screen that the user asks for:
    - Installed desktop apps / programs
    - Windows tools & settings (control panel, settings, camera, bluetooth, etc.)
    - Common websites / URLs
    - Folders & files (Desktop, Downloads, Documents, etc.)
    - Universal Windows search / start fallback
    """
    clean_target = target.lower().strip().rstrip(".").rstrip(",")
    if not clean_target:
        return "What would you like me to open, sir?"

    # 1. Check direct App configurations
    for key, path in APPS.items():
        if key == clean_target or key in clean_target:
            try:
                subprocess.Popen(path, shell=True)
                return f"Opening {key}, sir."
            except Exception as e:
                return f"Attempted to open {key}, but encountered: {e}"

    # 2. Check direct Websites
    for site, url in WEBSITES.items():
        if site in clean_target:
            webbrowser.open(url)
            return f"Opening {site}, sir."

    # 3. Windows Modern System Settings / URIs
    system_uris = {
        "settings": "ms-settings:",
        "windows settings": "ms-settings:",
        "system settings": "ms-settings:",
        "wifi": "ms-settings:network-wifi",
        "wi-fi": "ms-settings:network-wifi",
        "bluetooth": "ms-settings:bluetooth",
        "display": "ms-settings:display",
        "sound": "ms-settings:sound",
        "battery": "ms-settings:batterysaver",
        "power": "ms-settings:powersleep",
        "windows update": "ms-settings:windowsupdate",
        "update": "ms-settings:windowsupdate",
        "camera": "microsoft.windows.camera:",
        "photos": "ms-photos:",
        "store": "ms-windows-store:",
        "microsoft store": "ms-windows-store:",
        "control panel": "control",
        "device manager": "devmgmt.msc",
        "disk management": "diskmgmt.msc",
    }
    for k, uri in system_uris.items():
        if clean_target == k or clean_target.startswith(k):
            try:
                os.system(f"start {uri}")
                return f"Opening {k}, sir."
            except Exception:
                pass

    # 4. Standard User Folders
    user_home = os.path.expanduser("~")
    folder_map = {
        "downloads": os.path.join(user_home, "Downloads"),
        "desktop": os.path.join(user_home, "Desktop"),
        "documents": os.path.join(user_home, "Documents"),
        "pictures": os.path.join(user_home, "Pictures"),
        "music": LOCAL_MUSIC_FOLDER or os.path.join(user_home, "Music"),
        "videos": LOCAL_VIDEO_FOLDER or os.path.join(user_home, "Videos"),
        "c drive": "C:\\",
        "e drive": "E:\\",
        "d drive": "D:\\",
    }
    for name, path in folder_map.items():
        if name in clean_target:
            if os.path.exists(path):
                os.startfile(path)
                return f"Opening your {name} folder, sir."

    # 5. Specific URL check
    if clean_target.startswith("http://") or clean_target.startswith("https://") or clean_target.endswith(".com") or clean_target.endswith(".org") or clean_target.endswith(".in") or clean_target.endswith(".io") or clean_target.endswith(".net"):
        url = clean_target if clean_target.startswith("http") else f"https://{clean_target}"
        webbrowser.open(url)
        return f"Opening {clean_target}, sir."

    # 6. Windows Shell execution (powershell start / explorer / cmd)
    try:
        # Try running executable or registered shell handler directly
        os.system(f'start "" "{clean_target}"')
        return f"Opening {target}, sir."
    except Exception:
        pass

    # 7. Fallback: Search and open via Google
    webbrowser.open(f"https://www.google.com/search?q={urllib.parse.quote(target)}")
    return f"I have searched for and brought up {target} on your screen, sir."


def open_app(app_name: str) -> str:
    """Open an application or target using the unified open_anything handler."""
    return open_anything(app_name)


def close_app(app_name: str) -> str:
    """Close a running application by name using taskkill."""
    name = app_name.lower().strip()
    # Map common spoken names to .exe names
    exe_map = {
        "chrome": "chrome.exe", "google chrome": "chrome.exe",
        "notepad": "notepad.exe", "calculator": "calc.exe",
        "vs code": "Code.exe", "vscode": "Code.exe",
        "vlc": "vlc.exe", "spotify": "Spotify.exe",
        "discord": "Discord.exe", "telegram": "Telegram.exe",
    }
    exe = exe_map.get(name, name if name.endswith(".exe") else name + ".exe")
    result = subprocess.run(
        ["taskkill", "/IM", exe, "/F"],
        capture_output=True, text=True
    )
    if result.returncode == 0:
        return f"Closed {exe}."
    return f"Could not find '{app_name}' running."


# ─────────────────────────────────────────────
#  WEB & YOUTUBE
# ─────────────────────────────────────────────

def open_website(site_name: str) -> str:
    """Open a website by name or URL."""
    name = site_name.lower().strip()

    # Check config WEBSITES dict
    for key, url in WEBSITES.items():
        if key in name or name in key:
            webbrowser.open(url)
            return f"Opening {key}."

    # If it looks like a URL
    if "." in name and " " not in name:
        url = name if name.startswith("http") else f"https://{name}"
        webbrowser.open(url)
        return f"Opening {url}."

    # Otherwise search Google
    query = urllib.parse.quote(name)
    webbrowser.open(f"https://www.google.com/search?q={query}")
    return f"Searching Google for '{site_name}'."


def play_youtube(query: str) -> str:
    """Search and play a YouTube video."""
    encoded = urllib.parse.quote(query)
    # Opens YouTube search and auto-plays first result
    url = f"https://www.youtube.com/results?search_query={encoded}"
    webbrowser.open(url)
    return f"Playing '{query}' on YouTube."


def search_web(query: str) -> str:
    """Search Google for anything."""
    encoded = urllib.parse.quote(query)
    webbrowser.open(f"https://www.google.com/search?q={encoded}")
    return f"Searching for '{query}'."


# ─────────────────────────────────────────────
#  LOCAL FILES & MEDIA
# ─────────────────────────────────────────────

def play_local_video(query: str) -> str:
    """Find and play a local video file."""
    search_dirs = [LOCAL_VIDEO_FOLDER, r"C:\Users\HP\Downloads", r"C:\Users\HP\Desktop"]
    extensions = ["*.mp4", "*.mkv", "*.avi", "*.mov", "*.wmv"]

    for folder in search_dirs:
        if os.path.exists(folder):
            for ext in extensions:
                matches = glob.glob(os.path.join(folder, "**", ext), recursive=True)
                for f in matches:
                    if query.lower() in os.path.basename(f).lower():
                        os.startfile(f)
                        return f"Playing '{os.path.basename(f)}'."

    return f"Couldn't find '{query}' locally. Want me to search YouTube instead?"


def play_local_music(query: str) -> str:
    """Find and play a local music file."""
    search_dirs = [LOCAL_MUSIC_FOLDER, r"C:\Users\HP\Downloads", r"C:\Users\HP\Desktop"]
    extensions = ["*.mp3", "*.wav", "*.flac", "*.m4a", "*.aac"]

    for folder in search_dirs:
        if os.path.exists(folder):
            for ext in extensions:
                matches = glob.glob(os.path.join(folder, "**", ext), recursive=True)
                for f in matches:
                    if query.lower() in os.path.basename(f).lower():
                        os.startfile(f)
                        return f"Playing '{os.path.basename(f)}'."

    # Fallback: search YouTube Music
    encoded = urllib.parse.quote(query)
    webbrowser.open(f"https://music.youtube.com/search?q={encoded}")
    return f"Couldn't find locally. Playing '{query}' on YouTube Music."


def open_file(path: str) -> str:
    """Open any file with its default app."""
    if os.path.exists(path):
        os.startfile(path)
        return f"Opened '{path}'."
    return f"File not found: {path}"


# ─────────────────────────────────────────────
#  SYSTEM CONTROL
# ─────────────────────────────────────────────

def get_time() -> str:
    now = datetime.datetime.now()
    return f"The current time is {now.strftime('%I:%M %p')}, Sir."


def get_date() -> str:
    now = datetime.datetime.now()
    return f"Today is {now.strftime('%A, %d %B %Y')}, Sir."


def get_schedule() -> str:
    """Provide a full Tony Stark style intelligence briefing with time, date, market status, and reminders."""
    now = datetime.datetime.now()
    time_str = now.strftime("%I:%M %p")
    date_str = now.strftime("%A, %d %B %Y")

    # Check market session (NSE/BSE trading hours are 9:15 AM to 3:30 PM IST on weekdays)
    is_weekday = now.weekday() < 5
    hour, minute = now.hour, now.minute
    total_mins = hour * 60 + minute
    market_open_mins = 9 * 60 + 15
    market_close_mins = 15 * 60 + 30

    if is_weekday:
        if total_mins < market_open_mins:
            market_status = "Indian financial markets open at 9:15 AM IST"
        elif total_mins <= market_close_mins:
            market_status = "Indian financial markets are currently active in live trading session"
        else:
            market_status = "Indian financial markets have closed for the day"
    else:
        market_status = "Financial markets are closed for the weekend"

    # Check any stored reminders or notes
    reminders = recall_memories("reminder") + recall_memories("schedule") + recall_memories("task")
    notes = ""
    if reminders:
        items = [r.get("text", "") for r in reminders[:3] if r.get("text")]
        if items:
            notes = f" Key active agenda items: {'. '.join(items)}."

    return (
        f"Intelligence Briefing, Sir. It is currently {time_str} on {date_str}. "
        f"{market_status}. All primary desktop systems and AI cores are operating at peak efficiency.{notes} "
        f"What is our primary objective?"
    )


def get_battery() -> str:
    """Get battery status using Windows WMIC."""
    try:
        result = subprocess.run(
            ["wmic", "path", "Win32_Battery", "get", "EstimatedChargeRemaining,BatteryStatus"],
            capture_output=True, text=True, timeout=5
        )
        lines = [l.strip() for l in result.stdout.strip().splitlines() if l.strip()]
        if len(lines) >= 2:
            values = lines[1].split()
            if len(values) >= 2:
                charge, status_code = values[0], values[1]
                status = "charging" if status_code == "2" else "on battery"
                return f"Battery is at {charge}%, {status}."
    except Exception:
        pass
    return "Could not read battery status."


def get_system_info() -> str:
    """Get accurate system specs, CPU, RAM, and diagnostic status using native Windows APIs."""
    specs = []
    
    # 1. CPU
    try:
        cpu_name = os.environ.get("PROCESSOR_IDENTIFIER", "Standard Multi-core CPU")
        cpu_count = os.cpu_count() or 4
        specs.append(f"Processor: {cpu_name} with {cpu_count} logical cores")
    except Exception:
        pass

    # 2. RAM using GlobalMemoryStatusEx via ctypes (100% reliable on all Windows)
    try:
        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]
        stat = MEMORYSTATUSEX()
        stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
            total_gb = round(stat.ullTotalPhys / (1024 ** 3), 1)
            avail_gb = round(stat.ullAvailPhys / (1024 ** 3), 1)
            used_gb = round(total_gb - avail_gb, 1)
            load = stat.dwMemoryLoad
            specs.append(f"Memory: {used_gb} GB used out of {total_gb} GB total ({load}% load)")
    except Exception:
        pass

    # 3. Storage
    try:
        import shutil
        total, used, free = shutil.disk_usage("C:\\")
        specs.append(f"Primary Drive C: {round(free / (1024**3), 1)} GB free out of {round(total / (1024**3), 1)} GB")
    except Exception:
        pass

    # 4. OS
    try:
        import platform
        specs.append(f"Operating System: Windows {platform.release()} ({platform.architecture()[0]})")
    except Exception:
        pass

    if specs:
        details = ". ".join(specs)
        return f"System diagnostic completed successfully, Sir: {details}."
    return "Diagnostic attempted, but hardware telemetry is currently restricted."


def volume_up() -> str:
    for _ in range(5):
        ctypes.windll.user32.keybd_event(0xAF, 0, 0, 0)  # VK_VOLUME_UP
        ctypes.windll.user32.keybd_event(0xAF, 0, 2, 0)
    return "Volume increased."


def volume_down() -> str:
    for _ in range(5):
        ctypes.windll.user32.keybd_event(0xAE, 0, 0, 0)  # VK_VOLUME_DOWN
        ctypes.windll.user32.keybd_event(0xAE, 0, 2, 0)
    return "Volume decreased."


def mute_volume() -> str:
    ctypes.windll.user32.keybd_event(0xAD, 0, 0, 0)  # VK_VOLUME_MUTE
    ctypes.windll.user32.keybd_event(0xAD, 0, 2, 0)
    return "Volume muted."


def shutdown_pc() -> str:
    os.system("shutdown /s /t 5")
    return "Shutting down in 5 seconds. Goodbye, sir."


def restart_pc() -> str:
    os.system("shutdown /r /t 5")
    return "Restarting in 5 seconds."


def lock_pc() -> str:
    ctypes.windll.user32.LockWorkStation()
    return "PC locked."


def sleep_pc() -> str:
    os.system("rundll32.exe powrprof.dll,SetSuspendState 0,1,0")
    return "Going to sleep."


def take_screenshot() -> str:
    try:
        import pyautogui  # type: ignore[import-not-found]
    except ImportError:
        return "Screenshot failed: pyautogui is not installed. Please install it with 'pip install pyautogui'."

    try:
        path = os.path.join(
            os.path.expanduser("~"),
            "Desktop",
            f"screenshot_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.png",
        )
        pyautogui.screenshot(path)
        return "Screenshot saved to Desktop."
    except Exception as e:
        return f"Screenshot failed: {e}"


# ─────────────────────────────────────────────
#  PERSISTENT MEMORY & LOGGING SKILLS
# ─────────────────────────────────────────────

def handle_memory_command(t: str, original_text: str) -> tuple[bool, str]:
    """Handle persistent memory and log inspection requests."""
    # 1. Open log file
    if any(p in t for p in ["open log file", "open chat log", "open logs", "view log", "show log file", "show logs", "open conversation log", "view conversation log"]):
        ok, msg = open_log_file("chat")
        return True, msg
    if any(p in t for p in ["open activity log", "open system log"]):
        ok, msg = open_log_file("activity")
        return True, msg

    # 2. Recall / Show memories
    if any(p == t or t.startswith(p) for p in [
        "what do you remember", "what do you know about me",
        "show memory", "show memories", "list memory", "list memories",
        "my memories", "recall memories", "view memories"
    ]):
        return True, format_memories_for_speech()

    # 3. Query memory: "what did i say about X", "what did i tell you about X", "search memory for X"
    for prefix in ["what did i say about ", "what did i tell you about ", "search memory for ", "search memory ", "recall "]:
        if t.startswith(prefix):
            query = t[len(prefix):].strip()
            if query:
                return True, format_memories_for_speech(query)

    # 4. Remember fact: "remember that X", "remember to X", "remember X"
    if t.startswith("remember ") or t.startswith("jarvis remember "):
        clean_text = original_text.strip()
        for p in ["jarvis remember that", "jarvis remember to", "jarvis remember", "remember that", "remember to", "remember"]:
            if clean_text.lower().startswith(p):
                clean_text = clean_text[len(p):].strip()
                break
        res = remember_fact(clean_text)
        return True, res

    # 5. Forget memory
    if any(t.startswith(p) for p in ["forget that ", "forget about ", "forget ", "delete memory "]):
        for prefix in ["forget that ", "forget about ", "forget ", "delete memory "]:
            if t.startswith(prefix):
                target = t[len(prefix):].strip()
                ok, msg = forget_memory(target)
                return True, msg

    # 6. Clear all memories
    if any(p in t for p in ["clear all memories", "wipe memory", "clear memory", "wipe all memories"]):
        return True, clear_all_memories()

    return False, ""


# ─────────────────────────────────────────────
#  SECURITY & CRYPTOGRAPHIC SKILLS
# ─────────────────────────────────────────────

def _copy_to_clipboard(text: str):
    """Copy text to clipboard silently via tkinter."""
    try:
        import tkinter as tk
        r = tk.Tk()
        r.withdraw()
        r.clipboard_clear()
        r.clipboard_append(text)
        r.update()
        r.destroy()
    except Exception:
        pass


def handle_security_command(t: str, original_text: str) -> tuple[bool, str]:
    """Handle encryption and decryption of any arbitrary text or file."""
    # Status
    if any(w in t for w in ["vault status", "encryption status", "cryptography status"]):
        status = get_vault_status()
        return True, f"Security vault is fully active, sir. Cipher engine: {status['engine']}. Master key registered."

    if any(w in t for w in ["show encryption key", "get encryption key", "master key"]):
        key = get_or_create_master_key().decode('ascii', errors='ignore')
        _copy_to_clipboard(key)
        return True, f"Master encryption key retrieved and copied to clipboard, sir: {key[:8]}... (truncated for security)."

    # 1. FILE ENCRYPTION
    # "encrypt file <path> [with password <pwd>]"
    if t.startswith("encrypt file ") or "encrypt file " in t:
        raw = original_text.strip()
        idx = raw.lower().find("encrypt file ")
        content = raw[idx + len("encrypt file "):].strip()
        password = None
        if " with password " in content.lower():
            p_idx = content.lower().find(" with password ")
            password = content[p_idx + len(" with password "):].strip()
            content = content[:p_idx].strip()
        elif " with key " in content.lower():
            p_idx = content.lower().find(" with key ")
            password = content[p_idx + len(" with key "):].strip()
            content = content[:p_idx].strip()

        path = content.strip("\"'")
        ok, msg = encrypt_file(path, password=password)
        log_activity("FILE_ENCRYPT", f"Path: {path}, Success: {ok}")
        return True, msg

    # 2. FILE DECRYPTION
    # "decrypt file <path> [with password <pwd>]"
    if t.startswith("decrypt file ") or "decrypt file " in t:
        raw = original_text.strip()
        idx = raw.lower().find("decrypt file ")
        content = raw[idx + len("decrypt file "):].strip()
        password = None
        if " with password " in content.lower():
            p_idx = content.lower().find(" with password ")
            password = content[p_idx + len(" with password "):].strip()
            content = content[:p_idx].strip()
        elif " with key " in content.lower():
            p_idx = content.lower().find(" with key ")
            password = content[p_idx + len(" with key "):].strip()
            content = content[:p_idx].strip()

        path = content.strip("\"'")
        ok, msg = decrypt_file(path, password=password)
        log_activity("FILE_DECRYPT", f"Path: {path}, Success: {ok}")
        return True, msg

    # 3. TEXT ENCRYPTION
    # "encrypt text <data>", "encrypt message <data>", "encrypt <data> with password <pwd>"
    if t.startswith("encrypt "):
        raw = original_text.strip()
        content = raw[len("encrypt "):].strip()
        if content.lower().startswith("text "):
            content = content[5:].strip()
        elif content.lower().startswith("message "):
            content = content[8:].strip()

        # If content matches a real file path on disk, encrypt as file!
        clean_cand = content.strip("\"'")
        if os.path.exists(clean_cand) and os.path.isfile(clean_cand):
            ok, msg = encrypt_file(clean_cand)
            return True, msg

        password = None
        if " with password " in content.lower():
            p_idx = content.lower().find(" with password ")
            password = content[p_idx + len(" with password "):].strip()
            content = content[:p_idx].strip()
        elif " with key " in content.lower():
            p_idx = content.lower().find(" with key ")
            password = content[p_idx + len(" with key "):].strip()
            content = content[:p_idx].strip()

        if not content:
            return True, "What text would you like me to encrypt, sir?"

        token = encrypt_text(content, password=password)
        _copy_to_clipboard(token)
        log_activity("TEXT_ENCRYPT", f"Length: {len(content)} chars")
        return True, f"Encrypted successfully and copied to clipboard, sir:\n{token}"

    # 4. TEXT DECRYPTION
    # "decrypt text <data>", "decrypt message <data>", "decrypt <data> with password <pwd>"
    if t.startswith("decrypt "):
        raw = original_text.strip()
        content = raw[len("decrypt "):].strip()
        if content.lower().startswith("text "):
            content = content[5:].strip()
        elif content.lower().startswith("message "):
            content = content[8:].strip()

        # If content matches an encrypted file on disk, decrypt as file!
        clean_cand = content.strip("\"'")
        if os.path.exists(clean_cand) and os.path.isfile(clean_cand):
            ok, msg = decrypt_file(clean_cand)
            return True, msg

        password = None
        if " with password " in content.lower():
            p_idx = content.lower().find(" with password ")
            password = content[p_idx + len(" with password "):].strip()
            content = content[:p_idx].strip()
        elif " with key " in content.lower():
            p_idx = content.lower().find(" with key ")
            password = content[p_idx + len(" with key "):].strip()
            content = content[:p_idx].strip()

        if not content:
            return True, "Please provide the encrypted ciphertext you wish to decrypt, sir."

        ok, result = decrypt_text(content, password=password)
        if ok:
            _copy_to_clipboard(result)
            log_activity("TEXT_DECRYPT", "Success")
            return True, f"Decryption successful, sir: '{result}' (copied to clipboard)."
        else:
            return True, f"Decryption attempt failed, sir: {result}"

    return False, ""


# ─────────────────────────────────────────────
#  SCREEN MIRRORING & VISION SKILLS
# ─────────────────────────────────────────────

# Global flag for pending confirmation
_pending_mirror_request = False

def handle_screen_command(t: str, original_text: str) -> tuple[bool, str]:
    """Handle screen mirroring, screen display, connected device mirroring, and multimodal screen vision."""
    global _pending_mirror_request

    # Check for confirmation responses
    if _pending_mirror_request:
        if any(w in t for w in ["yes", "allow", "confirm", "proceed", "sure", "start", "do it"]):
            _pending_mirror_request = False
            ok, msg = mirror_connected_device()
            return True, f"Permission granted, Sir. {msg}"
        elif any(w in t for w in ["no", "cancel", "stop", "abort", "don't"]):
            _pending_mirror_request = False
            return True, "Operation cancelled, Sir. Screen mirroring will not be initiated."

    # 0. Connected device mirroring (broken screen phone / USB connected device)
    if any(p in t for p in [
        "mirror connected device", "mirror device", "mirror my phone",
        "mirror phone", "usb mirror", "mirror usb", "mirror broken screen",
        "control phone", "control device", "connect to phone"
    ]):
        # If AUTO_MIRROR_USB is True, skip the permission prompt and mirror immediately
        if AUTO_MIRROR_USB:
            ok, msg = mirror_connected_device()
            return True, msg
        # Otherwise ask for permission first
        devices = get_connected_devices()
        dev_desc = f"device [{devices[0]}]" if devices else "external device"
        _pending_mirror_request = True
        return True, (
            f"Sir, I have located the connected {dev_desc} over USB. "
            f"Accessing screen and remote input requires your explicit authorization. "
            f"Would you like me to proceed with mirroring and controlling this device? (Say 'Yes' or 'Allow')"
        )

    # 1. Stop screen mirroring
    if any(p in t for p in ["stop screen mirroring", "stop mirroring", "close screen mirroring", "stop screen mirror", "stop screen share"]):
        ok, msg = stop_screen_mirroring()
        return True, msg

    # 2. Start screen mirroring
    if any(p in t for p in [
        "start screen mirroring", "start mirroring", "screen mirroring",
        "mirror screen", "mirror my screen", "screen mirror", "start screen mirror",
        "share screen", "screen share", "start screen share"
    ]):
        ok, msg = start_screen_mirroring()
        return True, msg

    # 3. Mirror status / Link
    if any(p in t for p in ["mirror link", "mirror url", "screen mirror link", "mirroring status"]):
        if is_mirroring_active():
            url = get_mirroring_url()
            return True, f"Screen mirror broadcast is active at {url}, sir. It has been copied to your clipboard."
        return True, "Screen mirroring is currently offline, sir. Say 'start screen mirroring' whenever you wish to broadcast."

    # 4. Windows Project / Cast
    if any(p in t for p in ["project screen", "cast screen", "wireless display", "duplicate screen", "connect display"]):
        return True, open_windows_projection()

    # 5. AI Screen Vision ("what's on my screen", "look at my screen", "analyze screen", etc.)
    if any(p in t for p in [
        "what's on my screen", "what is on my screen", "look at my screen",
        "see my screen", "analyze screen", "analyze my screen", "read my screen",
        "explain my screen", "what do you see on my screen", "what is visible on my screen"
    ]):
        res = analyze_screen_with_ai()
        return True, res

    # 6. Show Screen ("show screen", "show my screen", "show current screen", "display screen")
    if any(p in t for p in ["show screen", "show my screen", "show current screen", "display screen", "view screen"]):
        return True, show_screen()

    # 7. Screenshot / Capture screen
    if any(p in t for p in ["take a screenshot", "capture screen", "screenshot", "save screen"]):
        ok, path = capture_screen()
        if ok:
            return True, f"Screenshot successfully captured and saved to Desktop as {os.path.basename(path)}, sir."
        return True, f"Screenshot attempt failed: {path}"

    return False, ""


# ─────────────────────────────────────────────
#  COMMAND ROUTER
#  Parses voice commands and routes to skills
# ─────────────────────────────────────────────

def route_command(text: str) -> tuple[bool, str]:
    """
    Try to match command to a skill without AI.
    Returns (handled: bool, response: str)
    """
    t = text.lower().strip()

    # --- Morning Jarvis & Wake greetings with feeling ---
    if any(g in t for g in ["morning jarvis", "good morning jarvis", "good morning"]):
        hour = datetime.datetime.now().hour
        if hour < 12:
            greeting_sentiment = "A very good morning to you, Sir. I hope you rested well."
        else:
            greeting_sentiment = "Good day, Sir. Always energizing to hear your voice."
        
        # Check if we have recent habit memory to improvise
        try:
            habits = recall_memories("habit")
            if habits:
                extra = f" Systems are primed for your usual routines. Shall we begin?"
            else:
                extra = " All systems are running smoothly, and I am standing by to handle whatever you need today."
        except Exception:
            extra = " All protocols are online and ready for your commands."
        return True, f"{greeting_sentiment}{extra}"
    handled, res = handle_screen_command(t, text)
    if handled:
        return True, res

    # --- Persistent Memory & Log Skills ---
    handled, res = handle_memory_command(t, text)
    if handled:
        return True, res

    # --- Security & Cryptography Skills ---
    handled, res = handle_security_command(t, text)
    if handled:
        return True, res

    # --- Financial & Stock Market Agent Skills ---
    handled, res = handle_stock_command(text)
    if handled:
        return True, res

    # --- Live Overhead Aircraft Radar Skills ---
    handled, res = handle_flight_command(text)
    if handled:
        return True, res

    # --- Phone Finder & Call Origin Tracker Skills ---
    handled, res = handle_device_or_call_command(text)
    if handled:
        return True, res

    # --- Emergency Radio & National Alert Mode ---
    handled, res = handle_radio_command(text)
    if handled:
        return True, res

    # --- Multi-Language Translator ---
    handled, res = handle_translate_command(text)
    if handled:
        return True, res

    # --- Offline Mode & Local LLaMA Brain Controls ---
    if any(p in t for p in ["offline mode on", "enable offline mode", "go offline", "use local brain"]):
        set_offline_mode(True)
        ok, msg = start_llama_server()
        if ok:
            return True, f"Offline mode enabled, Sir. {msg}"
        return True, f"Offline mode enabled, Sir. All local skills run offline. {msg}"

    if any(p in t for p in ["offline mode off", "disable offline mode", "go online", "use cloud brain"]):
        set_offline_mode(False)
        return True, "Switched back to online cloud AI with local fallback, Sir."

    if any(p in t for p in ["offline status", "local brain status", "check local brain", "llama status"]):
        return True, get_offline_status()

    if any(p in t for p in ["start local brain", "connect local brain", "start llama"]):
        ok, msg = start_llama_server()
        return True, msg

    # --- Schedule & Briefing ---
    if any(w in t for w in ["my schedule", "schedule", "daily briefing", "briefing", "my agenda"]):
        return True, get_schedule()

    # --- Time / Date ---
    if any(w in t for w in ["what time", "current time", "time now", "what's the time"]):
        return True, get_time()
    if any(w in t for w in ["what date", "today's date", "what day", "current date"]):
        return True, get_date()

    # --- Battery ---
    if any(w in t for w in ["battery", "charge", "power level"]):
        return True, get_battery()

    # --- System Info & Specs ---
    if any(w in t for w in [
        "system info", "system spec", "system specification", "check system", 
        "check the system", "specs", "specifications", "cpu", "ram usage", "memory", "check spec"
    ]):
        return True, get_system_info()

    # --- Screenshot ---
    if any(w in t for w in ["screenshot", "take a screenshot", "capture screen"]):
        return True, take_screenshot()

    # --- Volume ---
    if any(w in t for w in ["volume up", "increase volume", "louder", "turn up"]):
        return True, volume_up()
    if any(w in t for w in ["volume down", "decrease volume", "quieter", "turn down"]):
        return True, volume_down()
    if any(w in t for w in ["mute", "silence"]):
        return True, mute_volume()

    # --- System Control ---
    if any(w in t for w in ["shutdown", "shut down", "turn off", "power off"]):
        return True, shutdown_pc()
    if any(w in t for w in ["restart", "reboot"]):
        return True, restart_pc()
    if any(w in t for w in ["lock", "lock pc", "lock screen"]):
        return True, lock_pc()
    if any(w in t for w in ["sleep", "hibernate"]):
        return True, sleep_pc()

    # --- YouTube ---
    if "youtube" in t and ("play" in t or "open" in t or "search" in t or "watch" in t):
        query = (t.replace("play", "").replace("on youtube", "")
                  .replace("open youtube", "").replace("youtube", "")
                  .replace("watch", "").replace("search", "").strip())
        if query:
            return True, play_youtube(query)
        else:
            return True, open_website("youtube")

    # --- Play video/music locally ---
    if "play" in t:
        # Check if local video
        for ext_hint in ["video", "movie", "film"]:
            if ext_hint in t:
                query = t.replace("play", "").replace(ext_hint, "").strip()
                return True, play_local_video(query)
        # Music
        for ext_hint in ["music", "song", "audio"]:
            if ext_hint in t:
                query = t.replace("play", "").replace(ext_hint, "").strip()
                return True, play_local_music(query)
        # Generic play — try YouTube
        query = t.replace("play", "").strip()
        if query:
            return True, play_youtube(query)

    # --- Open Anything (Apps, Folders, Settings, URLs, Files) ---
    if any(t.startswith(p) for p in [
        "open ", "launch ", "start ", "show me ", "go to ", "visit ", "bring up "
    ]):
        for prefix in ["open ", "launch ", "start ", "show me ", "go to ", "visit ", "bring up "]:
            if t.startswith(prefix):
                target = t[len(prefix):].strip()
                break
        if target:
            return True, open_anything(target)

    # --- Close App ---
    if t.startswith("close ") or "close the" in t:
        target = t.replace("close the", "").replace("close", "").strip()
        return True, close_app(target)

    # --- Search Web ---
    if t.startswith("search ") or "search for" in t or t.startswith("google "):
        query = (t.replace("search for", "").replace("search", "")
                  .replace("google", "").strip())
        return True, search_web(query)

    # --- Phone Health Connect Monitor ---
    handled, res = handle_health_command(text)
    if handled:
        return True, res

    return False, ""  # Not handled — send to AI brain

