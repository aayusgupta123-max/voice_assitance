"""
JARVIS - Voice Engine (Enhanced Mute Control & Double-Sound Prevention)
- Instant Mute: stops recording immediately when muted
- Single Voice Guard: prevents overlapping / doubled sound
- Microsoft David with calm Jarvis cadence
"""

import io
import os
import json
import wave
import time
import subprocess
import threading
import numpy as np
import urllib.request
import urllib.parse

try:
    import vosk
    vosk.SetLogLevel(-1)
except ImportError:
    vosk = None

try:
    import config as _cfg
except ImportError:
    _cfg = None

_vosk_model = None
_vosk_lock = threading.Lock()

try:
    import win32com.client
except ImportError:
    win32com = None

try:
    import sounddevice as sd
except ImportError:
    sd = None

from config import SPEECH_RATE, RECOGNITION_LANGUAGE
try:
    from config import VOICE_NAME, SPEECH_VOLUME
except ImportError:
    VOICE_NAME = "Zira"
    SPEECH_VOLUME = 85

# ─── TTS — Direct In-Process SAPI (Soft, Natural Voice) ────────────────────────

_speak_lock = threading.Lock()
_is_speaking = False
_sapi_voice = None


def _get_sapi_voice():
    """Get or initialize in-process COM SAPI Voice with soft, pleasant tone."""
    global _sapi_voice
    if _sapi_voice is not None:
        return _sapi_voice
    try:
        import win32com.client
        import pythoncom
        pythoncom.CoInitialize()
        voice = win32com.client.Dispatch("SAPI.SpVoice")
        target_name = (VOICE_NAME or "zira").lower()
        for v in voice.GetVoices():
            if target_name in v.GetDescription().lower():
                voice.Voice = v
                break
        rate = int(SPEECH_RATE) if isinstance(SPEECH_RATE, (int, float)) else 1
        voice.Rate = rate
        voice.Volume = int(SPEECH_VOLUME)
        _sapi_voice = voice
        return _sapi_voice
    except Exception:
        return None


def is_currently_speaking() -> bool:
    global _is_speaking
    return _is_speaking


def speak(text: str):
    """Speak full text reliably with 0 window popups and a smooth, gentle voice."""
    global _is_speaking
    clean = text.replace("*", "").replace("#", "").replace('"', '""').replace("`", " ").strip()
    clean = " ".join(clean.split())
    if not clean:
        return

    rate = int(SPEECH_RATE) if isinstance(SPEECH_RATE, (int, float)) else 1
    vol = int(SPEECH_VOLUME) if isinstance(SPEECH_VOLUME, (int, float)) else 85
    voice_pref = (VOICE_NAME or "Zira")

    with _speak_lock:
        _is_speaking = True
        print(f"[JARVIS] {text}")
        try:
            # 1. Pure in-process python COM
            voice = _get_sapi_voice()
            if voice is not None:
                voice.Rate = rate
                voice.Volume = vol
                voice.Speak(clean.replace('""', ' '))
                return

            # 2. Native VBScript execution via wscript with soft voice selection
            import tempfile
            vbs_script = (
                f'Set v = CreateObject("SAPI.SpVoice")\n'
                f'For Each voice In v.GetVoices\n'
                f'    If InStr(LCase(voice.GetDescription), "{voice_pref.lower()}") > 0 Then\n'
                f'        Set v.Voice = voice\n'
                f'        Exit For\n'
                f'    End If\n'
                f'Next\n'
                f'v.Rate = {rate}\n'
                f'v.Volume = {vol}\n'
                f'v.Speak "{clean}"\n'
            )
            with tempfile.NamedTemporaryFile("w", suffix=".vbs", delete=False, encoding="utf-8") as f:
                f.write(vbs_script)
                temp_vbs_path = f.name

            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startupinfo.wShowWindow = 0  # SW_HIDE

            subprocess.run(
                ["wscript.exe", temp_vbs_path],
                startupinfo=startupinfo,
                creationflags=subprocess.CREATE_NO_WINDOW,
                timeout=45
            )

            try:
                import os
                if os.path.exists(temp_vbs_path):
                    os.remove(temp_vbs_path)
            except Exception:
                pass

        except Exception as e:
            print(f"[TTS Notice] {e}")
        finally:
            _is_speaking = False


# ─── STT — Responsive Listener with Instant Cancellation ───────────────────────

SAMPLE_RATE = 16000
CHANNELS    = 1


def _record_until_silence(max_seconds: int = 35, silence_thresh: float = 0.0035,
                           silence_duration: float = 2.8,
                           is_active_fn=None) -> np.ndarray | None:
    """
    Record audio with generous silence padding so full sentences are never cut off mid-thought.
    - Low threshold (0.0035) to capture soft spoken words.
    - Extended silence duration (2.8s) allows natural breathing/pauses mid-sentence.
    - max_seconds extended to 35s to allow long compound commands.
    """
    if sd is None:
        print("[Mic Warning] sounddevice library is not loaded.")
        return None

    # Check active state before starting
    if is_active_fn and not is_active_fn():
        return None

    chunk_size = int(SAMPLE_RATE * 0.1)   # 100 ms chunks
    frames = []
    silence_chunks = 0
    silence_limit  = int(silence_duration / 0.1)
    max_chunks     = int(max_seconds / 0.1)
    speaking_started = False

    try:
        with sd.InputStream(samplerate=SAMPLE_RATE, channels=CHANNELS, dtype='int16') as stream:
            for _ in range(max_chunks):
                # Check if muted mid-recording
                if is_active_fn and not is_active_fn():
                    return None

                chunk, _ = stream.read(chunk_size)
                frames.append(chunk.copy())
                rms = np.sqrt(np.mean(chunk.astype(np.float32) ** 2))

                if rms > silence_thresh * 32768:
                    speaking_started = True
                    silence_chunks = 0
                elif speaking_started:
                    silence_chunks += 1
                    if silence_chunks >= silence_limit:
                        break
    except Exception as e:
        print(f"[Mic Access Error] {e}")
        return None

    # Abort if muted right after recording finishes
    if is_active_fn and not is_active_fn():
        return None

    if not speaking_started or len(frames) < 3:
        return None

    return np.concatenate(frames, axis=0)


def _numpy_to_wav_bytes(audio: np.ndarray) -> bytes:
    """Convert numpy array to WAV bytes."""
    buf = io.BytesIO()
    with wave.open(buf, 'wb') as wf:
        wf.setnchannels(CHANNELS)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(audio.tobytes())
    return buf.getvalue()


def _google_stt(wav_bytes: bytes, language: str) -> str | None:
    """Send WAV to Google Speech-to-Text API."""
    url = (
        "https://www.google.com/speech-api/v2/recognize"
        f"?output=json&lang={language}&key=AIzaSyBOti4mM-6x9WDnZIjIeyEU21OpBXqWBgw"
    )
    req = urllib.request.Request(
        url, data=wav_bytes,
        headers={"Content-Type": "audio/l16; rate=16000"},
        method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=7) as resp:
            raw = resp.read().decode("utf-8").strip()
            for line in raw.splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    data = json.loads(line)
                    result = data.get("result", [])
                    if result:
                        return result[0]["alternative"][0]["transcript"]
                except Exception:
                    continue
    except Exception as e:
        print(f"[STT Error] {e}")
    return None


def _find_vosk_model_dir() -> str:
    """Locate an offline Vosk acoustic model directory if downloaded."""
    cfg_path = getattr(_cfg, "VOSK_MODEL_PATH", "") if _cfg else ""
    if cfg_path and os.path.isdir(cfg_path):
        return cfg_path

    models_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models")
    if os.path.isdir(models_dir):
        for entry in sorted(os.listdir(models_dir)):
            full = os.path.join(models_dir, entry)
            if "vosk" in entry.lower() and os.path.isdir(full):
                return full
    return ""


def _vosk_stt(audio: np.ndarray) -> str | None:
    """Offline Speech-to-Text via Vosk when a local model folder is available."""
    global _vosk_model
    if vosk is None:
        return None
    model_dir = _find_vosk_model_dir()
    if not model_dir:
        return None
    try:
        with _vosk_lock:
            if _vosk_model is None:
                _vosk_model = vosk.Model(model_dir)
            rec = vosk.KaldiRecognizer(_vosk_model, SAMPLE_RATE)
            rec.AcceptWaveform(audio.tobytes())
            res = json.loads(rec.FinalResult())
            txt = (res.get("text") or "").strip()
            return txt or None
    except Exception as e:
        print(f"[Offline Vosk STT Notice] {e}")
        return None


def listen(timeout: int = 8, phrase_limit: int = 35, is_active_fn=None) -> str | None:
    """
    Listen for speech with cancellation support, offline Vosk STT support, and full sentence capture.
    Pass is_active_fn=lambda: self.is_listening to instantly cancel when muted.
    """
    audio = _record_until_silence(max_seconds=phrase_limit, is_active_fn=is_active_fn)
    if audio is None:
        return None

    if is_active_fn and not is_active_fn():
        return None

    text = None
    try:
        from brain import is_offline_mode
        offline_active = is_offline_mode()
    except Exception:
        offline_active = bool(getattr(_cfg, "OFFLINE_MODE", False)) if _cfg else False

    # Prefer offline Vosk when in offline mode and a Vosk model folder exists
    if offline_active and _find_vosk_model_dir():
        text = _vosk_stt(audio)

    # Otherwise try Google STT (and fall back to Vosk offline if network is down)
    if not text:
        wav_bytes = _numpy_to_wav_bytes(audio)
        text = _google_stt(wav_bytes, RECOGNITION_LANGUAGE)
        if not text:
            text = _vosk_stt(audio)

    if text:
        # Final safety check before delivering recognized text
        if is_active_fn and not is_active_fn():
            return None
        print(f"[YOU] {text}")
    return text
