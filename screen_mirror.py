"""
JARVIS Screen Capture, Vision & Live Screen Mirroring System
Provides:
1. Native Windows screen capture (Zero external dependencies, lightning-fast GDI+)
2. "Show screen" — captures and instantly displays on your monitor
3. "Analyze screen / What's on my screen" — Gemini Multimodal AI vision analysis
4. Real-time Screen Mirroring Server — streams your screen over local Wi-Fi to any phone, tablet, TV, or browser
5. Windows Native Wireless Projection (Miracast / displayswitch)
"""

import os
import sys
import time
import socket
import base64
import ctypes
import tempfile
import threading
import datetime
from http.server import HTTPServer, BaseHTTPRequestHandler
from socketserver import ThreadingMixIn
from typing import Tuple, Optional

# Add project root to path
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from brain import get_gemini_key, _post_json
from memory_manager import log_activity


# ─────────────────────────────────────────────────────────────────────────────
#  NATIVE WINDOWS GDI+ SCREEN CAPTURE ENGINE
# ─────────────────────────────────────────────────────────────────────────────

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
gdiplus = ctypes.windll.gdiplus

class GdiplusStartupInput(ctypes.Structure):
    _fields_ = [
        ('GdiplusVersion', ctypes.c_uint32),
        ('DebugEventCallback', ctypes.c_void_p),
        ('SuppressBackgroundThread', ctypes.c_bool),
        ('SuppressExternalCodecs', ctypes.c_bool)
    ]

class CLSID(ctypes.Structure):
    _fields_ = [
        ('Data1', ctypes.c_ulong),
        ('Data2', ctypes.c_ushort),
        ('Data3', ctypes.c_ushort),
        ('Data4', ctypes.c_ubyte * 8)
    ]

# JPEG Encoder CLSID: {557CF401-1A04-11D3-9A73-0000F81EF32E}
JPEG_CLSID = CLSID(0x557CF401, 0x1A04, 0x11D3, (ctypes.c_ubyte * 8)(0x9A, 0x73, 0x00, 0x00, 0xF8, 0x1E, 0xF3, 0x2E))

_gdiplus_token = None
_gdi_lock = threading.Lock()

def _init_gdiplus():
    global _gdiplus_token
    if _gdiplus_token is None:
        token = ctypes.c_ulong()
        input_struct = GdiplusStartupInput(1, None, False, False)
        gdiplus.GdiplusStartup(ctypes.byref(token), ctypes.byref(input_struct), None)
        _gdiplus_token = token

_init_gdiplus()


def capture_screen_bytes() -> bytes:
    """Capture current full screen and return JPEG bytes quickly."""
    with _gdi_lock:
        try:
            w = user32.GetSystemMetrics(0)
            h = user32.GetSystemMetrics(1)

            hdc_screen = user32.GetDC(0)
            hdc_mem = gdi32.CreateCompatibleDC(hdc_screen)
            hbmp = gdi32.CreateCompatibleBitmap(hdc_screen, w, h)
            gdi32.SelectObject(hdc_mem, hbmp)

            # BitBlt full desktop
            gdi32.BitBlt(hdc_mem, 0, 0, w, h, hdc_screen, 0, 0, 0x00CC0020)

            p_bmp = ctypes.c_void_p()
            gdiplus.GdipCreateBitmapFromHBITMAP(hbmp, 0, ctypes.byref(p_bmp))

            temp_path = os.path.join(tempfile.gettempdir(), f"jarvis_screen_{threading.get_ident()}.jpg")
            gdiplus.GdipSaveImageToFile(p_bmp, ctypes.c_wchar_p(temp_path), ctypes.byref(JPEG_CLSID), None)

            gdiplus.GdipDisposeImage(p_bmp)
            gdi32.DeleteObject(hbmp)
            gdi32.DeleteDC(hdc_mem)
            user32.ReleaseDC(0, hdc_screen)

            with open(temp_path, "rb") as f:
                data = f.read()

            try:
                os.remove(temp_path)
            except Exception:
                pass

            return data
        except Exception as e:
            print(f"[Screen Capture Error] {e}")
            return b""


def capture_screen(save_path: Optional[str] = None) -> Tuple[bool, str]:
    """Capture screen and save to a permanent file on Desktop or target path."""
    if not save_path:
        desktop = os.path.join(os.path.expanduser("~"), "Desktop")
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        save_path = os.path.join(desktop, f"jarvis_screen_{ts}.jpg")

    data = capture_screen_bytes()
    if not data:
        return False, "Failed to capture screen image."

    try:
        with open(save_path, "wb") as f:
            f.write(data)
        log_activity("SCREEN_CAPTURE", f"Saved to: {save_path}")
        return True, save_path
    except Exception as e:
        return False, f"Could not save screenshot: {e}"


def show_screen() -> str:
    """Capture screen and instantly open it in Windows Image Viewer."""
    ok, path = capture_screen()
    if ok:
        try:
            os.startfile(path)
            return f"Screen captured and displayed, sir. Saved to Desktop as {os.path.basename(path)}."
        except Exception as e:
            return f"Captured screen to {path}, but could not launch viewer: {e}"
    return f"Screen capture failed, sir: {path}"


# ─────────────────────────────────────────────────────────────────────────────
#  AI MULTIMODAL SCREEN VISION (GEMINI)
# ─────────────────────────────────────────────────────────────────────────────

def analyze_screen_with_ai(prompt: str = "Explain what is visible on this screen clearly and concisely.") -> str:
    """Capture current screen and send to Gemini Vision for intelligent analysis."""
    key = get_gemini_key()
    if not key:
        return "Gemini API key is not configured, sir. I cannot perform screen vision analysis."

    img_bytes = capture_screen_bytes()
    if not img_bytes:
        return "Could not capture the screen for analysis, sir."

    b64_img = base64.b64encode(img_bytes).decode("ascii")

    models_to_try = ["gemini-3.5-flash-lite", "gemini-flash-lite-latest", "gemini-3.8-flash"]

    payload = {
        "system_instruction": {
            "parts": [{
                "text": (
                    "You are JARVIS. The user has asked you to examine their screen. "
                    "Analyze the visual content, active windows, text, code, or images shown. "
                    "Address the user as 'Sir', be sharp, observant, and concise (2-4 sentences)."
                )
            }]
        },
        "contents": [{
            "parts": [
                {"text": prompt},
                {
                    "inline_data": {
                        "mime_type": "image/jpeg",
                        "data": b64_img
                    }
                }
            ]
        }],
        "generationConfig": {
            "maxOutputTokens": 220,
            "temperature": 0.5,
        }
    }

    for model_name in models_to_try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={key}"
        try:
            resp = _post_json(url, payload, timeout=14)
            if resp.status_code == 200:
                data = resp.json()
                candidates = data.get("candidates", [])
                if candidates:
                    parts = candidates[0].get("content", {}).get("parts", [])
                    if parts:
                        return parts[0].get("text", "").strip()
        except Exception:
            continue

    return "I captured your screen, sir, but the vision analysis encountered a network timeout."


# ─────────────────────────────────────────────────────────────────────────────
#  REAL-TIME SCREEN MIRRORING SERVER (LOCAL WI-FI STREAMING)
# ─────────────────────────────────────────────────────────────────────────────

_mirror_server = None
_mirror_thread = None
_is_mirroring = False
_mirror_port = 8765

HTML_VIEWER = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>JARVIS // Neural Screen Mirror</title>
  <style>
    * { margin: 0; padding: 0; box-sizing: border-box; }
    body {
      background: #070a13;
      color: #00f0ff;
      font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
      display: flex;
      flex-direction: column;
      height: 100vh;
      overflow: hidden;
    }
    header {
      background: #090e1c;
      padding: 12px 20px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      border-bottom: 1px solid #1e293b;
    }
    .title {
      font-size: 16px;
      font-weight: bold;
      letter-spacing: 1px;
    }
    .badge {
      background: rgba(0, 240, 255, 0.15);
      border: 1px solid #00f0ff;
      color: #00f0ff;
      padding: 4px 12px;
      border-radius: 12px;
      font-size: 12px;
      font-weight: 600;
      animation: pulse 2s infinite;
    }
    @keyframes pulse {
      0% { opacity: 0.6; }
      50% { opacity: 1; }
      100% { opacity: 0.6; }
    }
    .actions button {
      background: #111c33;
      color: #7dd3fc;
      border: 1px solid #0284c7;
      padding: 6px 14px;
      border-radius: 6px;
      cursor: pointer;
      font-size: 12px;
      font-weight: bold;
      margin-left: 8px;
      transition: all 0.2s;
    }
    .actions button:hover {
      background: #00f0ff;
      color: #070a13;
    }
    main {
      flex: 1;
      display: flex;
      justify-content: center;
      align-items: center;
      background: #000;
      overflow: hidden;
      position: relative;
    }
    #screenStream {
      max-width: 100%;
      max-height: 100%;
      object-fit: contain;
      box-shadow: 0 0 30px rgba(0, 240, 255, 0.1);
    }
  </style>
</head>
<body>
  <header>
    <div class="title">⚡ J.A.R.V.I.S. // LIVE SCREEN MIRROR</div>
    <div class="badge">● BROADCASTING ACTIVE</div>
    <div class="actions">
      <button onclick="toggleFullscreen()">⛶ FULLSCREEN</button>
      <button onclick="reloadStream()">🔄 RECONNECT</button>
    </div>
  </header>
  <main id="mainContainer">
    <img id="screenStream" src="/frame" alt="Live Screen Stream" />
  </main>

  <script>
    const img = document.getElementById('screenStream');
    let isLive = true;

    function fetchNextFrame() {
      if (!isLive) return;
      const nextImg = new Image();
      nextImg.onload = function() {
        img.src = nextImg.src;
        setTimeout(fetchNextFrame, 100); // smooth 10 FPS on mobile
      };
      nextImg.onerror = function() {
        setTimeout(fetchNextFrame, 500);
      };
      nextImg.src = '/frame?t=' + Date.now();
    }

    // Start high-performance frame loop immediately
    fetchNextFrame();

    function toggleFullscreen() {
      const elem = document.documentElement;
      if (!document.fullscreenElement) {
        elem.requestFullscreen().catch(err => alert(err.message));
      } else {
        document.exitFullscreen();
      }
    }
    function reloadStream() {
      fetchNextFrame();
    }
  </script>
</body>
</html>
"""


class ThreadedHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True


class ScreenMirrorHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # Silence normal HTTP access logs
        return

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(HTML_VIEWER.encode("utf-8"))

        elif self.path.startswith("/frame"):
            data = capture_screen_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "image/jpeg")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
            self.end_headers()
            self.wfile.write(data)

        elif self.path.startswith("/stream"):
            self.send_response(200)
            self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
            self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
            self.end_headers()

            while _is_mirroring:
                try:
                    frame = capture_screen_bytes()
                    if not frame:
                        time.sleep(0.1)
                        continue

                    header = (
                        b"--frame\r\n"
                        b"Content-Type: image/jpeg\r\n"
                        b"Content-Length: " + str(len(frame)).encode("ascii") + b"\r\n\r\n"
                    )
                    self.wfile.write(header + frame + b"\r\n")
                    # ~8 frames per second for smooth low-latency streaming
                    time.sleep(0.12)
                except (BrokenPipeError, ConnectionResetError):
                    break
                except Exception:
                    break
        else:
            self.send_error(404, "Not Found")


def get_local_ip() -> str:
    """Find local network IP address (e.g. 192.168.x.x)."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def start_screen_mirroring(port: int = 8765, open_browser: bool = True) -> Tuple[bool, str]:
    """Start the real-time screen mirroring streaming server."""
    global _mirror_server, _mirror_thread, _is_mirroring, _mirror_port

    if _is_mirroring:
        local_ip = get_local_ip()
        return True, f"Screen mirroring is already active, sir. You can connect at http://{local_ip}:{_mirror_port} or http://localhost:{_mirror_port}"

    _mirror_port = port
    try:
        _mirror_server = ThreadedHTTPServer(("0.0.0.0", port), ScreenMirrorHandler)
        _is_mirroring = True

        def run_server():
            try:
                _mirror_server.serve_forever()
            except Exception:
                pass

        _mirror_thread = threading.Thread(target=run_server, daemon=True)
        _mirror_thread.start()

        local_ip = get_local_ip()
        local_url = f"http://localhost:{port}"
        network_url = f"http://{local_ip}:{port}"

        # Copy to clipboard
        try:
            import tkinter as tk
            r = tk.Tk()
            r.withdraw()
            r.clipboard_clear()
            r.clipboard_append(network_url)
            r.update()
            r.destroy()
        except Exception:
            pass

        # Open in browser locally
        if open_browser:
            import webbrowser
            webbrowser.open(local_url)

        log_activity("SCREEN_MIRROR_START", f"Streaming on: {network_url}")
        return True, (
            f"Screen mirroring protocols engaged, sir. "
            f"Broadcast is live on {network_url} (copied to clipboard). "
            f"Any phone, tablet, or device on your Wi-Fi can view your screen."
        )
    except Exception as e:
        _is_mirroring = False
        return False, f"Failed to start screen mirroring server: {e}"


def stop_screen_mirroring() -> Tuple[bool, str]:
    """Stop the screen mirroring server."""
    global _mirror_server, _is_mirroring
    if not _is_mirroring:
        return False, "Screen mirroring is not currently active, sir."

    _is_mirroring = False
    if _mirror_server:
        try:
            _mirror_server.shutdown()
            _mirror_server.server_close()
        except Exception:
            pass

    log_activity("SCREEN_MIRROR_STOP", "Server stopped.")
    return True, "Screen mirroring has been terminated, sir. All broadcast streams are closed."


def is_mirroring_active() -> bool:
    return _is_mirroring


def get_mirroring_url() -> str:
    if not _is_mirroring:
        return ""
    return f"http://{get_local_ip()}:{_mirror_port}"


# ─────────────────────────────────────────────────────────────────────────────
#  CONNECTED DEVICE (USB / ADB) SCREEN MIRRORING & REMOTE CONTROL
# ─────────────────────────────────────────────────────────────────────────────

def get_connected_devices() -> list:
    """Detect authorized Android devices connected via USB or TCP/IP ADB."""
    import subprocess
    adb_paths = [
        "adb",
        r"E:\voice\voice\adb\adb.exe",
        r"E:\voice\voice\scrcpy\adb.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe"),
    ]
    for adb in adb_paths:
        try:
            res = subprocess.run([adb, "devices", "-l"], capture_output=True, text=True, timeout=4)
            lines = res.stdout.strip().splitlines()[1:] if res.stdout else []
            devices = []
            for line in lines:
                parts = line.strip().split()
                if len(parts) >= 2 and parts[1] == "device":
                    devices.append(parts[0])
            if devices:
                return devices
        except Exception:
            continue
    return []


def get_usb_device_states() -> dict:
    """Report all ADB device states, including unauthorized, offline, or recovery devices."""
    import subprocess
    states = {}
    adb_paths = [
        "adb",
        r"E:\voice\voice\adb\adb.exe",
        r"E:\voice\voice\scrcpy\adb.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe"),
    ]
    for adb in adb_paths:
        try:
            res = subprocess.run([adb, "devices", "-l"], capture_output=True, text=True, timeout=4)
            lines = res.stdout.strip().splitlines()[1:] if res.stdout else []
            for line in lines:
                parts = line.strip().split()
                if len(parts) >= 2:
                    states[parts[0]] = parts[1]
            if states:
                return states
        except Exception:
            continue
    return states


def _find_exe(name: str, extra_dirs: list = None) -> str:
    """Search for an executable in PATH and common project folders."""
    import shutil
    found = shutil.which(name)
    if found:
        return found
    search_dirs = extra_dirs or [
        r"E:\voice\voice\scrcpy",
        r"E:\voice\voice\adb",
        r"C:\scrcpy",
    ]
    for d in search_dirs:
        candidate = os.path.join(d, name if name.endswith(".exe") else name + ".exe")
        if os.path.isfile(candidate):
            return candidate
    return ""


def mirror_connected_device() -> Tuple[bool, str]:
    """Mirror and control an authorized USB/TCP-IP Android device, including broken-screen devices."""
    import subprocess
    devices = get_connected_devices()

    if not devices:
        states = get_usb_device_states()
        if states:
            unauthorized = [device_id for device_id, state in states.items() if state == "unauthorized"]
            if unauthorized:
                return False, (
                    f"Android device {unauthorized[0]} is connected, Sir, but USB debugging authorization is pending. "
                    "Unlock the phone and tap 'Allow' on the USB debugging prompt, then say 'mirror connected device' again."
                )
            return False, (
                "An Android device is connected, Sir, but ADB reports it as unavailable: "
                + ", ".join(f"{d} [{s}]" for d, s in states.items())
                + ". Check USB debugging/recovery mode and reconnect the cable."
            )
        return False, (
            "No authorized USB device detected, Sir. Connect the Android device, enable USB debugging, "
            "unlock it, and approve the computer authorization prompt."
        )

    device_id = devices[0]
    adb_exe = _find_exe("adb")

    if adb_exe:
        try:
            subprocess.run([adb_exe, "-s", device_id, "shell", "input", "keyevent", "KEYCODE_WAKEUP"],
                           capture_output=True, timeout=3)
            subprocess.run([adb_exe, "-s", device_id, "shell", "input", "keyevent", "KEYCODE_MENU"],
                           capture_output=True, timeout=3)
        except Exception:
            pass

    scrcpy_exe = _find_exe("scrcpy")
    if scrcpy_exe:
        try:
            args = [
                scrcpy_exe, "-s", device_id,
                "--stay-awake",
                "--max-size=1920",
                "--max-fps=30",
                "--window-title", f"JARVIS Mirror - {device_id}",
            ]
            subprocess.Popen(args)
            log_activity("USB_MIRROR_START", f"scrcpy launched for {device_id}")
            return True, (
                f"Device {device_id} detected over USB. Live screen mirroring and remote control window launched, Sir. "
                "For a broken or unresponsive touch screen, use the mouse in the scrcpy window; some damage may still require recovery mode."
            )
        except Exception as e:
            return False, f"scrcpy found but failed to launch: {e}"

    return False, (
        f"Device {device_id} is connected, but scrcpy is not installed. "
        r"Download scrcpy from https://github.com/Genymobile/scrcpy/releases "
        r"and extract it to E:\voice\voice\scrcpy\, Sir."
    )


# ─────────────────────────────────────────────────────────────────────────────
#  NATIVE WINDOWS WIRELESS DISPLAY PROJECTION (CAST / MIRACAST)
# ─────────────────────────────────────────────────────────────────────────────

def open_windows_projection() -> str:
    """Open native Windows 10/11 Project sidebar (Miracast wireless display)."""
    try:
        import subprocess
        subprocess.Popen(["displayswitch.exe"])
        return "Opening Windows screen projection panel, sir. You can duplicate, extend, or connect to wireless displays."
    except Exception as e:
        return f"Could not launch projection menu: {e}"
