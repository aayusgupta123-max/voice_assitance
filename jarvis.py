"""
JARVIS - Authentic AI Assistant Loop
Real JARVIS experience:
- Immediate vocal acknowledgment ("Right away, sir. Working on it now.")
- High emotional presence, witty charm, and loyalty
- Sensitive listening that never cuts you off mid-thought
"""

import sys
import os
import time
import random

# Add project dir to path
sys.path.insert(0, os.path.dirname(__file__))

from voice_engine import speak, listen
from skills import route_command
from brain import ask_ai, get_gemini_key
from config import JARVIS_NAME, JARVIS_WORKING_PHRASES, ACTIVATION_CODEWORDS
from memory_manager import log_interaction, log_activity, load_recent_history, recall_memories
from security_vault import get_vault_status
from health_monitor import start_health_server


# ─── State ─────────────────────────────────────────────────────────────────────

# Load persistent conversation memory from previous sessions
conversation_history = load_recent_history(16)
is_listening = True
is_running = True
is_active_session = True  # Responds immediately once active; codeword brings it to attention

EXIT_PHRASES = [
    "stop jarvis", "exit jarvis", "goodbye jarvis", "quit jarvis",
    "shut down jarvis", "bye jarvis", "turn off jarvis", "switch off jarvis",
    "switch off", "turn off", "shutdown", "exit", "quit", "goodbye", "close jarvis"
]
PAUSE_PHRASES = [
    "sleep mode", "go to sleep mode", "go to sleep", "sleep", "go sleep",
    "stop listening", "pause", "be quiet", "stand down", "take a break"
]
RESUME_PHRASES = [
    "wake up", "start listening", "jarvis wake up", "resume", "wake up jarvis",
    "morning jarvis", "dot", "."
]

# Triggers for "morning jarvis" & proactive start
MORNING_TRIGGERS = ["morning jarvis", "good morning jarvis", "morning", "good morning"]

# Triggers for "start working on it"
WORK_TRIGGERS = [
    "start working on it", "start working", "work on it", "get to work",
    "ok start working", "okay start working", "start working now",
    "start thinking", "let's work", "lets work", "begin work"
]


# ─── Core Logic ────────────────────────────────────────────────────────────────

def process_command(text: str) -> str:
    """Process a voice command with immediate acknowledgment and real Jarvis flair."""
    global conversation_history
    t = text.lower().strip()

    # Special Morning Jarvis Trigger
    if any(trigger in t for trigger in MORNING_TRIGGERS):
        import datetime
        hour = datetime.datetime.now().hour
        msg = "Good morning, Sir. I hope you slept well. All systems are initialized and standing by to execute your tasks without delay."
        log_interaction("user", text)
        log_interaction("assistant", msg)
        return msg

    # 1. Special Trigger: "ok start working on it"
    if any(trigger in t for trigger in WORK_TRIGGERS):
        speak("Right away, sir. Working on it now.")
        # If there is additional command attached after the trigger
        remaining = t
        for trig in WORK_TRIGGERS:
            remaining = remaining.replace(trig, "").strip()
        remaining = remaining.replace("ok", "").replace("okay", "").strip()

        if remaining and len(remaining) > 3:
            # Continue executing the remaining instruction
            handled, response = route_command(remaining)
            if not handled:
                response = ask_ai(remaining, conversation_history)
        else:
            response = "Systems engaged and ready, sir. What is our first objective?"

        log_interaction("user", text)
        log_interaction("assistant", response)
        return response

    # 2. Check local PC skills (apps, youtube, volume, screenshot, system, memory, encryption)
    handled, response = route_command(text)
    if handled:
        log_interaction("user", text)
        log_interaction("assistant", response)
        return response

    # 3. For queries sent to AI brain:
    # If it's a long question or request, give a brief Jarvis acknowledgment first
    if len(text.split()) > 5:
        quick_ack = random.choice([
            "Allow me to look into that, sir.",
            "Processing that now, sir.",
            "On it, sir.",
            "Right away, sir."
        ])
        print(f"[JARVIS Status] {quick_ack}")

    response = ask_ai(text, conversation_history)

    # Maintain conversation memory
    conversation_history.append({"role": "user", "content": text})
    conversation_history.append({"role": "assistant", "content": response})
    if len(conversation_history) > 16:
        conversation_history = conversation_history[-16:]

    log_interaction("user", text)
    log_interaction("assistant", response)
    return response


def jarvis_loop():
    """Main listening loop with codeword wake detection and full sentence attention."""
    global is_listening, is_running

    while is_running:
        if not is_listening:
            # When in sleep mode, listen specifically for resume/wake words without executing other commands
            try:
                wake_text = listen(timeout=5, phrase_limit=6)
                if wake_text:
                    w = wake_text.lower().strip()
                    if any(phrase in w for phrase in RESUME_PHRASES) or w in [c.lower() for c in ACTIVATION_CODEWORDS]:
                        is_listening = True
                        speak("All systems back online, sir. Standing by.")
            except Exception:
                pass
            time.sleep(0.3)
            continue

        try:
            # Extended phrase limit allows full sentence without cutting off
            text = listen(timeout=8, phrase_limit=35)
        except Exception as e:
            print(f"[Listening Notice] {e}")
            time.sleep(0.8)
            continue

        if not text:
            continue

        text_lower = text.lower().strip()

        # Check exit / switch-off commands first
        if any(phrase in text_lower for phrase in EXIT_PHRASES):
            speak("Powering down systems, sir. Always a privilege. Goodbye.")
            is_running = False
            break

        # Check pause / sleep commands
        if any(phrase in text_lower for phrase in PAUSE_PHRASES):
            is_listening = False
            speak("Entering sleep mode, sir. Say 'wake up' or your codeword whenever you need me.")
            continue

        # Check Morning Jarvis / Good Morning directly before any codeword stripping
        if any(trigger in text_lower for trigger in MORNING_TRIGGERS):
            response = process_command(text)
            if response:
                speak(response)
            continue

        # Check codeword triggers: e.g. "dot", ".", "jarvis"
        # If codeword is spoken alone, acknowledge and wake to attention
        if text_lower in [c.lower() for c in ACTIVATION_CODEWORDS] or text_lower in [".", "dot"]:
            speak("At your command, Sir. I am listening.")
            continue

        # If sentence starts with the codeword (e.g., "dot check system specs" or "jarvis open chrome")
        for code in ACTIVATION_CODEWORDS:
            if text_lower.startswith(code + " "):
                text = text[len(code):].strip()
                text_lower = text.lower().strip()
                break

        # Process and deliver response
        response = process_command(text)
        if response:
            speak(response)


# ─── Startup ───────────────────────────────────────────────────────────────────

def startup_check():
    """Display real Jarvis startup sequence."""
    print("=" * 65)
    print("  J.A.R.V.I.S. — Just A Rather Very Intelligent System")
    print("=" * 65)

    key = get_gemini_key()
    if key:
        print("[STATUS] Neural Core: Google Gemini Active (Free Tier)")
    else:
        print("[STATUS] Offline Core: System Automation Ready")

    vault = get_vault_status()
    print(f"[STATUS] Security Vault: Active ({vault.get('engine', 'AES-256')})")

    mem_count = len(recall_memories())
    print(f"[STATUS] Memory Engine: Persistent Logs Active ({mem_count} facts remembered)")
    print("[STATUS] Screen Engine: Live Mirroring & Multimodal Vision Ready")

    print("[STATUS] Audio Input: High-Sensitivity Mic Stream")
    print("[STATUS] Audio Output: Fast Jarvis Cadence (Speed Rate 2)")
    print("-" * 65)
    print("🎙️  JARVIS is listening. Speak comfortably at your natural pace.")
    print("👉  Try saying: 'Jarvis, start working on it'")
    print("👉  Screen Mirror: 'Start screen mirroring' or 'Show screen' or 'What is on my screen?'")
    print("👉  Memory: 'Jarvis, remember that ...' or 'What do you remember?'")
    print("👉  Security: 'Encrypt text [message]', 'Decrypt text [token]', 'Encrypt file [path]'")
    print("👉  Log file: 'Open log file' to view your complete conversation log")
    print("👉  PC Skills: 'Open Chrome', 'Play music on YouTube', 'Take screenshot'")
    print("=" * 65)

    health_ok, health_msg = start_health_server()
    print(f"[STATUS] Phone Health: {'Active' if health_ok else 'Offline'} ({health_msg})")


def main():
    startup_check()

    import datetime
    hour = datetime.datetime.now().hour
    if 5 <= hour < 12:
        greeting = "Good morning, sir."
    elif 12 <= hour < 17:
        greeting = "Good afternoon, sir."
    elif 17 <= hour < 21:
        greeting = "Good evening, sir."
    else:
        greeting = "Welcome back, sir."

    speak(f"{greeting} J.A.R.V.I.S. is online and all protocols are active. How may I be of service?")

    try:
        jarvis_loop()
    except KeyboardInterrupt:
        speak("Emergency override detected. Shutting down. Good day, sir.")
        print("\n[JARVIS suspended by user]")


if __name__ == "__main__":
    main()
