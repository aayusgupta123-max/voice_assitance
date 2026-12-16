import subprocess
import numpy as np
import requests
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from faster_whisper import WhisperModel

app = FastAPI()

# Allow your frontend website to connect without CORS issues
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- 3 LIVE AKASHVANI CHANNELS (NEARBY TOWER FREQUENCIES) ---
# Update frequencies to match your exact local Akashvani station if needed
CHANNELS = {
    "1": {"name": "Akashvani FM Rainbow", "freq_mhz": 102.6, "mode": "wbfm"},
    "2": {"name": "Akashvani FM Gold", "freq_mhz": 100.1, "mode": "wbfm"},
    "3": {"name": "Akashvani National / Regional", "freq_mhz": 107.1, "mode": "wbfm"},
}

SAMPLE_RATE = 48000
OLLAMA_URL = "http://localhost:11434/api/generate"
LLM_MODEL = "qwen2.5:1.5b"

# Offline speech-to-text model (runs locally on CPU)
whisper_model = WhisperModel("tiny", device="cpu", compute_type="int8")

current_process = None
current_channel = "1"
audio_buffer = []


def stop_radio_hardware():
    """Stops any active radio reception cleanly."""
    global current_process
    if current_process:
        current_process.terminate()
        try:
            current_process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            current_process.kill()
        current_process = None


def start_radio_hardware(freq_mhz, mode="wbfm"):
    """Tunes the physical RTL-SDR antenna dongle to the live Akashvani station."""
    global current_process
    stop_radio_hardware()

    freq_hz = int(freq_mhz * 1e6)
    cmd = [
        "rtl_fm",
        "-f", str(freq_hz),
        "-M", mode,
        "-s", "200000",
        "-r", str(SAMPLE_RATE),
        "-"
    ]
    current_process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    print(f"[LIVE RADIO] Tuned to {freq_mhz} MHz ({mode.upper()}) from airwaves.")


def generate_wav_header(sample_rate=48000, channels=1, bits_per_sample=16):
    """Generates a live WAV stream header for browser <audio> elements."""
    datasize = 2000 * 1024 * 1024
    header = bytes("RIFF", "ascii")
    header += (datasize + 36).to_bytes(4, "little")
    header += bytes("WAVE", "ascii")
    header += bytes("fmt ", "ascii")
    header += (16).to_bytes(4, "little")
    header += (1).to_bytes(2, "little")
    header += channels.to_bytes(2, "little")
    header += sample_rate.to_bytes(4, "little")
    header += (sample_rate * channels * bits_per_sample // 8).to_bytes(4, "little")
    header += (channels * bits_per_sample // 8).to_bytes(2, "little")
    header += bits_per_sample.to_bytes(2, "little")
    header += bytes("data", "ascii")
    header += datasize.to_bytes(4, "little")
    return header


def audio_stream_generator(channel_id):
    """Captures 100% live RF audio from the airwaves and streams it to the frontend."""
    global audio_buffer, current_channel
    current_channel = channel_id
    channel = CHANNELS[channel_id]

    try:
        start_radio_hardware(channel["freq_mhz"], channel["mode"])
    except FileNotFoundError:
        raise HTTPException(
            status_code=503,
            detail="RTL-SDR driver (rtl_fm) not found. Connect your USB SDR antenna dongle."
        )

    yield generate_wav_header(SAMPLE_RATE)

    try:
        while current_process and current_process.stdout:
            raw_data = current_process.stdout.read(4096)
            if not raw_data:
                break

            # Save last 20 seconds of live emergency broadcast in RAM for Jarvis
            chunk = np.frombuffer(raw_data, dtype=np.int16)
            audio_buffer.extend(chunk)
            max_samples = SAMPLE_RATE * 20
            if len(audio_buffer) > max_samples:
                audio_buffer = audio_buffer[-max_samples:]

            yield raw_data
    finally:
        stop_radio_hardware()


# --- FRONTEND API ROUTES ---

@app.get("/")
def server_status():
    """Confirms backend link/power and lists the 3 Akashvani channels."""
    return {
        "status": "online",
        "source": "Live RF Airwaves (Offline Emergency Ready)",
        "active_channel": CHANNELS[current_channel],
        "channels": CHANNELS
    }


@app.get("/hardware-status")
def check_hardware():
    """Checks if the physical USB radio receiver is plugged in."""
    try:
        result = subprocess.run(
            ["rtl_test", "-t"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=2
        )
        connected = result.returncode == 0
        return {
            "hardware_connected": connected,
            "message": "RTL-SDR Receiver Ready" if connected else "RTL-SDR Dongle Not Detected"
        }
    except Exception:
        return {
            "hardware_connected": False,
            "message": "RTL-SDR tools not installed or dongle unplugged"
        }


@app.get("/stream/{channel_id}")
def stream_channel(channel_id: str):
    """Streams live Akashvani audio for Channel 1, 2, or 3."""
    if channel_id not in CHANNELS:
        raise HTTPException(status_code=404, detail="Channel must be 1, 2, or 3")
    return StreamingResponse(audio_stream_generator(channel_id), media_type="audio/wav")


@app.post("/stop")
def stop_stream():
    """Stops the radio stream and releases the USB tuner."""
    stop_radio_hardware()
    return {"status": "stopped"}


@app.get("/jarvis-summary")
def get_jarvis_summary():
    """Transcribes the live broadcast and summarizes it using your local LLM."""
    if len(audio_buffer) < SAMPLE_RATE * 3:
        return {
            "channel": CHANNELS[current_channel]["name"],
            "status": "buffering",
            "summary": "Waiting for live radio audio from antenna..."
        }

    # Convert 48kHz audio to 16kHz float32 for offline Whisper transcription
    audio_np = np.array(audio_buffer, dtype=np.float32) / 32768.0
    audio_16k = audio_np[::3]

    segments, _ = whisper_model.transcribe(audio_16k)
    transcript = " ".join([seg.text for seg in segments]).strip()

    if not transcript:
        return {
            "channel": CHANNELS[current_channel]["name"],
            "transcript": "",
            "summary": "Signal received, but no clear spoken broadcast detected right now."
        }

    try:
        res = requests.post(
            OLLAMA_URL,
            json={
                "model": LLM_MODEL,
                "prompt": (
                    "You are Jarvis. Summarize this live emergency/news radio broadcast "
                    "from Akashvani accurately in 2 short sentences without adding outside facts:\n\n"
                    f"{transcript}"
                ),
                "stream": False
            },
            timeout=30
        )
        reply = res.json().get("response", "").strip()
        return {
            "channel": CHANNELS[current_channel]["name"],
            "transcript": transcript,
            "summary": reply
        }
    except Exception as e:
        return {
            "channel": CHANNELS[current_channel]["name"],
            "transcript": transcript,
            "summary": f"Live transcript captured, but local LLM is offline: {e}"
        }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
