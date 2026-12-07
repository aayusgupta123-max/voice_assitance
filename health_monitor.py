"""
JARVIS Health Monitor

Receives health summaries from an Android Health Connect companion app over the
local network. This module stores only the latest accepted data and provides
voice commands for JARVIS. It is not a medical diagnosis or emergency service.
"""

from __future__ import annotations

import json
import secrets
import threading
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Optional


PROJECT_DIR = Path(__file__).resolve().parent
HEALTH_FILE = PROJECT_DIR / "health_data.json"
TOKEN_FILE = PROJECT_DIR / "health_server.token"
DEFAULT_HOST = "0.0.0.0"
DEFAULT_PORT = 8766

_server: Optional[ThreadingHTTPServer] = None
_server_thread: Optional[threading.Thread] = None


def _get_or_create_token() -> str:
    try:
        token = TOKEN_FILE.read_text(encoding="utf-8").strip()
        if token:
            return token
    except OSError:
        pass

    token = secrets.token_urlsafe(24)
    TOKEN_FILE.write_text(token, encoding="utf-8")
    try:
        TOKEN_FILE.chmod(0o600)
    except Exception:
        pass
    return token


def _authorized(headers) -> bool:
    token = _get_or_create_token()
    supplied = headers.get("Authorization", "")
    if supplied.lower().startswith("bearer "):
        return secrets.compare_digest(supplied[7:].strip(), token)
    return secrets.compare_digest(headers.get("X-JARVIS-Health-Token", ""), token)


def _number(value: Any) -> Optional[float]:
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
        return number if number >= 0 else None
    except (TypeError, ValueError):
        return None


def _normalize(payload: dict[str, Any]) -> dict[str, Any]:
    """Accept common Android companion-app field names and normalize units."""
    result: dict[str, Any] = {
        "received_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "device": str(payload.get("device") or payload.get("source") or "Android phone")[:80],
    }

    if payload.get("timestamp"):
        result["timestamp"] = str(payload["timestamp"])

    alias_groups = {
        "steps": ("steps", "step_count", "stepCount"),
        "heart_rate": ("heart_rate", "heartRate", "bpm"),
        "resting_heart_rate": ("resting_heart_rate", "restingHeartRate"),
        "spo2": ("spo2", "blood_oxygen", "oxygenSaturation"),
        "weight_kg": ("weight_kg", "weightKg", "weight"),
        "calories": ("calories", "active_calories", "activeCalories"),
        "distance_meters": ("distance_meters", "distanceMeters", "distance"),
    }

    for field, aliases in alias_groups.items():
        for alias in aliases:
            number = _number(payload.get(alias))
            if number is not None:
                result[field] = int(number) if number.is_integer() else round(number, 2)
                break

    nested = payload.get("heartRate")
    if isinstance(nested, dict):
        number = _number(nested.get("bpm") or nested.get("beatsPerMinute") or nested.get("value"))
        if number is not None:
            result["heart_rate"] = int(number)

    nested = payload.get("sleep")
    if isinstance(nested, dict):
        sleep: dict[str, Any] = {}
        minutes = _number(nested.get("duration_minutes") or nested.get("durationMinutes") or nested.get("minutes"))
        if minutes is not None:
            sleep["duration_minutes"] = int(minutes)
        for key in ("bedtime", "wake_time", "stage_summary", "quality"):
            if nested.get(key) is not None:
                sleep[key] = nested[key]
        if sleep:
            result["sleep"] = sleep
    else:
        minutes = _number(payload.get("sleep_duration_minutes") or payload.get("sleepMinutes"))
        if minutes is not None:
            result["sleep"] = {"duration_minutes": int(minutes)}

    return result


def save_health_data(payload: dict[str, Any]) -> dict[str, Any]:
    record = _normalize(payload)
    temp_file = HEALTH_FILE.with_suffix(".tmp")
    temp_file.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    temp_file.replace(HEALTH_FILE)
    return record


def load_health_data() -> Optional[dict[str, Any]]:
    try:
        data = json.loads(HEALTH_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


class HealthRequestHandler(BaseHTTPRequestHandler):
    server_version = "JARVISHealthMonitor/1.0"

    def log_message(self, format: str, *args) -> None:
        print(f"[Health Monitor] {format % args}")

    def _json_response(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:
        if self.path != "/health":
            self._json_response(404, {"error": "Not found"})
            return
        if not _authorized(self.headers):
            self._json_response(401, {"error": "Unauthorized"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 100_000:
                self._json_response(400, {"error": "Invalid payload size"})
                return
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            if not isinstance(payload, dict):
                raise ValueError("JSON body must be an object")
            record = save_health_data(payload)
            print("[Health Monitor] Received and stored a new health summary")
            self._json_response(200, {"ok": True, "received_at": record["received_at"]})
        except (json.JSONDecodeError, UnicodeDecodeError, ValueError) as exc:
            self._json_response(400, {"error": str(exc)})
        except Exception as exc:
            self._json_response(500, {"error": f"Storage failed: {exc}"})

    def do_GET(self) -> None:
        if self.path == "/health/status":
            record = load_health_data()
            self._json_response(200, {"server": "online", "has_data": record is not None})
            return
        if self.path == "/health/latest":
            if not _authorized(self.headers):
                self._json_response(401, {"error": "Unauthorized"})
                return
            record = load_health_data()
            self._json_response(200, record or {})
            return
        self._json_response(404, {"error": "Not found"})


def start_health_server(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT) -> tuple[bool, str]:
    global _server, _server_thread
    if _server is not None:
        return True, f"Health receiver is already active on port {port}."

    try:
        _server = ThreadingHTTPServer((host, port), HealthRequestHandler)
        _server_thread = threading.Thread(target=_server.serve_forever, name="JarvisHealthServer", daemon=True)
        _server_thread.start()
        token = _get_or_create_token()
        return True, (
            f"Health receiver active on your local network, port {port}. "
            f"Pairing token: {token}"
        )
    except Exception as exc:
        _server = None
        return False, f"Could not start the health receiver: {exc}"


def stop_health_server() -> tuple[bool, str]:
    global _server, _server_thread
    if _server is None:
        return True, "The health receiver is already offline."
    try:
        _server.shutdown()
        _server.server_close()
        _server = None
        _server_thread = None
        return True, "The health receiver is offline."
    except Exception as exc:
        return False, f"Could not stop the health receiver: {exc}"


def get_health_status() -> str:
    data = load_health_data()
    if not data:
        return "No phone health data has been received yet, sir."

    timestamp = data.get("timestamp") or data.get("received_at") or "an unknown time"
    parts = [f"Latest health summary received at {timestamp}."]

    if data.get("heart_rate") is not None:
        parts.append(f"Heart rate: {data['heart_rate']} beats per minute.")
    if data.get("resting_heart_rate") is not None:
        parts.append(f"Resting heart rate: {data['resting_heart_rate']} beats per minute.")
    if data.get("spo2") is not None:
        parts.append(f"Blood oxygen: {data['spo2']} percent.")
    if data.get("steps") is not None:
        parts.append(f"Steps: {data['steps']}.")
    if data.get("sleep"):
        minutes = data["sleep"].get("duration_minutes")
        if minutes is not None:
            hours, mins = divmod(int(minutes), 60)
            parts.append(f"Sleep: {hours} hours and {mins} minutes.")
    if data.get("calories") is not None:
        parts.append(f"Active calories: {data['calories']}.")

    parts.append("This is a data summary, not a medical diagnosis.")
    return " ".join(parts)


def handle_health_command(text: str) -> tuple[bool, str]:
    t = text.lower().strip()

    if any(p in t for p in [
        "check my health", "my health data", "phone health", "health summary",
        "show health", "health status", "check health", "phone vitals"
    ]):
        return True, get_health_status()

    if any(p in t for p in ["my heart rate", "heart rate", "pulse", "bpm"]):
        data = load_health_data()
        if not data or data.get("heart_rate") is None:
            return True, "No recent heart-rate reading is available from the phone, sir."
        return True, f"Your latest phone heart-rate reading is {data['heart_rate']} beats per minute."

    if any(p in t for p in ["how many steps", "step count", "my steps", "steps today"]):
        data = load_health_data()
        if not data or data.get("steps") is None:
            return True, "No recent step count is available from the phone, sir."
        return True, f"Your latest phone step count is {data['steps']}, sir."

    if any(p in t for p in ["my sleep", "sleep data", "how did i sleep", "sleep duration"]):
        data = load_health_data()
        if not data or not data.get("sleep") or data["sleep"].get("duration_minutes") is None:
            return True, "No recent sleep duration is available from the phone, sir."
        minutes = int(data["sleep"]["duration_minutes"])
        hours, mins = divmod(minutes, 60)
        return True, f"Your latest phone sleep record is {hours} hours and {mins} minutes."

    if any(p in t for p in ["start health server", "enable phone health", "start health monitor"]):
        ok, msg = start_health_server()
        return True, msg

    if any(p in t for p in ["stop health server", "disable phone health", "stop health monitor"]):
        ok, msg = stop_health_server()
        return True, msg

    if any(p in t for p in ["health server status", "phone health server status"]):
        if _server is None:
            return True, "The phone health receiver is offline."
        data = load_health_data()
        if data:
            return True, "The phone health receiver is online and a recent health summary is stored."
        return True, "The phone health receiver is online and waiting for a phone health summary."

    return False, ""
