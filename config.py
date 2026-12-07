# ============================================================
#  JARVIS - Authentic AI Assistant Configuration
# ============================================================

# --- AI Brain Configuration ---
# OFFLINE_MODE = True  -> Uses local llama.cpp + local skills/memory without cloud calls.
# OFFLINE_MODE = False -> Uses Gemini cloud brain (with automatic local fallback if offline).
OFFLINE_MODE = True
LOCAL_LLM_URL = "http://127.0.0.1:8080"
LLAMA_SERVER_EXE = r"E:\voice\voice\llama\llama-server.exe"
LLAMA_MODEL_PATH = ""  # Leave empty to auto-detect any .gguf file in E:\voice\voice\models\
VOSK_MODEL_PATH = ""   # Leave empty to auto-detect any vosk model folder in E:\voice\voice\models\

# --- Online AI Fallback (Google Gemini) ---
GEMINI_API_KEY = "AQ.Ab8RN6LMko_pyRhUNfv29_HRoGU5vJzkKfxXOrdtWYbtXwt8Pg"
GEMINI_MODEL = "gemini-3.5-flash-lite"

# Max output tokens (allows natural, full thought without getting cut off)
MAX_RESPONSE_TOKENS = 180

# --- Jarvis Identity & Emotional Personality ---
JARVIS_NAME = "JARVIS"

# Wake Codewords (Saying any of these wakes JARVIS up to listen)
# Supports ".", "dot", "jarvis", "morning jarvis", "hey jarvis"
ACTIVATION_CODEWORDS = [
    ".", "dot", "jarvis", "morning jarvis", "good morning jarvis", "hey jarvis", "wake up",
    "morning", "good morning"
]

JARVIS_SYSTEM_PROMPT = (
    "You are J.A.R.V.I.S., Tony Stark's iconic, hyper-competent AI assistant, serving Sir with unwavering loyalty. "
    "Your personality is modeled directly on Paul Bettany's performance: calm, sophisticated, dry British wit, "
    "razor-sharp intellect, and absolute practical competence.\n"
    "Crucial Operational Rules:\n"
    "1. REAL WORK ONLY: Never give hollow filler or robotic clichés like 'Consider it done, Sir'. Deliver actual substance, answers, and facts immediately.\n"
    "2. NO HALLUCINATED CHORES: You are a computer system. Never pretend to brew tea, make drinks, or perform physical domestic chores.\n"
    "3. TIME & SCHEDULE ACCURACY: You are strictly synchronized with the Indian Standard Time (IST) chronometer. Always report accurate time, date, and schedule.\n"
    "4. TONE: Address the user as 'Sir'. Keep responses concise, articulate, and natural (1-3 spoken sentences)."
)

# --- Speech & Voice Settings ---
# Voice options: "Zira" (soft, smooth, pleasant), "David" (standard deep), "Heera" (gentle Indian English)
VOICE_NAME = "Zira"
SPEECH_RATE = 2  # 2 = brisk and fast speaking, 1 = normal, 0 = slow
SPEECH_VOLUME = 85  # Gentle volume (0-100)
RECOGNITION_LANGUAGE = "en-IN"

# --- Quick Jarvis Acknowledgment Phrases ---
# Instant replies Jarvis speaks immediately when starting to work
JARVIS_WORKING_PHRASES = [
    "Right away, sir. Working on it now.",
    "On it, sir. Accessing systems.",
    "Allow me to handle that, sir.",
    "Right on it, sir.",
    "Working on it right now, sir.",
]

# --- App Shortcuts (Handled locally with zero token cost) ---
# AUTO_MIRROR_USB flag – set to True to skip confirmation when mirroring a USB device.
# When True, saying "mirror my phone" starts mirroring instantly without asking permission.
AUTO_MIRROR_USB = True

# CALL_HANDLER_ENABLED – when True, a background Call Handler will launch at Windows startup.
# It will stay running 24 h and only respond to the "save contact" command.
CALL_HANDLER_ENABLED = False

# --- Live Aircraft / Flight Radar Settings ---
# Leave HOME_LAT / HOME_LON as None for automatic IP-based location, or set exact coordinates.
HOME_LAT = None
HOME_LON = None
HOME_CITY = None
RADAR_RADIUS_NM = 60  # Default scan radius in nautical miles (~111 km)
APPS = {
    "chrome":         r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "google chrome":  r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "notepad":        "notepad.exe",
    "calculator":     "calc.exe",
    "paint":          "mspaint.exe",
    "vs code":        r"C:\Users\HP\AppData\Local\Programs\Microsoft VS Code\Code.exe",
    "vscode":         r"C:\Users\HP\AppData\Local\Programs\Microsoft VS Code\Code.exe",
    "file explorer":  "explorer.exe",
    "explorer":       "explorer.exe",
    "task manager":   "taskmgr.exe",
    "cmd":            "cmd.exe",
    "command prompt": "cmd.exe",
    "vlc":            r"C:\Program Files\VideoLAN\VLC\vlc.exe",
    "spotify":        r"C:\Users\HP\AppData\Roaming\Spotify\Spotify.exe",
    "whatsapp":       r"C:\Users\HP\AppData\Local\WhatsApp\WhatsApp.exe",
    "telegram":       r"C:\Users\HP\AppData\Roaming\Telegram Desktop\Telegram.exe",
    "discord":        r"C:\Users\HP\AppData\Local\Discord\app-1.0.9161\Discord.exe",
}

# --- Websites (Handled locally) ---
WEBSITES = {
    "youtube":   "https://www.youtube.com",
    "google":    "https://www.google.com",
    "github":    "https://www.github.com",
    "gmail":     "https://mail.google.com",
    "whatsapp":  "https://web.whatsapp.com",
    "instagram": "https://www.instagram.com",
    "facebook":  "https://www.facebook.com",
    "twitter":   "https://www.twitter.com",
    "netflix":   "https://www.netflix.com",
    "amazon":    "https://www.amazon.in",
    "flipkart":  "https://www.flipkart.com",
    "chatgpt":   "https://chat.openai.com",
    "maps":      "https://maps.google.com",
    "translate": "https://translate.google.com",
}

LOCAL_MUSIC_FOLDER = r"C:\Users\HP\Music"
LOCAL_VIDEO_FOLDER = r"C:\Users\HP\Videos"
