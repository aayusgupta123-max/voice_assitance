"""
JARVIS - AI Brain Module (Authentic Persona)
Uses Google Gemini with J.A.R.V.I.S. personality, emotional intelligence, and natural delivery.
"""

import json
import os
import urllib.error
import urllib.request

try:
    import requests
except ModuleNotFoundError:  # pragma: no cover
    requests = None

from config import GEMINI_API_KEY, GEMINI_MODEL, JARVIS_SYSTEM_PROMPT

try:
    import config as _cfg
except ImportError:
    _cfg = None

try:
    from local_llm import ask_local_llm, find_gguf_model
except ImportError:
    ask_local_llm = lambda msg, hist, sys_p, max_tokens=180: (False, "local_llm unavailable")
    find_gguf_model = lambda: ""

_runtime_offline_mode = bool(getattr(_cfg, "OFFLINE_MODE", False)) if _cfg else False


def is_offline_mode() -> bool:
    return _runtime_offline_mode


def set_offline_mode(enabled: bool):
    global _runtime_offline_mode
    _runtime_offline_mode = bool(enabled)

try:
    from memory_manager import get_memory_summary_for_prompt, recall_memories
except ImportError:
    get_memory_summary_for_prompt = lambda: ""
    recall_memories = lambda q: []

try:
    from config import MAX_RESPONSE_TOKENS
except ImportError:
    MAX_RESPONSE_TOKENS = 80
Gemini_api_key = "AQ.Ab8RN6LMko_pyRhUNfv29_HRoGU5vJzkKfxXOrdtWYbtXwt8Pg"
FALLBACK_MODELS = [
    GEMINI_MODEL,
    "gemini-flash-lite-latest",
    "gemini-3.8-flash",
]


def get_gemini_key() -> str:
    """Retrieve Gemini API key with multiple fallbacks and clean whitespace."""
    key = (GEMINI_API_KEY or "").strip().strip('"').strip("'")
    if key and key != "your_gemini_api_key_here":
        return key

    key_file = os.path.join(os.path.dirname(__file__), "api_key.txt")
    if os.path.exists(key_file):
        try:
            with open(key_file, "r", encoding="utf-8") as f:
                for line in f:
                    clean = line.strip().strip('"').strip("'")
                    if clean and not clean.startswith("#"):
                        return clean
        except Exception:
            pass

    return os.environ.get("GEMINI_API_KEY", "").strip()


def _post_json(url: str, payload: dict, timeout: int = 8):
    """Send a JSON payload using requests when available, otherwise urllib."""
    if requests is not None:
        return requests.post(url, json=payload, timeout=timeout)

    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read().decode("utf-8")
            class _Response:
                status_code = response.status

                @staticmethod
                def json():
                    return json.loads(body) if body else {}

            return _Response()
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="ignore")

        class _Response:
            status_code = exc.code

            @staticmethod
            def json():
                return json.loads(body) if body else {}

        return _Response()


def _build_system_prompt() -> str:
    """Assemble JARVIS persona, live IST chronometer, and persistent memory summary."""
    import datetime
    now_ist = datetime.datetime.now()
    chronos_info = (
        f"\n[SYSTEM CHRONOMETER & REGION]\n"
        f"Region: India (IST, UTC+05:30)\n"
        f"Today's Date: {now_ist.strftime('%A, %d %B %Y')}\n"
        f"Current Time: {now_ist.strftime('%I:%M %p')}\n"
        f"All factual market queries and temporal reasoning must align strictly with this date.\n"
    )
    system_text = JARVIS_SYSTEM_PROMPT + chronos_info
    memories_ctx = get_memory_summary_for_prompt()
    if memories_ctx:
        system_text += f"\n{memories_ctx}"
    return system_text


def ask_ai(user_message: str, conversation_history: list) -> str:
    """Route to local llama.cpp in offline mode, or Gemini with local fallback."""
    system_text = _build_system_prompt()

    # 1. Strict Offline Mode: use local llama.cpp first, never hit cloud API
    if is_offline_mode():
        ok, reply = ask_local_llm(
            user_message,
            conversation_history,
            system_text,
            max_tokens=MAX_RESPONSE_TOKENS,
        )
        if ok and reply:
            return reply
        return _smart_fallback(user_message, offline_note=True)

    key = get_gemini_key()

    if not key:
        ok, reply = ask_local_llm(user_message, conversation_history, system_text, MAX_RESPONSE_TOKENS)
        if ok and reply:
            return reply
        return _smart_fallback(user_message)

    contents = []
    # Include up to last 4 turns ensuring strict role alternation (user <-> model)
    last_role = None
    for msg in conversation_history[-4:]:
        role = "user" if msg.get("role") == "user" else "model"
        text_content = (msg.get("content") or "").strip()
        if text_content and role != last_role:
            contents.append({
                "role": role,
                "parts": [{"text": text_content[:300]}]
            })
            last_role = role

    # Ensure last turn before user_message is not "user"
    if contents and contents[-1]["role"] == "user":
        contents.pop()

    contents.append({
        "role": "user",
        "parts": [{"text": user_message}]
    })

    payload = {
        "system_instruction": {
            "parts": [{"text": system_text}]
        },
        "contents": contents,
        "generationConfig": {
            "maxOutputTokens": MAX_RESPONSE_TOKENS,
            "temperature": 0.75,
        }
    }

    for model_name in list(dict.fromkeys(FALLBACK_MODELS)):
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={key}"
        try:
            resp = _post_json(url, payload, timeout=12)
            if resp.status_code == 200:
                data = resp.json()
                candidates = data.get("candidates", [])
                if candidates:
                    parts = candidates[0].get("content", {}).get("parts", [])
                    if parts:
                        return parts[0].get("text", "").strip()
            elif resp.status_code in (404, 429, 503):
                continue
        except Exception:
            continue

    # Cloud failed / unreachable — try local llama.cpp before scripted fallback
    ok, reply = ask_local_llm(user_message, conversation_history, system_text, MAX_RESPONSE_TOKENS)
    if ok and reply:
        return reply
    return _smart_fallback(user_message)


def _smart_fallback(text: str, offline_note: bool = False) -> str:
    """Authentic Jarvis offline replies with memory awareness and safe math."""
    import re
    t = text.lower().strip()

    # Check offline memory match
    try:
        recalled = recall_memories(text)
        if recalled:
            return f"According to my stored memory files, sir: {recalled[0]['text']}."
    except Exception:
        pass

    # Safe basic arithmetic evaluation offline
    math_m = re.search(r"(\d+(?:\.\d+)?)\s*([+\-*/])\s*(\d+(?:\.\d+)?)", t)
    if math_m:
        try:
            a, op, b = float(math_m.group(1)), math_m.group(2), float(math_m.group(3))
            res = {"+": a + b, "-": a - b, "*": a * b, "/": (a / b if b != 0 else None)}[op]
            if res is not None:
                clean_res = int(res) if res.is_integer() else round(res, 4)
                return f"The result is {clean_res}, Sir."
        except Exception:
            pass

    if any(w in t for w in ["hello", "hi", "hey"]):
        return "At your service, sir. Offline local protocols are standing by."
    if "how are you" in t:
        return "Functioning locally with zero cloud dependency, sir. Ready for your commands."
    if "joke" in t:
        return "I would make a chemistry joke, sir, but I'm afraid I wouldn't get a reaction."
    if "thank" in t:
        return "Always an absolute pleasure, sir."

    if offline_note and not find_gguf_model():
        return (
            "Offline Mode is active, Sir, and my local .gguf brain is not connected yet. "
            "Local PC skills still work offline, or say 'go online' to use Gemini temporarily."
        )
    return "Offline Mode is active, Sir. Local PC commands are ready, or connect your .gguf brain in the models folder for full offline chat."
    
