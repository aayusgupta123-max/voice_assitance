"""
JARVIS Emergency Radio & National Alert Broadcast System
1. Live Radio Player: Plays official All India Radio (Akashvani News 24/7, Delhi FM Gold,
   Vividh Bharati) over HTTP/HLS via local browser console or VLC/ffplay/RTL-SDR if present.
2. Live & Cached National / Defence / Emergency News: Fetches breaking India & Defence
   bulletins via RSS and caches them locally in emergency_cache.json for internet blackouts.
3. Offline Blackout Mode: When internet is down, speaks cached headlines, lists Indian
   emergency & disaster helplines (112, 1078, 1070, etc.), and gives city AIR FM/SW
   frequencies (or tunes USB RTL-SDR hardware if attached).
"""

import os
import json
import time
import shutil
import datetime
import threading
import subprocess
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from http.server import HTTPServer, BaseHTTPRequestHandler
from typing import Optional, Dict, List, Tuple

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CACHE_FILE = os.path.join(BASE_DIR, "emergency_cache.json")
_cache_lock = threading.Lock()

try:
    from memory_manager import log_activity
except ImportError:
    log_activity = lambda e, d="": None


# ── Verified Official All India Radio (Akashvani) Streams ─────────────────────
RADIO_STATIONS: Dict[str, Dict[str, str]] = {
    "air news": {
        "name": "All India Radio News 24/7 (Akashvani)",
        "url": "https://airhlspush.pc.cdn.bitgravity.com/httppush/hlspbaudio002/hlspbaudio00264kbps.m3u8",
        "desc": "24x7 National News, Defence & Emergency Bulletins",
    },
    "fm gold": {
        "name": "All India Radio Delhi FM Gold",
        "url": "https://airhlspush.pc.cdn.bitgravity.com/httppush/hlspbaudio005/hlspbaudio00532kbps.m3u8",
        "desc": "News, Current Affairs & Public Broadcasts",
    },
    "vividh bharati": {
        "name": "All India Radio Vividh Bharati",
        "url": "https://air.pc.cdn.bitgravity.com/air/live/pbaudio001/playlist.m3u8",
        "desc": "National Akashvani Broadcast",
    },
}

# ── Offline India Emergency & Civil Defense Reference ─────────────────────────
INDIA_EMERGENCY_HELPLINES: List[Tuple[str, str]] = [
    ("National Emergency (Police/Fire/Medical)", "112"),
    ("NDMA National Disaster Helpline", "1078"),
    ("State Disaster / Relief Helpline", "1070"),
    ("Police", "100"),
    ("Fire Brigade", "101"),
    ("Ambulance / Medical", "108"),
    ("Railway Emergency", "139"),
    ("Women Helpline", "1091"),
    ("Child Helpline", "1098"),
    ("Cyber Crime", "1930"),
]

# Terrestrial AIR FM & Shortwave Frequencies (work with zero internet on any FM/SW radio)
AIR_TERRESTRIAL_FREQUENCIES: Dict[str, str] = {
    "chandigarh": "AIR Chandigarh 103.1 MHz FM / Vividh Bharati 107.2 MHz FM",
    "delhi": "AIR FM Gold 100.1 MHz / FM Rainbow 102.6 MHz / News MW 819 kHz",
    "mumbai": "AIR FM Gold 100.7 MHz / FM Rainbow 107.1 MHz",
    "bengaluru": "AIR FM Rainbow 101.3 MHz / Vividh Bharati 102.9 MHz",
    "chennai": "AIR FM Rainbow 101.4 MHz / FM Gold 100.5 MHz",
    "kolkata": "AIR FM Gold 100.1 MHz / FM Rainbow 107.0 MHz",
    "hyderabad": "AIR FM Rainbow 101.9 MHz",
    "jaipur": "AIR FM Rainbow 101.2 MHz",
    "lucknow": "AIR FM Rainbow 100.7 MHz",
    "pune": "AIR Pune 101.0 MHz FM",
    "shortwave": "AIR National Shortwave Emergency Bands: 5015 kHz, 7270 kHz, 9620 kHz SW",
}

_radio_server = None
_radio_port = 8766
_active_station_key = "air news"
_radio_proc = None


# ── Local Radio Console Server (Plays HLS natively in Edge/Chrome) ────────────

RADIO_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>JARVIS // Emergency Radio Console</title>
  <script src="https://cdn.jsdelivr.net/npm/hls.js@1"></script>
  <style>
    body {
      background: #070a13; color: #e2e8f0; font-family: 'Segoe UI', sans-serif;
      display: flex; flex-direction: column; align-items: center; justify-content: center;
      min-height: 100vh; margin: 0; padding: 20px;
    }
    .card {
      background: #0b101e; border: 1px solid #ef4444; border-radius: 12px;
      padding: 24px 32px; max-width: 560px; width: 100%;
      box-shadow: 0 0 30px rgba(239, 68, 68, 0.15);
    }
    h1 { color: #ef4444; font-size: 18px; letter-spacing: 1px; margin: 0 0 8px; }
    .sub { color: #38bdf8; font-size: 14px; margin-bottom: 18px; font-weight: 600; }
    audio { width: 100%; margin: 12px 0; }
    .btns { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 12px; }
    a.btn {
      background: #111c33; color: #7dd3fc; border: 1px solid #0284c7;
      padding: 8px 12px; border-radius: 6px; text-decoration: none; font-size: 12px; font-weight: 600;
    }
    a.btn:hover { background: #00f0ff; color: #070a13; }
    .note { color: #94a3b8; font-size: 12px; margin-top: 14px; line-height: 1.5; }
  </style>
</head>
<body>
  <div class="card">
    <h1>⚡ JARVIS // EMERGENCY RADIO RECEIVER</h1>
    <div class="sub">__STATION_NAME__</div>
    <audio id="player" controls autoplay></audio>
    <div class="btns">
      <a class="btn" href="/?station=air+news">📻 AIR News 24/7</a>
      <a class="btn" href="/?station=fm+gold">🎙️ AIR FM Gold</a>
      <a class="btn" href="/?station=vividh+bharati">📡 Vividh Bharati</a>
    </div>
    <div class="note">__STATION_DESC__<br>Helplines (India): Emergency 112 | NDMA Disaster 1078 | Police 100 | Ambulance 108</div>
  </div>
  <script>
    const audio = document.getElementById('player');
    const src = "__STREAM_URL__";
    if (audio.canPlayType('application/vnd.apple.mpegurl')) {
      audio.src = src;
      audio.play().catch(()=>{});
    } else if (window.Hls && Hls.isSupported()) {
      const hls = new Hls();
      hls.loadSource(src);
      hls.attachMedia(audio);
      hls.on(Hls.Events.MANIFEST_PARSED, () => audio.play().catch(()=>{}));
    } else {
      audio.src = src;
    }
  </script>
</body>
</html>"""


class _RadioHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        return

    def do_GET(self):
        global _active_station_key
        parsed = urllib.parse.urlparse(self.path)
        params = urllib.parse.parse_qs(parsed.query)
        st_key = (params.get("station", [_active_station_key])[0] or "air news").lower()
        if st_key in RADIO_STATIONS:
            _active_station_key = st_key
        station = RADIO_STATIONS.get(_active_station_key, RADIO_STATIONS["air news"])

        html = (
            RADIO_HTML
            .replace("__STATION_NAME__", station["name"])
            .replace("__STATION_DESC__", station["desc"])
            .replace("__STREAM_URL__", station["url"])
        )
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(html.encode("utf-8"))


# ── Live News Fetch + Offline Blackout Cache ──────────────────────────────────

def _fetch_rss_headlines(url: str, limit: int = 4) -> List[str]:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 JARVIS-Emergency/1.0"})
    with urllib.request.urlopen(req, timeout=6) as resp:
        tree = ET.fromstring(resp.read())
        out = []
        for item in tree.findall(".//item")[:limit]:
            t = item.find("title")
            if t is not None and t.text:
                title = t.text.strip()
                if " - " in title:
                    title = title.rsplit(" - ", 1)[0]
                out.append(title)
        return out


def refresh_emergency_cache() -> Optional[dict]:
    """Fetch India breaking & defence/disaster news and save locally for offline blackouts."""
    india_news: List[str] = []
    defence_news: List[str] = []
    try:
        india_news = _fetch_rss_headlines(
            "https://news.google.com/rss?hl=en-IN&gl=IN&ceid=IN:en", limit=4
        )
        defence_news = _fetch_rss_headlines(
            "https://news.google.com/rss/search?q=India+defence+OR+emergency+OR+NDMA+OR+security+when:2d&hl=en-IN&gl=IN&ceid=IN:en",
            limit=3,
        )
    except Exception:
        return None

    if not india_news and not defence_news:
        return None

    payload = {
        "updated_at": datetime.datetime.now().strftime("%Y-%m-%d %I:%M %p IST"),
        "india_headlines": india_news,
        "defence_emergency_headlines": defence_news,
    }
    with _cache_lock:
        try:
            with open(CACHE_FILE, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2)
        except Exception:
            pass
    return payload


def _load_emergency_cache() -> Optional[dict]:
    if not os.path.exists(CACHE_FILE):
        return None
    with _cache_lock:
        try:
            with open(CACHE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return data
        except Exception:
            pass
    return None


def get_emergency_news_briefing() -> str:
    """Return live India & Defence news if online, or seamless cached blackout briefing if offline."""
    fresh = refresh_emergency_cache()
    if fresh:
        lines = []
        if fresh.get("defence_emergency_headlines"):
            lines.append("Defence & Security: " + ". ".join(fresh["defence_emergency_headlines"][:2]))
        if fresh.get("india_headlines"):
            lines.append("National Updates: " + ". ".join(fresh["india_headlines"][:3]))
        log_activity("EMERGENCY_BRIEFING", "Live India & Defence news synced")
        return f"India National & Emergency Bulletin ({fresh['updated_at']}), Sir. " + ". ".join(lines) + "."

    # Internet is down -> serve offline blackout cache + terrestrial frequencies + helplines
    cached = _load_emergency_cache()
    helpline_str = "National Emergency 112, NDMA Disaster 1078, Police 100, Fire 101, Ambulance 108"
    if cached:
        all_items = (cached.get("defence_emergency_headlines") or []) + (cached.get("india_headlines") or [])
        saved_news = ". ".join(all_items[:4]) if all_items else "No news headlines were stored before outage."
        return (
            f"Internet Blackout Mode active, Sir. Showing last synced India bulletin from {cached.get('updated_at', 'earlier')}: "
            f"{saved_news}. "
            f"Offline Indian Helplines: {helpline_str}. "
            f"For live zero-internet broadcasts, tune a phone FM radio (with wired earphones) to Akashvani "
            f"or {AIR_TERRESTRIAL_FREQUENCIES['shortwave']}."
        )

    return (
        f"Internet appears offline and no cached news bulletin was saved yet, Sir. "
        f"Critical India Emergency Helplines: {helpline_str}. "
        f"Use an FM receiver on {AIR_TERRESTRIAL_FREQUENCIES['chandigarh']} or {AIR_TERRESTRIAL_FREQUENCIES['shortwave']}."
    )


# ── Radio Playback Control (Online Stream / Hardware SDR / Offline Guide) ─────

def start_radio_mode(station_query: str = "air news") -> str:
    """Start live All India Radio stream, USB RTL-SDR if connected, or offline emergency mode."""
    global _radio_server, _active_station_key, _radio_proc

    q = station_query.lower()
    if "gold" in q:
        _active_station_key = "fm gold"
    elif "vividh" in q or "bharati" in q:
        _active_station_key = "vividh bharati"
    else:
        _active_station_key = "air news"

    station = RADIO_STATIONS[_active_station_key]

    # 1. Check if hardware USB RTL-SDR tuner (rtl_fm + ffplay) is attached for true offline RF
    rtl_fm = shutil.which("rtl_fm")
    ffplay = shutil.which("ffplay")
    if rtl_fm and ffplay:
        try:
            stop_radio_mode(quiet=True)
            cmd = f'"{rtl_fm}" -f 100.1M -M wbfm -s 200000 -r 48000 - | "{ffplay}" -f s16le -ar 48000 -ac 1 -nodisp -autoexit -'
            _radio_proc = subprocess.Popen(cmd, shell=True)
            return "Hardware SDR radio tuner detected, Sir. Tuned offline RF receiver to 100.1 MHz Akashvani FM."
        except Exception:
            pass

    # 2. Check internet connectivity & start local Emergency Radio Console
    online_ok = False
    try:
        req = urllib.request.Request(station["url"], method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=4) as r:
            online_ok = (r.status == 200)
    except Exception:
        online_ok = False

    if online_ok:
        # Refresh offline cache whenever online radio is triggered
        threading.Thread(target=refresh_emergency_cache, daemon=True).start()

        # Prefer silent headless ffplay/vlc if installed, else open clean local web console
        player = shutil.which("ffplay") or shutil.which("vlc")
        if player:
            try:
                stop_radio_mode(quiet=True)
                args = [player, "-nodisp", station["url"]] if "ffplay" in player.lower() else [player, "--intf", "dummy", station["url"]]
                _radio_proc = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                log_activity("RADIO_START", station["name"])
                return f"Emergency Radio active, Sir. Streaming {station['name']} live."
            except Exception:
                pass

        # Built-in Edge / Browser HLS Radio Console (zero third-party install required)
        if _radio_server is None:
            _radio_server = HTTPServer(("127.0.0.1", _radio_port), _RadioHandler)
            threading.Thread(target=_radio_server.serve_forever, daemon=True).start()

        import webbrowser
        webbrowser.open(f"http://127.0.0.1:{_radio_port}/?station={urllib.parse.quote(_active_station_key)}")
        log_activity("RADIO_START", station["name"])
        return (
            f"Emergency Radio Console launched, Sir. Tuning into {station['name']}. "
            f"I am also syncing India & Defence headlines to your offline blackout cache."
        )

    # 3. Internet is DOWN -> switch immediately to Offline Emergency Radio Briefing
    return get_emergency_news_briefing()


def stop_radio_mode(quiet: bool = False) -> str:
    """Stop any running radio process or local radio server."""
    global _radio_proc, _radio_server
    if _radio_proc is not None:
        try:
            _radio_proc.terminate()
        except Exception:
            pass
        _radio_proc = None
    if _radio_server is not None:
        try:
            _radio_server.shutdown()
            _radio_server.server_close()
        except Exception:
            pass
        _radio_server = None
    if quiet:
        return ""
    return "Emergency Radio receiver powered down, Sir."


def get_radio_frequencies(city_text: str = "") -> str:
    """Return offline FM / Shortwave Akashvani frequencies for India."""
    t = city_text.lower()
    for city, freq in AIR_TERRESTRIAL_FREQUENCIES.items():
        if city != "shortwave" and city in t:
            return (
                f"Offline Broadcast Frequencies for {city.title()}, Sir: {freq}. "
                f"{AIR_TERRESTRIAL_FREQUENCIES['shortwave']}. "
                f"Note: plug wired earphones into your Android phone's FM Radio app for zero-internet reception."
            )
    return (
        f"All India Radio Offline Frequencies, Sir: {AIR_TERRESTRIAL_FREQUENCIES['chandigarh']}; "
        f"{AIR_TERRESTRIAL_FREQUENCIES['delhi']}; {AIR_TERRESTRIAL_FREQUENCIES['shortwave']}. "
        f"Note: this laptop has no internal FM antenna, so use a USB RTL-SDR dongle or your phone's built-in FM chip during total internet blackouts."
    )


def handle_radio_command(text: str) -> Tuple[bool, str]:
    """Route voice/text commands for Emergency Radio, India News, and Blackout Mode."""
    t = text.lower().strip()

    if any(p in t for p in ["stop radio", "close radio", "turn off radio", "radio off"]):
        return True, stop_radio_mode()

    if any(p in t for p in ["frequency", "frequencies", "fm frequency", "shortwave"]):
        return True, get_radio_frequencies(t)

    if any(p in t for p in ["emergency helpline", "helpline number", "disaster number", "emergency numbers"]):
        nums = ", ".join(f"{label}: {num}" for label, num in INDIA_EMERGENCY_HELPLINES[:6])
        return True, f"India Critical Emergency Helplines, Sir: {nums}."

    if any(p in t for p in [
        "emergency news", "war news", "india emergency", "emergency briefing",
        "india news", "national news", "breaking news", "defence news", "defense news"
    ]):
        return True, get_emergency_news_briefing()

    if any(p in t for p in [
        "radio mode", "emergency radio", "start radio", "play radio",
        "open radio", "all india radio", "akashvani", "fm gold", "vividh bharati", "radio"
    ]):
        return True, start_radio_mode(t)

    return False, ""
