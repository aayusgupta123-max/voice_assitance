"""
JARVIS Local LLM Bridge (llama.cpp)
Connects JARVIS to a local llama-server binary and .gguf model with zero cloud tokens.
Supports auto-detecting llama-server.exe and .gguf brains, plus /v1/chat/completions
and legacy /completion endpoints.
"""

import os
import glob
import json
import time
import shutil
import socket
import subprocess
import urllib.request
import urllib.error
import urllib.parse
from typing import Optional, Tuple, List

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODELS_DIR = os.path.join(BASE_DIR, "models")
LLAMA_DIR = os.path.join(BASE_DIR, "llama")

try:
    import config as _cfg
except ImportError:
    _cfg = None


def get_local_llm_url() -> str:
    url = (getattr(_cfg, "LOCAL_LLM_URL", "http://127.0.0.1:8080") if _cfg else "http://127.0.0.1:8080")
    return (url or "http://127.0.0.1:8080").rstrip("/")


def find_llama_server() -> str:
    """Locate llama-server.exe in config path, project folders, or PATH."""
    cfg_exe = getattr(_cfg, "LLAMA_SERVER_EXE", "") if _cfg else ""
    candidates = [
        cfg_exe,
        os.path.join(LLAMA_DIR, "llama-server.exe"),
        os.path.join(BASE_DIR, "llama-server.exe"),
        os.path.join(BASE_DIR, "llama.cpp", "build", "bin", "Release", "llama-server.exe"),
        os.path.join(BASE_DIR, "llama.cpp", "llama-server.exe"),
    ]
    for path in candidates:
        if path and os.path.isfile(path):
            return path
    found = shutil.which("llama-server") or shutil.which("llama-server.exe")
    return found or ""


def find_gguf_model() -> str:
    """Locate a .gguf brain model in config path, models/, or llama/ directories."""
    cfg_model = getattr(_cfg, "LLAMA_MODEL_PATH", "") if _cfg else ""
    if cfg_model and os.path.isfile(cfg_model):
        return cfg_model

    for folder in (MODELS_DIR, LLAMA_DIR, BASE_DIR):
        if os.path.isdir(folder):
            matches = sorted(glob.glob(os.path.join(folder, "**", "*.gguf"), recursive=True))
            if matches:
                return matches[0]
    return ""


def is_llama_server_running(base_url: Optional[str] = None) -> bool:
    """Check if llama-server HTTP endpoint is reachable right now (fast TCP check first)."""
    url_root = (base_url or get_local_llm_url()).rstrip("/")
    try:
        parsed = urllib.parse.urlparse(url_root)
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        with socket.create_connection((host, port), timeout=0.25):
            pass
    except Exception:
        return False

    for endpoint in ("/health", "/v1/models"):
        try:
            req = urllib.request.Request(f"{url_root}{endpoint}", method="GET")
            with urllib.request.urlopen(req, timeout=1.5) as resp:
                if resp.status == 200:
                    data = resp.read().decode("utf-8", errors="ignore")
                    if endpoint == "/health" and '"status":"loading model"' in data:
                        continue
                    return True
        except Exception:
            continue
    return False


def start_llama_server() -> Tuple[bool, str]:
    """Launch local llama-server in the background if both binary and .gguf model exist."""
    base_url = get_local_llm_url()
    if is_llama_server_running(base_url):
        return True, f"Local LLaMA brain is already active at {base_url}, Sir."

    exe = find_llama_server()
    model = find_gguf_model()

    if not exe:
        return False, (
            "llama-server.exe was not found, Sir. Place your llama.cpp binaries inside "
            f"{LLAMA_DIR} or set LLAMA_SERVER_EXE in config.py."
        )
    if not model:
        return False, (
            f"No .gguf model brain found yet, Sir. Once you download your .gguf model into "
            f"{MODELS_DIR}, say 'start local brain' to connect it."
        )

    # Extract port from LOCAL_LLM_URL if customized
    port = "8080"
    try:
        if ":" in base_url.split("//")[-1]:
            port = base_url.split(":")[-1].split("/")[0]
    except Exception:
        port = "8080"

    try:
        os.makedirs(MODELS_DIR, exist_ok=True)
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        subprocess.Popen(
            [
                exe,
                "-m", model,
                "--host", "127.0.0.1",
                "--port", port,
                "-c", "2048",
                "-ngl", "0",
            ],
            cwd=os.path.dirname(exe),
            creationflags=flags,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        # Briefly wait for server socket
        for _ in range(8):
            time.sleep(0.6)
            if is_llama_server_running(base_url):
                return True, f"Local brain [{os.path.basename(model)}] connected on port {port}, Sir."
        return True, f"Started llama-server with [{os.path.basename(model)}]; still warming up, Sir."
    except Exception as e:
        return False, f"Failed to launch llama-server: {e}"


def _post_local_json(url: str, payload: dict, timeout: int = 25) -> Optional[dict]:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        if resp.status == 200:
            return json.loads(resp.read().decode("utf-8"))
    return None


def _clean_llm_reply(text: str) -> str:
    for tok in ("<|im_end|>", "<|endoftext|>", "</s>", "<|eot_id|>"):
        text = text.replace(tok, "")
    return text.strip()


def ask_local_llm(
    user_message: str,
    conversation_history: List[dict],
    system_prompt: str,
    max_tokens: int = 180,
) -> Tuple[bool, str]:
    """Query local llama.cpp server. Auto-starts server if binary + model are ready."""
    base_url = get_local_llm_url()

    if not is_llama_server_running(base_url):
        if find_llama_server() and find_gguf_model():
            start_llama_server()
        if not is_llama_server_running(base_url):
            return False, "local llama-server not running or .gguf brain not loaded yet"

    # 1. OpenAI-compatible chat completions endpoint (standard in llama.cpp server)
    messages = [{"role": "system", "content": system_prompt}]
    for msg in conversation_history[-4:]:
        role = "user" if msg.get("role") == "user" else "assistant"
        content = (msg.get("content") or "").strip()
        if content:
            messages.append({"role": role, "content": content[:300]})
    messages.append({"role": "user", "content": user_message})

    try:
        data = _post_local_json(
            f"{base_url}/v1/chat/completions",
            {
                "messages": messages,
                "max_tokens": max_tokens,
                "temperature": 0.7,
                "stream": False,
            },
        )
        choices = (data or {}).get("choices") or []
        if choices:
            reply = choices[0].get("message", {}).get("content", "")
            reply = _clean_llm_reply(reply)
            if reply:
                return True, reply
    except Exception:
        pass

    # 2. Legacy /completion fallback
    prompt = f"System: {system_prompt}\nUser: {user_message}\nJARVIS:"
    try:
        data = _post_local_json(
            f"{base_url}/completion",
            {
                "prompt": prompt,
                "n_predict": max_tokens,
                "temperature": 0.7,
                "stop": ["User:", "\nUser", "<|im_end|>"],
                "stream": False,
            },
        )
        reply = _clean_llm_reply((data or {}).get("content", ""))
        if reply:
            return True, reply
    except Exception as e:
        return False, str(e)

    return False, "empty response from local llama-server"


def get_offline_status() -> str:
    """Report clear diagnostic readiness of offline AI, speech input, and voice output."""
    try:
        from brain import is_offline_mode
        offline_flag = is_offline_mode()
    except Exception:
        offline_flag = bool(getattr(_cfg, "OFFLINE_MODE", False)) if _cfg else False
    exe = find_llama_server()
    model = find_gguf_model()
    running = is_llama_server_running()

    vosk_ready = False
    if os.path.isdir(MODELS_DIR):
        for name in os.listdir(MODELS_DIR):
            if "vosk" in name.lower() and os.path.isdir(os.path.join(MODELS_DIR, name)):
                vosk_ready = True
                break

    parts = [
        f"Offline Mode is {'ENABLED' if offline_flag else 'DISABLED'}",
        f"llama-server: {'found' if exe else 'not placed in llama/ folder yet'}",
        f"GGUF Brain: {os.path.basename(model) if model else 'not downloaded into models/ folder yet'}",
        f"Local AI Server: {'ONLINE' if running else 'standby (waiting for brain)'}",
        f"Offline Voice Output (SAPI): READY",
        f"Offline Voice Input (Vosk): {'READY' if vosk_ready else 'package installed, awaiting Vosk model folder in models/'}",
    ]
    return "Offline Architecture Status, Sir: " + ". ".join(parts) + "."
