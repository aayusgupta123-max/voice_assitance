"""
J.A.R.V.I.S. — Neural Human Brain Desktop Application
- Instant Mute: stops recording immediately without lag or unwanted actions
- Single Voice Channel: prevents any doubled / overlapping sound
- Crystal-Clear 3D Anatomical Human Brain Visualizer
- Clean Desktop Experience: no extra CMD console
"""

import sys
import os
import time
import queue
import threading
import tkinter as tk
from tkinter import ttk

# Add project root to path
sys.path.insert(0, os.path.dirname(__file__))

from brain_visualizer import NeuralBrainCanvas
from voice_engine import speak, listen
from skills import route_command
from brain import ask_ai, get_gemini_key
from config import JARVIS_NAME
from memory_manager import log_interaction, load_recent_history, recall_memories, open_log_file
from security_vault import get_vault_status
from stock_agent import get_stock_data, get_market_overview, get_stock_report
from flight_radar import scan_overhead_planes
from emergency_radio import refresh_emergency_cache


class JarvisApp:
    def __init__(self, root):
        self.root = root
        self.root.title(f"{JARVIS_NAME.upper()} — Neural Human Brain Interface")
        self.root.geometry("1060x680")
        self.root.minsize(920, 580)
        self.root.configure(bg="#070a13")

        self.msg_queue = queue.Queue()
        self.conversation_history = load_recent_history(16)
        self.is_listening = True
        self.is_processing = False
        self.command_lock = threading.Lock()
        self.worker_thread = None

        self._build_ui()
        self._start_voice_thread()
        self._start_market_ticker_thread()
        self._start_radar_logger_thread()
        self._start_emergency_cache_thread()
        self._check_queue()

    def _build_ui(self):
        # ─── Top Telemetry Banner ──────────────────────────────────────────────
        top_bar = tk.Frame(self.root, bg="#0b101e", height=38)
        top_bar.pack(side=tk.TOP, fill=tk.X)

        title_lbl = tk.Label(
            top_bar,
            text=f"⚡ {JARVIS_NAME.upper()} // NEURAL CORE INTERFACE",
            font=("Segoe UI", 11, "bold"),
            fg="#00f0ff",
            bg="#0b101e"
        )
        title_lbl.pack(side=tk.LEFT, padx=18, pady=8)

        self.telemetry_lbl = tk.Label(
            top_bar,
            text="SYNAPSE: 284 | ENGINE: GEMINI 3.5 | VAULT: AES-256 | MEMORY: PERSISTENT",
            font=("Segoe UI", 9),
            fg="#64748b",
            bg="#0b101e"
        )
        self.telemetry_lbl.pack(side=tk.RIGHT, padx=18, pady=8)

        # ─── Live Financial Market Ticker Banner ──────────────────────────────
        ticker_bar = tk.Frame(self.root, bg="#050811", height=28, bd=1, relief=tk.SOLID)
        ticker_bar.pack(side=tk.TOP, fill=tk.X)

        tk.Label(
            ticker_bar,
            text="📈 LIVE MARKET:",
            font=("Segoe UI", 8, "bold"),
            fg="#ffb703",
            bg="#050811"
        ).pack(side=tk.LEFT, padx=(16, 8), pady=4)

        self.ticker_container = tk.Frame(ticker_bar, bg="#050811")
        self.ticker_container.pack(side=tk.LEFT, fill=tk.X, expand=True, pady=4)

        # Placeholders for live quotes
        self.ticker_items = {}
        for sym_label in ["NIFTY 50", "SENSEX", "RELIANCE", "GOLD", "BITCOIN", "APPLE"]:
            lbl = tk.Label(
                self.ticker_container,
                text=f"{sym_label}: ...",
                font=("Consolas", 8),
                fg="#94a3b8",
                bg="#050811"
            )
            lbl.pack(side=tk.LEFT, padx=10)
            self.ticker_items[sym_label] = lbl

        # ─── Main Container ────────────────────────────────────────────────────
        main_container = tk.Frame(self.root, bg="#070a13")
        main_container.pack(fill=tk.BOTH, expand=True, padx=14, pady=12)

        # ─── LEFT: 3D Anatomical Human Brain ───────────────────────────────────
        left_frame = tk.Frame(main_container, bg="#090e1c", bd=1, relief=tk.SOLID)
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 10))

        brain_header = tk.Frame(left_frame, bg="#090e1c")
        brain_header.pack(fill=tk.X, padx=16, pady=(12, 4))

        tk.Label(
            brain_header,
            text="🧠 ANATOMICAL HUMAN BRAIN (3D CORTEX)",
            font=("Segoe UI", 10, "bold"),
            fg="#38bdf8",
            bg="#090e1c"
        ).pack(side=tk.LEFT)

        self.state_indicator = tk.Label(
            brain_header,
            text="● LISTENING",
            font=("Segoe UI", 9, "bold"),
            fg="#00f0ff",
            bg="#090e1c"
        )
        self.state_indicator.pack(side=tk.RIGHT)

        # The 3D Brain Canvas
        self.brain_canvas = NeuralBrainCanvas(left_frame, width=480, height=440)
        self.brain_canvas.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)

        # Brain Bottom Control / Mic Toggle
        bot_controls = tk.Frame(left_frame, bg="#090e1c")
        bot_controls.pack(fill=tk.X, padx=16, pady=(4, 14))

        self.mic_btn = tk.Button(
            bot_controls,
            text="🎙️ MUTE MIC",
            font=("Segoe UI", 9, "bold"),
            bg="#0f172a",
            fg="#00f0ff",
            activebackground="#00f0ff",
            activeforeground="#070a13",
            relief=tk.FLAT,
            bd=0,
            padx=16,
            pady=6,
            command=self._toggle_mic,
            cursor="hand2"
        )
        self.mic_btn.pack(side=tk.LEFT)

        self.status_detail = tk.Label(
            bot_controls,
            text="Voice recognition active (Speak freely)",
            font=("Segoe UI", 8),
            fg="#94a3b8",
            bg="#090e1c"
        )
        self.status_detail.pack(side=tk.RIGHT, pady=6)

        # ─── RIGHT: Command Terminal & Chat ────────────────────────────────────
        right_frame = tk.Frame(main_container, bg="#090e1c", bd=1, relief=tk.SOLID, width=460)
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=False, padx=(0, 0))
        right_frame.pack_propagate(False)

        # Chat Log Header
        chat_header = tk.Frame(right_frame, bg="#090e1c")
        chat_header.pack(fill=tk.X, padx=14, pady=(12, 6))

        tk.Label(
            chat_header,
            text="💬 NEURAL COMMUNICATIONS LOG",
            font=("Segoe UI", 10, "bold"),
            fg="#38bdf8",
            bg="#090e1c"
        ).pack(side=tk.LEFT)

        clear_btn = tk.Button(
            chat_header,
            text="Clear",
            font=("Segoe UI", 8),
            fg="#64748b",
            bg="#090e1c",
            activebackground="#090e1c",
            activeforeground="#00f0ff",
            bd=0,
            relief=tk.FLAT,
            command=self._clear_chat,
            cursor="hand2"
        )
        clear_btn.pack(side=tk.RIGHT)

        # Quick Action Shortcuts Bar
        quick_frame = tk.Frame(right_frame, bg="#090e1c")
        quick_frame.pack(fill=tk.X, padx=12, pady=(0, 8))

        actions = [
            ("📈 Market", "share market report"),
            ("✈️ Planes", "how many planes are flying over me"),
            ("📻 Radio", "emergency radio mode"),
            ("⚡ Reliance", "stock price of reliance"),
            ("🏭 Tata Steel", "stock price of tata steel"),
            ("📺 Mirror", "start screen mirroring"),
            ("👁️ Vision", "what is on my screen"),
            ("🧠 Memory", "what do you remember"),
        ]
        for label, cmd in actions:
            btn = tk.Button(
                quick_frame,
                text=label,
                font=("Segoe UI", 8),
                bg="#111c33",
                fg="#7dd3fc",
                activebackground="#00f0ff",
                activeforeground="#070a13",
                bd=0,
                padx=8,
                pady=3,
                relief=tk.FLAT,
                cursor="hand2",
                command=lambda c=cmd: self._send_text_command(c)
            )
            btn.pack(side=tk.LEFT, padx=3)

        # Chat Log Text Area
        chat_box_frame = tk.Frame(right_frame, bg="#070a13")
        chat_box_frame.pack(fill=tk.BOTH, expand=True, padx=12, pady=4)

        self.chat_display = tk.Text(
            chat_box_frame,
            bg="#070a13",
            fg="#e2e8f0",
            font=("Consolas", 10),
            wrap=tk.WORD,
            bd=0,
            padx=10,
            pady=10,
            insertbackground="#00f0ff"
        )
        self.chat_display.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        scrollbar = tk.Scrollbar(chat_box_frame, command=self.chat_display.yview, bg="#0b101e")
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.chat_display.config(yscrollcommand=scrollbar.set)

        # Text Tag Styling
        self.chat_display.tag_config("user", foreground="#00f0ff", font=("Segoe UI", 10, "bold"))
        self.chat_display.tag_config("jarvis", foreground="#f8fafc", font=("Segoe UI", 10))
        self.chat_display.tag_config("system", foreground="#64748b", font=("Segoe UI", 8, "italic"))

        # Welcome message
        self._append_chat(JARVIS_NAME.upper(), f"Good day, sir. {JARVIS_NAME.upper()} neural interface is fully loaded and online. All systems are at your command.")

        # Text Input Bar
        input_frame = tk.Frame(right_frame, bg="#090e1c")
        input_frame.pack(fill=tk.X, padx=12, pady=(8, 12))

        self.input_entry = tk.Entry(
            input_frame,
            bg="#070a13",
            fg="#f8fafc",
            font=("Segoe UI", 10),
            bd=1,
            relief=tk.SOLID,
            insertbackground="#00f0ff"
        )
        self.input_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=6, padx=(0, 6))
        self.input_entry.bind("<Return>", lambda e: self._on_text_submit())

        send_btn = tk.Button(
            input_frame,
            text="SEND ⚡",
            font=("Segoe UI", 9, "bold"),
            bg="#00f0ff",
            fg="#070a13",
            activebackground="#38bdf8",
            activeforeground="#070a13",
            bd=0,
            padx=14,
            pady=6,
            relief=tk.FLAT,
            cursor="hand2",
            command=self._on_text_submit
        )
        send_btn.pack(side=tk.RIGHT)

    def _append_chat(self, sender, text):
        """Append message bubble to chat."""
        self.chat_display.config(state=tk.NORMAL)
        t_str = time.strftime("%H:%M")

        if sender == "YOU":
            self.chat_display.insert(tk.END, f"\n[{t_str}] SIR: ", "user")
            self.chat_display.insert(tk.END, f"{text}\n", "user")
        elif sender == JARVIS_NAME.upper() or sender == "JARVIS":
            self.chat_display.insert(tk.END, f"[{t_str}] {JARVIS_NAME.upper()}: ", "system")
            self.chat_display.insert(tk.END, f"{text}\n\n", "jarvis")
        else:
            self.chat_display.insert(tk.END, f"[{t_str}] {text}\n", "system")

        self.chat_display.see(tk.END)
        self.chat_display.config(state=tk.DISABLED)

    def _clear_chat(self):
        self.chat_display.config(state=tk.NORMAL)
        self.chat_display.delete("1.0", tk.END)
        self.chat_display.config(state=tk.DISABLED)

    def _toggle_mic(self):
        """Instantly toggle microphone listening."""
        self.is_listening = not self.is_listening
        if self.is_listening:
            self.mic_btn.config(text="🎙️ MUTE MIC", fg="#00f0ff")
            self.status_detail.config(text="Voice recognition active")
            self.brain_canvas.set_state("LISTENING")
            self.state_indicator.config(text="● LISTENING", fg="#00f0ff")
        else:
            self.mic_btn.config(text="🔇 UNMUTE", fg="#ef4444")
            self.status_detail.config(text="Microphone muted (Typing only)")
            self.brain_canvas.set_state("MUTED")
            self.state_indicator.config(text="● MUTED", fg="#ef4444")

    def _on_text_submit(self):
        text = self.input_entry.get().strip()
        if not text:
            return
        self.input_entry.delete(0, tk.END)
        self._send_text_command(text)

    def _send_text_command(self, text):
        """Process command entered via text input."""
        self._append_chat("YOU", text)
        threading.Thread(target=self._execute_command, args=(text,), daemon=True).start()

    def _execute_command(self, text):
        """Execute command safely without double sound."""
        with self.command_lock:
            self.is_processing = True

            t_lower = text.lower().strip()

            # Handle work triggers - extract and execute the real task
            work_triggers = [
                "start working on it", "start working", "work on it", "get to work",
                "ok start working", "okay start working", "do it"
            ]
            if any(w in t_lower for w in work_triggers):
                cleaned_cmd = text
                for w in work_triggers:
                    idx = cleaned_cmd.lower().find(w)
                    if idx != -1:
                        cleaned_cmd = (cleaned_cmd[:idx] + cleaned_cmd[idx + len(w):]).strip()
                cleaned_cmd = cleaned_cmd.lstrip(",. ").rstrip(",. ")
                if cleaned_cmd and len(cleaned_cmd) > 2:
                    text = cleaned_cmd
                    t_lower = text.lower().strip()
                else:
                    response = "Standing by with full systems engaged, Sir. Tell me what to execute."
                    self.msg_queue.put(("CHAT", (JARVIS_NAME.upper(), response)))
                    self.msg_queue.put(("STATE", "SPEAKING"))
                    speak(response)
                    self.msg_queue.put(("STATE", "LISTENING" if self.is_listening else "MUTED"))
                    self.is_processing = False
                    return

            # 1. Local PC Skills
            handled, response = route_command(text)

            # 2. AI Brain
            if not handled:
                self.msg_queue.put(("STATE", "THINKING"))
                response = ask_ai(text, self.conversation_history)
                self.conversation_history.append({"role": "user", "content": text})
                self.conversation_history.append({"role": "assistant", "content": response})

            # 3. Output Response (Single Voice)
            if response:
                log_interaction("user", text)
                log_interaction("assistant", response)
                self.msg_queue.put(("CHAT", (JARVIS_NAME.upper(), response)))
                self.msg_queue.put(("STATE", "SPEAKING"))
                speak(response)

            self.msg_queue.put(("STATE", "LISTENING" if self.is_listening else "MUTED"))
            self.is_processing = False

    def _start_voice_thread(self):
        """Microphone listener with instant cancellation."""
        def voice_loop():
            while True:
                if not self.is_listening or self.is_processing:
                    time.sleep(0.3)
                    continue

                try:
                    # Pass cancellation callback to abort immediately when muted
                    text = listen(timeout=5, phrase_limit=12, is_active_fn=lambda: self.is_listening)

                    # Strict check: if muted while listening, discard text completely!
                    if not self.is_listening:
                        continue

                    if text and text.strip():
                        self.msg_queue.put(("CHAT", ("YOU", text)))
                        self._execute_command(text)
                except Exception:
                    time.sleep(0.5)

        self.worker_thread = threading.Thread(target=voice_loop, daemon=True)
        self.worker_thread.start()

    def _start_market_ticker_thread(self):
        """Periodically refresh stock market indices and popular stocks."""
        ticker_targets = [
            ("NIFTY 50", "^NSEI"),
            ("SENSEX", "^BSESN"),
            ("RELIANCE", "RELIANCE.NS"),
            ("GOLD", "GC=F"),
            ("BITCOIN", "BTC-INR"),
            ("APPLE", "AAPL"),
        ]

        def ticker_loop():
            # Initial slight pause so UI renders cleanly
            time.sleep(2)
            while True:
                for label, sym in ticker_targets:
                    try:
                        data = get_stock_data(sym)
                        if data and data.get("current_price"):
                            p = data["current_price"]
                            pct = data["pct_change"]
                            is_up = data["is_up"]
                            curr = data["currency_symbol"]

                            arrow = "▲" if is_up else "▼"
                            sign = "+" if is_up else ""
                            color = "#22c55e" if is_up else "#ef4444"  # Neon green or crimson red
                            display_str = f"{label}: {curr}{p:,.1f} ({sign}{pct:.1f}% {arrow})"

                            self.msg_queue.put(("TICKER", (label, display_str, color)))
                    except Exception:
                        pass
                    time.sleep(1.2)  # brief pause between queries

                # Sleep 45 seconds before the next market refresh cycle
                time.sleep(45)

        ticker_thread = threading.Thread(target=ticker_loop, daemon=True)
        ticker_thread.start()

    def _start_radar_logger_thread(self):
        """Quietly log overhead aircraft passes every 3 minutes for frequency tracking."""
        def radar_loop():
            time.sleep(8)
            while True:
                try:
                    scan_overhead_planes()
                except Exception:
                    pass
                time.sleep(180)

        threading.Thread(target=radar_loop, daemon=True).start()

    def _start_emergency_cache_thread(self):
        """Sync India & Defence news to offline cache every 30 minutes for blackouts."""
        def cache_loop():
            time.sleep(5)
            while True:
                try:
                    refresh_emergency_cache()
                except Exception:
                    pass
                time.sleep(1800)

        threading.Thread(target=cache_loop, daemon=True).start()

    def _check_queue(self):
        """Thread-safe UI updates."""
        try:
            while not self.msg_queue.empty():
                kind, data = self.msg_queue.get_nowait()
                if kind == "STATE":
                    self.brain_canvas.set_state(data)
                    color_map = {
                        "LISTENING": "#00f0ff",
                        "THINKING": "#ffb703",
                        "SPEAKING": "#c084fc",
                        "IDLE": "#38bdf8",
                        "MUTED": "#ef4444"
                    }
                    self.state_indicator.config(
                        text=f"● {data}",
                        fg=color_map.get(data, "#00f0ff")
                    )
                elif kind == "CHAT":
                    sender, msg = data
                    self._append_chat(sender, msg)
                elif kind == "TICKER":
                    label, text, color = data
                    if label in self.ticker_items:
                        self.ticker_items[label].config(text=text, fg=color)
        except Exception:
            pass

        self.root.after(80, self._check_queue)


def main():
    root = tk.Tk()
    app = JarvisApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
