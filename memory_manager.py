"""
JARVIS Memory & Logging Manager
Provides persistent long-term memory and comprehensive activity logging across sessions:
1. jarvis_chat.log      - Timestamped plain-text conversation log
2. jarvis_memory.json   - Structured persistent knowledge base (remembered facts, user profile, notes)
3. jarvis_activity.log  - Audit log for system events, commands, and security operations
"""

import os
import sys
import json
import time
import datetime
import threading
from typing import List, Dict, Tuple, Optional

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CHAT_LOG_FILE = os.path.join(BASE_DIR, "jarvis_chat.log")
MEMORY_JSON_FILE = os.path.join(BASE_DIR, "jarvis_memory.json")
ACTIVITY_LOG_FILE = os.path.join(BASE_DIR, "jarvis_activity.log")

_lock = threading.Lock()


# ─────────────────────────────────────────────────────────────────────────────
#  PERSISTENT DATA INITIALIZATION & LOADING
# ─────────────────────────────────────────────────────────────────────────────

def _load_memory_db() -> dict:
    """Load JSON memory database safely."""
    if not os.path.exists(MEMORY_JSON_FILE):
        return {
            "version": "2.0",
            "created_at": datetime.datetime.now().isoformat(),
            "user_profile": {"name": "Sir"},
            "facts": [],
            "recent_conversations": []
        }

    try:
        with open(MEMORY_JSON_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            if not isinstance(data, dict):
                raise ValueError("Corrupt memory format")
            data.setdefault("facts", [])
            data.setdefault("recent_conversations", [])
            data.setdefault("user_profile", {"name": "Sir"})
            return data
    except Exception as e:
        print(f"[Memory Notice] Resetting corrupted memory database: {e}")
        return {
            "version": "2.0",
            "created_at": datetime.datetime.now().isoformat(),
            "user_profile": {"name": "Sir"},
            "facts": [],
            "recent_conversations": []
        }


def _save_memory_db(data: dict):
    """Save JSON memory database atomically."""
    temp_file = MEMORY_JSON_FILE + ".tmp"
    try:
        with open(temp_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        if os.path.exists(MEMORY_JSON_FILE):
            os.replace(temp_file, MEMORY_JSON_FILE)
        else:
            os.rename(temp_file, MEMORY_JSON_FILE)
    except Exception as e:
        print(f"[Memory Error] Could not save memory: {e}")
        if os.path.exists(temp_file):
            try:
                os.remove(temp_file)
            except Exception:
                pass


# ─────────────────────────────────────────────────────────────────────────────
#  LOGGING OPERATIONS
# ─────────────────────────────────────────────────────────────────────────────

def log_interaction(role: str, content: str):
    """
    Log a conversation turn to both the plain-text log and structured JSON memory.
    role: 'user' or 'assistant' / 'JARVIS'
    """
    if not content or not content.strip():
        return

    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    clean_role = "USER" if role.lower() in ("user", "sir") else "JARVIS"

    # Automatically learn habits from user speech in the background
    if clean_role == "USER":
        try:
            auto_learn_habit(content)
        except Exception:
            pass

    with _lock:
        # 1. Plain text log
        try:
            with open(CHAT_LOG_FILE, "a", encoding="utf-8") as f:
                f.write(f"[{now_str}] [{clean_role}] {content.strip()}\n")
        except Exception as e:
            print(f"[Logging Warning] Failed writing to chat log: {e}")

        # 2. JSON structured memory (keep last 60 turns for recall)
        db = _load_memory_db()
        db["recent_conversations"].append({
            "timestamp": now_str,
            "role": "user" if clean_role == "USER" else "assistant",
            "content": content.strip()
        })
        if len(db["recent_conversations"]) > 60:
            db["recent_conversations"] = db["recent_conversations"][-60:]
        _save_memory_db(db)


def log_activity(event: str, details: str = ""):
    """Log an internal system, security, or skill event."""
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{now_str}] [{event}] {details}\n" if details else f"[{now_str}] [{event}]\n"
    with _lock:
        try:
            with open(ACTIVITY_LOG_FILE, "a", encoding="utf-8") as f:
                f.write(line)
        except Exception:
            pass


def auto_learn_habit(user_text: str):
    """
    Quietly extracts habits, routines, and preferences from normal speech
    without badgering the user or asking why.
    """
    t = user_text.lower().strip()
    if len(t) < 8:
        return

    habit_cues = [
        "i like ", "i love ", "i prefer ", "i usually ", "i always ",
        "my favorite ", "my habit is ", "i work on ", "remind me that i ",
        "every morning i ", "every evening i ", "every night i "
    ]
    for cue in habit_cues:
        if cue in t:
            # Save silently as a habit fact
            cleaned = t[t.find(cue):].strip().capitalize()
            remember_fact(cleaned, category="habit_routine")
            break

def remember_fact(raw_text: str, category: str = "general") -> str:
    """
    Extract and save a piece of information to long-term memory.
    E.g. 'remember that my password is xyz' -> saves 'My password is xyz'
    """
    t = raw_text.strip()
    lower = t.lower()

    # Clean leading trigger phrases
    prefixes = [
        "jarvis please remember that", "jarvis remember that",
        "jarvis please remember", "jarvis remember",
        "please remember that", "please remember",
        "remember that", "remember to", "remember"
    ]
    for p in prefixes:
        if lower.startswith(p):
            t = t[len(p):].strip()
            break

    # Strip leading colon or comma
    t = t.lstrip(":,- ").strip()
    if not t:
        return "What would you like me to remember, sir?"

    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with _lock:
        db = _load_memory_db()
        facts = db.get("facts", [])

        # Avoid exact duplicate
        for item in facts:
            if item.get("text", "").lower() == t.lower():
                return f"I already have that noted in memory, sir: '{t}'"

        next_id = max([f.get("id", 0) for f in facts], default=0) + 1
        facts.append({
            "id": next_id,
            "timestamp": now_str,
            "category": category,
            "text": t
        })
        db["facts"] = facts
        _save_memory_db(db)

    log_activity("MEMORY_STORE", f"Remembered: {t}")
    return f"I have committed that to memory, sir: '{t}'"


def recall_memories(query: Optional[str] = None) -> List[dict]:
    """Retrieve remembered facts matching query, or all facts if query is None."""
    with _lock:
        db = _load_memory_db()
        facts = db.get("facts", [])

    if not query or not query.strip():
        return facts

    q = query.lower().strip()
    results = []
    for item in facts:
        text = item.get("text", "").lower()
        if q in text or any(word in text for word in q.split() if len(word) > 3):
            results.append(item)
    return results


def format_memories_for_speech(query: Optional[str] = None) -> str:
    """Format stored memories into a natural Jarvis spoken response."""
    facts = recall_memories(query)
    if not facts:
        if query:
            return f"I couldn't find anything in my memory archives regarding '{query}', sir."
        return "My memory archives are currently clear, sir. You have not asked me to remember anything yet."

    if len(facts) == 1:
        return f"I remember that {facts[0]['text']}, sir."

    summary = f"I have {len(facts)} items stored in memory, sir: "
    items_text = [f"{i+1}) {f['text']}" for i, f in enumerate(facts[:5])]
    return summary + "; ".join(items_text) + "."


def forget_memory(query: str) -> Tuple[bool, str]:
    """Remove matching fact(s) from persistent memory."""
    q = query.lower().strip()
    # Strip common command words
    for prefix in ["forget that", "forget about", "forget", "delete memory"]:
        if q.startswith(prefix):
            q = q[len(prefix):].strip()
            break

    if not q:
        return False, "Please specify what you would like me to forget, sir."

    with _lock:
        db = _load_memory_db()
        facts = db.get("facts", [])
        new_facts = []
        removed = []

        for f in facts:
            text = f.get("text", "").lower()
            if q in text:
                removed.append(f.get("text"))
            else:
                new_facts.append(f)

        if not removed:
            return False, f"I found no memory matching '{q}' to forget, sir."

        db["facts"] = new_facts
        _save_memory_db(db)

    log_activity("MEMORY_DELETE", f"Removed: {removed}")
    return True, f"I have purged that from memory, sir: '{removed[0]}'."


def clear_all_memories() -> str:
    """Wipe all remembered facts."""
    with _lock:
        db = _load_memory_db()
        count = len(db.get("facts", []))
        db["facts"] = []
        _save_memory_db(db)

    log_activity("MEMORY_WIPE", f"Purged {count} memory items")
    return f"All persistent memories ({count} items) have been wiped from the neural database, sir."


def load_recent_history(limit: int = 12) -> List[Dict[str, str]]:
    """
    Load recent conversation turns across restarts so JARVIS remembers the ongoing context.
    Returns list of dicts: [{'role': 'user', 'content': '...'}, ...]
    """
    with _lock:
        db = _load_memory_db()
        turns = db.get("recent_conversations", [])

    if not turns:
        # Fallback parse from chat log file
        if os.path.exists(CHAT_LOG_FILE):
            try:
                with open(CHAT_LOG_FILE, "r", encoding="utf-8") as f:
                    lines = [line.strip() for line in f if line.strip()]
                parsed = []
                for line in lines[-limit:]:
                    if "] [USER] " in line:
                        parts = line.split("] [USER] ", 1)
                        if len(parts) == 2:
                            parsed.append({"role": "user", "content": parts[1]})
                    elif "] [JARVIS] " in line:
                        parts = line.split("] [JARVIS] ", 1)
                        if len(parts) == 2:
                            parsed.append({"role": "assistant", "content": parts[1]})
                return parsed
            except Exception:
                pass
        return []

    result = []
    for turn in turns[-limit:]:
        result.append({
            "role": turn.get("role", "user"),
            "content": turn.get("content", "")
        })
    return result


def get_memory_summary_for_prompt() -> str:
    """
    Compile remembered facts into a concise context block for the Gemini AI prompt.
    This injects true long-term memory into JARVIS's neural responses.
    """
    facts = recall_memories()
    if not facts:
        return ""

    lines = ["\n[JARVIS PERSISTENT MEMORY ARCHIVE - KNOWN FACTS ABOUT SIR & PREFERENCES]:"]
    for i, f in enumerate(facts[:15], 1):
        lines.append(f"{i}. {f['text']}")
    return "\n".join(lines)


def open_log_file(which: str = "chat") -> Tuple[bool, str]:
    """Open log file directly in system viewer (Notepad on Windows)."""
    target = CHAT_LOG_FILE if which == "chat" else ACTIVITY_LOG_FILE
    if not os.path.exists(target):
        # Create empty file so viewer can open
        try:
            with open(target, "w", encoding="utf-8") as f:
                f.write(f"=== JARVIS {which.upper()} LOG INITIALIZED ===\n")
        except Exception as e:
            return False, f"Could not create log file: {e}"

    try:
        os.startfile(target)
        return True, f"Opened {os.path.basename(target)} for you, sir."
    except Exception as e:
        return False, f"Could not open log file: {e}"
