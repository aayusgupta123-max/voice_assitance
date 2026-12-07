# 🤖 jarvis — Fast Personal AI Voice Assistant

A fast, witty, and 100% free AI assistant inspired by Iron Man's JARVIS. Designed to run smoothly on Windows without heavy background loads, subscription fees, or expensive local hardware requirements.

---

## ⚡ What We Did Till Now

### 1. Hardware Feasibility & Architecture Choice
- **PC Specs Analyzed**: Intel Core i3-6006U (2 cores / 4 threads), 4 GB RAM, integrated graphics.
- **Decision**: Running heavy local LLMs via Ollama would severely bottleneck a 4 GB RAM PC. We chose an ultra-lightweight cloud API architecture (**Google Gemini 100% Free tier**) paired with local Windows automation to ensure instant execution and 0 GB RAM overhead.

### 2. Dependency & Audio Setup
- Eliminated dependencies on heavy C++ compilers (bypassed `pyaudio` compilation issues) by utilizing pre-built `sounddevice`.
- Used Windows native SAPI voice engine (`SAPI.SpVoice`) for text-to-speech so no extra TTS models need to be downloaded or run in memory.

### 3. Built Full Modular Assistant Codebase
- **`config.py`**: Central configuration for API keys, speech rates, shortcuts, and personality.
- **`skills.py`**: Direct system automation (opening Chrome, VS Code, Notepad, media folders, controlling volume, shutdown/restart, taking screenshots, and playing YouTube videos) — **all running locally with zero API token consumption**.
- **`brain.py`**: AI module connected to Google Gemini. Features automatic model fallback (`gemini-3.5-flash-lite`), token truncation, and offline safety replies.
- **`voice_engine.py`**: High-performance microphone listener with fast silence cutoff and accelerated voice output.
- **`jarvis.py`**: Core loop orchestrating listening, routing commands to skills, querying the AI brain, and speaking responses.
- **`START_JARVIS.bat`**: One-click Windows desktop launcher.
- **`api_key.txt`**: Easy, quote-free key storage.

### 4. Solved API & Startup Issues
- **100% Free AI**: Switched away from Groq's prepaid model to Google Gemini API (no credit card required, free daily quota).you can also add the local llm in that you want .
- **Fixed Syntax & Encoding Errors**: Resolved empty assignment syntax crashes and Windows CP1252 character map issues.
- **API Key Verification**: Tested and validated your Gemini API key (`AQ.Ab8RN6...`) against live endpoints.
- **Upgraded Model**: Configured `gemini-3.5-flash-lite`, the newest and fastest low-latency model.

### 5. Genuine J.A.R.V.I.S. Upgrade (Voice, Emotion & Listening)
- **Sensitive Natural Listening**: Lowered RMS silence cutoff threshold to `0.007` and extended pause window to `1.1s` (with up to `14s` total phrase length). You can now speak naturally at your own pace without being cut off mid-thought.
- **Authentic Voice Profile**: Switched to Microsoft David with a calibrated cadence (`Rate = 1`), giving a calm, sophisticated, British-butler AI presence.
- **Emotional AI Persona**: Infused Tony Stark's JARVIS character into Gemini: respectful, addressing you as "Sir", loyal, witty, emotionally warm, and never refusing a command.
- **Instant Vocal Trigger ("Start working on it")**: When you say *"Ok start working on it"* or *"Jarvis, work on this"*, Jarvis instantly speaks:
  > *"Right away, sir. Working on it now."*
  before accessing systems and thinking.

---

### 6. Holographic Human Neural Brain GUI Desktop App
- **High-Definition Anatomical Brain**: Distinct Left & Right Hemispheres with visible longitudinal fissure, structured gyri cortical folds, and color-coded functional lobes (Frontal in Cyan, Temporal in Teal, Occipital in Indigo, Parietal in Azure, Cerebellum in Violet, Brainstem in Amber).
- **Instant Mute Cancellation**: Muting the mic now instantly aborts recording mid-stream so it never interrupts or executes unwanted commands when muted.
- **Single Voice Channel**: Added a global voice lock to prevent overlapping or doubled speech synthesis.
- **No Extra CMD Console Window**: Launches seamlessly via `pythonw` directly into the app window.
- **Interactive 3D Mouse Controls**: Click & drag to rotate 360°, scroll wheel to zoom.
- **Dual Voice + Keyboard Inputs**: Talk directly to the microphone or type commands with Enter.
- **Instant Shortcuts**: One-click pills for YouTube, Chrome, Screenshots, Volume, and Jokes.

---

## 🚀 How to Run

### 🌟 Desktop App (Clean, No CMD Window)
Double-click **`START_APP.bat`** (or **`START_APP.vbs`**) in `E:\voice`.

### 💻 Console Mode
Double-click **`START_JARVIS.bat`** or run:
```powershell
python jarvis.py
```

---

## 🎙️ Spoken Commands Reference

| What You Say | Action Performed | Uses API Tokens? |
| :--- | :--- | :--- |
| **"Open Chrome"** / **"Open Notepad"** | Launches the selected application | ❌ No (Local) |
| **"Play [song name] on YouTube"** | Searches and opens YouTube video | ❌ No (Local) |
| **"Volume up"** / **"Volume down"** / **"Mute"** | Adjusts Windows system volume | ❌ No (Local) |
| **"Take a screenshot"** | Saves screenshot directly to Desktop | ❌ No (Local) |
| **"What time is it?"** / **"What's the date?"** | Tells current local time/date | ❌ No (Local) |
| **"Search [topic]"** | Opens Google search for the query | ❌ No (Local) |
| **"Shutdown"** / **"Restart"** / **"Lock PC"** | Controls Windows power state | ❌ No (Local) |
| **"Tell me a joke"** / **"Who are you?"** | Gemini answers with snappy humor | ✅ Yes (Minimal: <30 tokens) |
| **"Stop car"** / **"Exit car"** | Shuts down the assistant | ❌ No (Local) |

---

## ⚙️ Customization

- To adjust speaking speed: Change `SPEECH_RATE` in [`config.py`](config.py) (`0` = default, `3` = fast, `4` = very fast).
- To add apps: Add your `.exe` file path to the `APPS` dictionary in [`config.py`](config.py).
- To add websites: Add entries to `WEBSITES` in [`config.py`](config.py).

