"""
JARVIS Device Finder & Call Origin Tracker
1. Phone Finder: Sends locate/beep signals to your authorized phone via USB/Wi-Fi ADB,
   LAN UDP/HTTP beacon, local Wi-Fi ARP scan, or Google Find My Device.
2. Call Origin Tracker: Identifies country, STD city/region, TRAI telemarketing/service
   codes (140/160/1800), Indian telecom circle allocation, and connected phone's last call.
"""

import os
import re
import json
import time
import socket
import subprocess
import webbrowser
from typing import Optional, Dict, List, Tuple
from urllib.parse import quote_plus

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
KNOWN_DEVICES_FILE = os.path.join(BASE_DIR, "known_devices.json")
BEACON_PORT = 9876

try:
    from memory_manager import log_activity
except ImportError:
    log_activity = lambda e, d="": None

try:
    from screen_mirror import get_connected_devices, _find_exe
except ImportError:
    get_connected_devices = lambda: []
    _find_exe = lambda name, extra_dirs=None: ""


# ── Telecom Databases ─────────────────────────────────────────────────────────

COUNTRY_CODES: Dict[str, Tuple[str, str]] = {
    "1": ("United States / Canada", "UTC-5 to UTC-8"),
    "7": ("Russia / Kazakhstan", "UTC+3 to UTC+6"),
    "20": ("Egypt", "UTC+2"),
    "27": ("South Africa", "UTC+2"),
    "30": ("Greece", "UTC+2"),
    "31": ("Netherlands", "UTC+1"),
    "32": ("Belgium", "UTC+1"),
    "33": ("France", "UTC+1"),
    "34": ("Spain", "UTC+1"),
    "39": ("Italy", "UTC+1"),
    "41": ("Switzerland", "UTC+1"),
    "44": ("United Kingdom", "UTC+0"),
    "49": ("Germany", "UTC+1"),
    "52": ("Mexico", "UTC-6"),
    "55": ("Brazil", "UTC-3"),
    "60": ("Malaysia", "UTC+8"),
    "61": ("Australia", "UTC+8 to UTC+10"),
    "62": ("Indonesia", "UTC+7 to UTC+9"),
    "63": ("Philippines", "UTC+8"),
    "64": ("New Zealand", "UTC+12"),
    "65": ("Singapore", "UTC+8"),
    "66": ("Thailand", "UTC+7"),
    "81": ("Japan", "UTC+9"),
    "82": ("South Korea", "UTC+9"),
    "84": ("Vietnam", "UTC+7"),
    "86": ("China", "UTC+8"),
    "90": ("Turkey", "UTC+3"),
    "91": ("India", "IST (UTC+05:30)"),
    "92": ("Pakistan", "PKT (UTC+5)"),
    "93": ("Afghanistan", "UTC+4:30"),
    "94": ("Sri Lanka", "UTC+5:30"),
    "95": ("Myanmar", "UTC+6:30"),
    "98": ("Iran", "UTC+3:30"),
    "234": ("Nigeria", "UTC+1"),
    "254": ("Kenya", "UTC+3"),
    "353": ("Ireland", "UTC+0"),
    "358": ("Finland", "UTC+2"),
    "880": ("Bangladesh", "UTC+6"),
    "965": ("Kuwait", "UTC+3"),
    "966": ("Saudi Arabia", "UTC+3"),
    "968": ("Oman", "UTC+4"),
    "971": ("United Arab Emirates", "UTC+4"),
    "972": ("Israel", "UTC+2"),
    "973": ("Bahrain", "UTC+3"),
    "974": ("Qatar", "UTC+3"),
    "977": ("Nepal", "UTC+5:45"),
}

# Major Indian STD landline area codes (without leading 0)
IN_STD_CODES: Dict[str, str] = {
    "11": "New Delhi / Delhi NCR",
    "20": "Pune, Maharashtra",
    "22": "Mumbai, Maharashtra",
    "33": "Kolkata, West Bengal",
    "40": "Hyderabad, Telangana",
    "44": "Chennai, Tamil Nadu",
    "79": "Ahmedabad, Gujarat",
    "80": "Bengaluru, Karnataka",
    "120": "Noida / Ghaziabad, UP (NCR)",
    "124": "Gurugram, Haryana",
    "129": "Faridabad, Haryana",
    "135": "Dehradun, Uttarakhand",
    "141": "Jaipur, Rajasthan",
    "161": "Ludhiana, Punjab",
    "172": "Chandigarh / Mohali / Panchkula",
    "175": "Patiala, Punjab",
    "177": "Shimla, Himachal Pradesh",
    "181": "Jalandhar, Punjab",
    "183": "Amritsar, Punjab",
    "191": "Jammu, J&K",
    "194": "Srinagar, J&K",
    "261": "Surat, Gujarat",
    "265": "Vadodara, Gujarat",
    "281": "Rajkot, Gujarat",
    "291": "Jodhpur, Rajasthan",
    "294": "Udaipur, Rajasthan",
    "361": "Guwahati, Assam",
    "413": "Puducherry",
    "422": "Coimbatore, Tamil Nadu",
    "452": "Madurai, Tamil Nadu",
    "471": "Thiruvananthapuram, Kerala",
    "484": "Kochi, Kerala",
    "512": "Kanpur, Uttar Pradesh",
    "522": "Lucknow, Uttar Pradesh",
    "532": "Prayagraj, Uttar Pradesh",
    "542": "Varanasi, Uttar Pradesh",
    "562": "Agra, Uttar Pradesh",
    "612": "Patna, Bihar",
    "651": "Ranchi, Jharkhand",
    "674": "Bhubaneswar, Odisha",
    "712": "Nagpur, Maharashtra",
    "731": "Indore, Madhya Pradesh",
    "755": "Bhopal, Madhya Pradesh",
    "771": "Raipur, Chhattisgarh",
    "821": "Mysuru, Karnataka",
    "891": "Visakhapatnam, Andhra Pradesh",
}

# Verified well-known original Indian 4-digit mobile allocations (subject to MNP)
IN_MOBILE_PREFIXES: Dict[str, Tuple[str, str]] = {
    "9810": ("Delhi NCR", "Airtel"),
    "9811": ("Delhi NCR", "Vodafone Idea"),
    "9818": ("Delhi NCR", "Airtel"),
    "9871": ("Delhi NCR", "Airtel"),
    "9899": ("Delhi NCR", "Vodafone Idea"),
    "9814": ("Punjab", "Vodafone Idea"),
    "9815": ("Punjab", "Airtel"),
    "9872": ("Punjab", "Airtel"),
    "9876": ("Punjab", "Airtel"),
    "9878": ("Punjab", "Airtel"),
    "9888": ("Punjab", "Vodafone Idea"),
    "9417": ("Punjab", "BSNL"),
    "9463": ("Punjab", "BSNL"),
    "9812": ("Haryana", "Vodafone Idea"),
    "9813": ("Haryana", "Vodafone Idea"),
    "9896": ("Haryana", "Airtel"),
    "9416": ("Haryana", "BSNL"),
    "9816": ("Himachal Pradesh", "Airtel"),
    "9418": ("Himachal Pradesh", "BSNL"),
    "9820": ("Mumbai", "Vodafone Idea"),
    "9821": ("Mumbai", "Vodafone Idea"),
    "9867": ("Mumbai", "Airtel"),
    "9892": ("Mumbai", "Airtel"),
    "9822": ("Maharashtra & Goa", "Vodafone Idea"),
    "9823": ("Maharashtra & Goa", "Vodafone Idea"),
    "9850": ("Maharashtra & Goa", "Vodafone Idea"),
    "9890": ("Maharashtra & Goa", "Airtel"),
    "9824": ("Gujarat", "Vodafone Idea"),
    "9825": ("Gujarat", "Vodafone Idea"),
    "9879": ("Gujarat", "Vodafone Idea"),
    "9898": ("Gujarat", "Airtel"),
    "9828": ("Rajasthan", "Vodafone Idea"),
    "9829": ("Rajasthan", "Airtel"),
    "9845": ("Karnataka", "Airtel"),
    "9880": ("Karnataka", "Airtel"),
    "9886": ("Karnataka", "Vodafone Idea"),
    "9840": ("Chennai", "Airtel"),
    "9841": ("Chennai", "Aircel/Ported"),
    "9884": ("Chennai", "Vodafone Idea"),
    "9848": ("Andhra Pradesh & Telangana", "Vodafone Idea"),
    "9849": ("Andhra Pradesh & Telangana", "Airtel"),
    "9830": ("Kolkata", "Vodafone Idea"),
    "9831": ("Kolkata", "Airtel"),
    "9839": ("UP East", "Vodafone Idea"),
    "9415": ("UP East", "BSNL"),
    "9837": ("UP West", "Vodafone Idea"),
    "9897": ("UP West", "Airtel"),
    "9826": ("Madhya Pradesh & Chhattisgarh", "Vodafone Idea"),
    "9893": ("Madhya Pradesh & Chhattisgarh", "Airtel"),
    "9431": ("Bihar & Jharkhand", "BSNL"),
    "9437": ("Odisha", "BSNL"),
    "9847": ("Kerala", "Vodafone Idea"),
    "9447": ("Kerala", "BSNL"),
    "7009": ("Punjab", "Jio"),
    "7087": ("Punjab", "Airtel"),
    "7888": ("Punjab", "Jio"),
    "7973": ("Punjab", "Jio"),
    "8146": ("Punjab", "Airtel"),
    "8283": ("Punjab", "Jio"),
    "8427": ("Punjab", "Airtel"),
    "8872": ("Punjab", "Vodafone Idea"),
    "9501": ("Punjab", "Airtel"),
    "9779": ("Punjab", "Airtel"),
}

# Common Wi-Fi MAC OUI prefixes for quick phone/router vendor hints
MAC_OUI_HINTS: Dict[str, str] = {
    "f8-c4-f3": "Router / Network Device",
    "00-1a-11": "Google",
    "3c-5a-b4": "Google",
    "a4-77-33": "Google",
    "28-6c-07": "Xiaomi",
    "64-b4-73": "Xiaomi",
    "7c-1d-d9": "Xiaomi / Redmi",
    "f4-f5-db": "Xiaomi",
    "34-80-b3": "Xiaomi",
    "00-e0-4c": "Realtek / PC",
    "50-3e-aa": "TP-Link",
    "1c-3b-f3": "TP-Link",
    "b0-be-76": "TP-Link",
    "dc-a6-32": "Raspberry Pi",
}


# ── Helpers ───────────────────────────────────────────────────────────────────

def _get_adb_exe() -> str:
    """Locate adb executable safely."""
    adb = _find_exe("adb", [
        r"E:\voice\voice\adb",
        r"E:\voice\voice\scrcpy",
        os.path.expandvars(r"%LOCALAPPDATA%\Android\Sdk\platform-tools"),
    ])
    return adb or "adb"


def _load_known_devices() -> dict:
    if os.path.exists(KNOWN_DEVICES_FILE):
        try:
            with open(KNOWN_DEVICES_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return data
        except Exception:
            pass
    return {"phones": []}


def _save_known_phone(ip: str, label: str = "My Phone"):
    db = _load_known_devices()
    phones = [p for p in db.get("phones", []) if p.get("ip") != ip]
    phones.append({"ip": ip, "label": label})
    db["phones"] = phones
    try:
        with open(KNOWN_DEVICES_FILE, "w", encoding="utf-8") as f:
            json.dump(db, f, indent=2)
    except Exception:
        pass


# ── Part 1: Find Phone & Send Beep Signal ─────────────────────────────────────

def scan_lan_devices() -> List[Dict[str, str]]:
    """Scan local Windows ARP cache for active dynamic devices on the Wi-Fi LAN."""
    devices = []
    try:
        res = subprocess.run(["arp", "-a"], capture_output=True, text=True, timeout=4)
        for line in res.stdout.splitlines():
            m = re.match(r"^\s*(\d+\.\d+\.\d+\.\d+)\s+([0-9a-fA-F\-]{17})\s+(\w+)", line)
            if not m:
                continue
            ip, mac, kind = m.group(1), m.group(2).lower(), m.group(3).lower()
            if kind != "dynamic":
                continue
            oui = mac[:8]
            hint = MAC_OUI_HINTS.get(oui, "Wi-Fi Device")
            if ip.endswith(".1") and hint == "Wi-Fi Device":
                hint = "Wi-Fi Router / Gateway"
            hostname = ""
            try:
                hostname = socket.gethostbyaddr(ip)[0]
            except Exception:
                pass
            devices.append({
                "ip": ip,
                "mac": mac,
                "hint": hostname or hint,
            })
    except Exception as e:
        print(f"[LAN Scan Error] {e}")
    return devices


def _beep_adb_device(adb_exe: str, device_id: str) -> Tuple[bool, str]:
    """Send wake + notification beep/vibrate signal to an authorized Android device over ADB."""
    try:
        # 1. Wake screen
        subprocess.run([adb_exe, "-s", device_id, "shell", "input", "keyevent", "KEYCODE_WAKEUP"],
                       capture_output=True, timeout=4)

        # 2. Bump notification/media volume steps gently
        for _ in range(4):
            subprocess.run([adb_exe, "-s", device_id, "shell", "input", "keyevent", "KEYCODE_VOLUME_UP"],
                           capture_output=True, timeout=2)

        # 3. Post high-priority Android notification (triggers notification beep + vibration)
        notif = subprocess.run(
            [
                adb_exe, "-s", device_id, "shell",
                "cmd", "notification", "post", "-S", "bigtext",
                "-t", "JARVIS FIND MY PHONE", "jarvis_locate",
                "Locate signal active! Your phone is here."
            ],
            capture_output=True, text=True, timeout=4
        )

        # 4. Also trigger Termux vibrate/speech if Termux:API is available on that phone
        subprocess.run(
            [adb_exe, "-s", device_id, "shell", "sh", "-c",
             "command -v termux-vibrate >/dev/null 2>&1 && termux-vibrate -d 1500; "
             "command -v termux-tts-speak >/dev/null 2>&1 && termux-tts-speak 'Sir, your phone is right here'"],
            capture_output=True, timeout=4
        )

        log_activity("PHONE_FIND_ADB", f"Sent locate signal to {device_id}")
        if notif.returncode == 0:
            return True, f"Locate signal and notification beep sent to connected phone [{device_id}], Sir."
        return True, f"Wake and volume-up locate signal sent to phone [{device_id}], Sir."
    except Exception as e:
        return False, f"Connected to {device_id}, but signal failed: {e}"


def _send_lan_beacon(target_ips: List[str]) -> List[Tuple[str, str]]:
    """Send UDP discovery/beep packet on port 9876 to LAN targets & broadcast."""
    responders: List[Tuple[str, str]] = []
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    sock.settimeout(1.2)
    payload = b"JARVIS_BEEP_LOCATE"

    targets = ["255.255.255.255"] + list(dict.fromkeys(target_ips))
    for ip in targets:
        try:
            sock.sendto(payload, (ip, BEACON_PORT))
        except Exception:
            pass

    deadline = time.time() + 1.5
    while time.time() < deadline:
        try:
            data, addr = sock.recvfrom(1024)
            msg = data.decode("utf-8", errors="ignore").strip()
            responders.append((addr[0], msg or "JARVIS Phone Beacon"))
        except socket.timeout:
            break
        except Exception:
            break
    sock.close()
    return responders


def find_phone_signal(open_google_fallback: bool = False) -> str:
    """Locate and ring/beep the user's phone via ADB, Wi-Fi beacon, or Find My Device."""
    # 1. Check USB / Wi-Fi ADB authorized devices
    adb_devices = get_connected_devices()
    if adb_devices:
        adb_exe = _get_adb_exe()
        results = []
        for dev in adb_devices:
            ok, msg = _beep_adb_device(adb_exe, dev)
            results.append(msg)
        return " ".join(results)

    # 2. Check Wi-Fi LAN & send UDP beep beacon to known/ARP phones
    lan_devices = scan_lan_devices()
    saved = [p["ip"] for p in _load_known_devices().get("phones", []) if p.get("ip")]
    candidate_ips = saved + [d["ip"] for d in lan_devices if not d["ip"].endswith(".1")]
    responders = _send_lan_beacon(candidate_ips)

    if responders:
        names = ", ".join(f"{name} at {ip}" for ip, name in responders)
        log_activity("PHONE_FIND_WIFI", f"Beep acknowledged by: {names}")
        return f"Signal received, Sir. Triggered audio beep on: {names}."

    # 3. Optional Google Find My Device launch if explicitly requested
    if open_google_fallback:
        webbrowser.open("https://www.google.com/android/find/")
        log_activity("PHONE_FIND_WEB", "Opened Google Find My Device")
        return "Opened Google Find My Device in your browser, Sir. Click 'Play Sound' to ring your phone even on silent."

    # 4. Honest status report of LAN + clear instructions
    non_router = [d for d in lan_devices if not d["ip"].endswith(".1")]
    lan_note = (
        f"Detected {len(non_router)} other device(s) on your Wi-Fi: "
        + ", ".join(f"{d['ip']} ({d['hint']})" for d in non_router[:4])
        if non_router
        else "No active phone listener or ADB device is currently connected."
    )
    return (
        f"No authorized USB/ADB phone or Wi-Fi beep listener responded, Sir. {lan_note} "
        f"Say 'open find my device' to ring it via Google, or run the Termux phone beacon on your mobile."
    )


def get_termux_beacon_command() -> str:
    """Return a tiny Termux Python listener command the user can run on their phone for Wi-Fi beeps."""
    return (
        "python -c \"import socket,os; s=socket.socket(2,2); s.bind(('',9876)); "
        "print('JARVIS Beep Ready'); "
        "[ (s.sendto(b'Phone Ready', a), os.system('termux-vibrate -d 1500; termux-tts-speak Here')) "
        "for d,a in iter(lambda: s.recvfrom(1024), None) if b'JARVIS_BEEP' in d ]\""
    )


# ── Part 2: Call Origin & Phone Number Tracker ────────────────────────────────

def _extract_phone_number(text: str) -> Optional[str]:
    """Extract a probable phone number (keeping optional leading '+') from text."""
    # Join spaced digit groups spoken by voice recognition (e.g., "+91 98140 12345")
    m = re.search(r"(\+?\d[\d\s\-().]{5,18}\d)", text)
    if not m:
        return None
    raw = m.group(1).strip()
    has_plus = raw.startswith("+")
    digits = re.sub(r"\D", "", raw)
    if len(digits) < 7 or len(digits) > 15:
        return None
    return ("+" + digits) if has_plus else digits


def lookup_phone_number(raw_number: str) -> str:
    """Identify country, city/STD area, service type, and telecom circle for a phone number."""
    cleaned = _extract_phone_number(raw_number) or re.sub(r"[^\d+]", "", raw_number)
    if not cleaned or len(re.sub(r"\D", "", cleaned)) < 7:
        return "Please provide a valid phone number with at least 7 digits, Sir."

    digits = re.sub(r"\D", "", cleaned)
    has_plus = cleaned.startswith("+")

    # Normalize international 00 prefix (e.g., 0091...)
    if digits.startswith("00") and len(digits) > 10:
        digits = digits[2:]
        has_plus = True

    # 1. Special Indian Toll-Free & TRAI Telemarketing / Service Prefixes
    local_in = digits[2:] if (digits.startswith("91") and len(digits) >= 12) else digits
    if local_in.startswith("1800") or local_in.startswith("1860"):
        kind = "Toll-Free" if local_in.startswith("1800") else "Shared-Cost"
        return (
            f"Number {cleaned} is an Indian {kind} Customer Support / Helpline number, Sir. "
            f"Note: exact physical caller coordinates are restricted to telecom operators."
        )

    if len(local_in) == 10 and local_in.startswith("140"):
        return (
            f"Number {cleaned} uses India's 140-series, which is a TRAI-registered Telemarketing / Promotional caller, Sir."
        )

    if len(local_in) == 10 and local_in.startswith("160"):
        return (
            f"Number {cleaned} uses India's 160-series, which is a TRAI-registered Banking, Financial, or Government service caller, Sir."
        )

    # 2. Detect Country
    country = "India"
    timezone = "IST (UTC+05:30)"
    national = digits

    if has_plus or (len(digits) > 10 and not digits.startswith("0")):
        matched_cc = None
        for cc_len in (3, 2, 1):
            cand = digits[:cc_len]
            if cand in COUNTRY_CODES:
                matched_cc = cand
                break
        if matched_cc:
            country, timezone = COUNTRY_CODES[matched_cc]
            national = digits[len(matched_cc):]
        else:
            return (
                f"Number {cleaned} appears to be an international number with an unrecognized calling prefix, Sir. "
                f"Live GPS tracking is restricted to telecom carriers."
            )

    # 3. Non-India International Number Report
    if country != "India":
        log_activity("CALL_TRACE", f"{cleaned} -> {country}")
        return (
            f"Call Origin Report for {cleaned}, Sir: Country is {country} (Timezone: {timezone}). "
            f"Note: exact city/tower location is restricted to telecom carriers and authorized agencies."
        )

    # 4. Indian National Number (Mobile vs STD Landline)
    nat = national.lstrip("0")

    # 10-digit Indian Mobile (starts with 6, 7, 8, or 9)
    if len(nat) == 10 and nat[0] in {"6", "7", "8", "9"}:
        pref4 = nat[:4]
        alloc = IN_MOBILE_PREFIXES.get(pref4)
        log_activity("CALL_TRACE", f"{cleaned} -> India Mobile ({pref4})")
        if alloc:
            circle, operator = alloc
            return (
                f"Call Origin Report for +91 {nat}, Sir: Indian Mobile number. "
                f"Original telecom circle is {circle} (initial allocation: {operator}, timezone IST). "
                f"Note: operator or circle may differ if ported via MNP, and live GPS tower tracking is restricted to carriers."
            )
        return (
            f"Call Origin Report for +91 {nat}, Sir: Valid Indian Mobile number (IST, UTC+05:30). "
            f"Exact current city or live tower location is restricted to telecom carriers due to MNP and privacy rules."
        )

    # Indian STD Landline (typically 10 digits with STD code + subscriber number)
    for std_len in (3, 2):
        std = nat[:std_len]
        if std in IN_STD_CODES:
            city = IN_STD_CODES[std]
            log_activity("CALL_TRACE", f"{cleaned} -> STD 0{std} ({city})")
            return (
                f"Call Origin Report for {cleaned}, Sir: Indian Landline / Fixed-Line call "
                f"from STD area 0{std} — {city} (Timezone: IST)."
            )

    return (
        f"Number {cleaned} resolves to India (IST), Sir, though it does not match a standard 10-digit mobile or mapped STD area code."
    )


def track_last_adb_call() -> str:
    """Inspect the latest incoming/missed call on an authorized USB/ADB phone and trace its origin."""
    adb_devices = get_connected_devices()
    if not adb_devices:
        return (
            "No authorized USB/ADB phone is connected right now, Sir. "
            "Either plug in your phone with USB debugging enabled, or say 'track number <phone number>' directly."
        )

    adb_exe = _get_adb_exe()
    dev = adb_devices[0]
    try:
        res = subprocess.run(
            [
                adb_exe, "-s", dev, "shell",
                "content", "query", "--uri", "content://call_log/calls",
                "--projection", "number:name:type:date",
                "--sort", "date DESC"
            ],
            capture_output=True, text=True, timeout=6
        )
        lines = [ln.strip() for ln in res.stdout.splitlines() if "number=" in ln]
        if not lines:
            return f"Connected to phone [{dev}], Sir, but the call log returned no readable entries."

        # Pick first incoming (type=1) or missed (type=3), else newest entry
        chosen = lines[0]
        for ln in lines[:10]:
            if "type=1" in ln or "type=3" in ln:
                chosen = ln
                break

        num_m = re.search(r"number=([^,]+)", chosen)
        name_m = re.search(r"name=([^,]+)", chosen)
        number = num_m.group(1).strip() if num_m else ""
        caller_name = name_m.group(1).strip() if name_m else "Unknown"
        if caller_name.upper() == "NULL":
            caller_name = "Unsaved Caller"

        if not number:
            return f"Found a recent call entry on [{dev}], Sir, but the caller ID was hidden/private."

        origin_report = lookup_phone_number(number)
        return f"Last call on [{dev}] was from {caller_name} ({number}). {origin_report}"
    except Exception as e:
        return f"Unable to read call log from [{dev}], Sir: {e}"


# ── Command Router ────────────────────────────────────────────────────────────

def handle_device_or_call_command(text: str) -> Tuple[bool, str]:
    """Route voice/text commands for finding a phone or tracking a call's origin."""
    t = text.lower().strip()

    # 1. Register a phone IP for Wi-Fi pings: "register phone 192.168.1.25"
    reg_m = re.search(r"register (?:my )?phone\s+(\d+\.\d+\.\d+\.\d+)", t)
    if reg_m:
        ip = reg_m.group(1)
        _save_known_phone(ip)
        return True, f"Registered your phone IP {ip} for local Wi-Fi locate signals, Sir."

    # 2. Phone Beacon command helper
    if any(p in t for p in ["phone beacon", "beacon script", "termux beep", "beep script"]):
        cmd = get_termux_beacon_command()
        return True, f"Run this listener in Termux on your phone to allow instant Wi-Fi beeps, Sir:\n{cmd}"

    # 3. Google Find My Device explicit trigger
    if any(p in t for p in ["find my device", "google find my", "ring my phone online"]):
        return True, find_phone_signal(open_google_fallback=True)

    # 4. Find / Beep / Ping Phone
    find_triggers = [
        "find my phone", "find phone", "locate my phone", "locate phone",
        "beep my phone", "ping my phone", "ring my phone", "send signal to phone",
        "send signal to my phone", "where is my phone", "find device"
    ]
    if any(p in t for p in find_triggers):
        return True, find_phone_signal(open_google_fallback=False)

    # 5. Scan Wi-Fi Devices
    if any(p in t for p in ["scan wifi devices", "scan network devices", "connected wifi devices", "devices on my wifi"]):
        devs = scan_lan_devices()
        if not devs:
            return True, "No dynamic LAN devices found in the local ARP table right now, Sir."
        summary = ", ".join(f"{d['ip']} ({d['hint']})" for d in devs[:6])
        return True, f"Active LAN devices detected, Sir: {summary}."

    # 6. Track Last Call on Connected Phone
    if any(p in t for p in ["last call", "last incoming call", "who called me", "track recent call"]):
        return True, track_last_adb_call()

    # 7. Track / Trace a Call or Phone Number Origin
    call_track_words = [
        "track call", "trace call", "track number", "trace number",
        "track phone number", "trace phone number", "where is this call",
        "where is call from", "call origin", "caller location", "number location",
        "calling from", "check number", "who owns number",
        "show location", "show number location", "open number location", "location on map"
    ]
    if any(p in t for p in call_track_words) or (
        ("track" in t or "trace" in t or "where" in t or "location" in t) and _extract_phone_number(t) is not None
    ):
        num = _extract_phone_number(text)
        if num:
            if any(p in t for p in ["show location", "number location", "location on map", "open number location"]):
                return True, open_phone_location_map(num)
            return True, lookup_phone_number(num)
        return True, "Please say or type the phone number you want me to trace, Sir (for example: 'track number +91 98140 12345')."

    return False, ""


def get_phone_location(raw_number: str) -> Tuple[str, str]:
    """Return (location label, lookup basis) for approximate number origin. It is not live GPS."""
    cleaned = _extract_phone_number(raw_number) or re.sub(r"[^\d+]", "", raw_number)
    digits = re.sub(r"\D", "", cleaned)
    if digits.startswith("00"):
        digits = digits[2:]

    if digits.startswith("91") and len(digits) >= 12:
        national = digits[2:].lstrip("0")
        country = "India"
    else:
        national = digits
        country = "India"
        for cc_len in (3, 2, 1):
            candidate = digits[:cc_len]
            if candidate in COUNTRY_CODES:
                country, _ = COUNTRY_CODES[candidate]
                national = digits[cc_len:].lstrip("0")
                break

    if country != "India":
        return country, "country calling code"

    if len(national) == 10 and national[0] in {"6", "7", "8", "9"}:
        allocation = IN_MOBILE_PREFIXES.get(national[:4])
        if allocation:
            return allocation[0], f"registered mobile-prefix allocation ({national[:4]}); may change by MNP"
        return "India", "valid Indian mobile number with no mapped initial allocation"

    for std_len in (3, 2):
        std = national[:std_len]
        if std in IN_STD_CODES:
            return IN_STD_CODES[std], f"STD area code 0{std}"

    return "India", "national India report; no exact city mapping available"


def open_phone_location_map(raw_number: str) -> str:
    """Open an approximate, legal location for a number in Google Maps."""
    location, basis = get_phone_location(raw_number)
    if not location:
        return "I could not determine an approximate location for that number, Sir."
    webbrowser.open(f"https://www.google.com/maps/search/?api=1&query={quote_plus(location)}")
    log_activity("CALL_LOCATION_MAP", f"{raw_number} -> {location}")
    return (
        f"Opened the approximate location for {location} on Google Maps, Sir. "
        f"Basis: {basis}. This is not the person's live GPS location."
    )
