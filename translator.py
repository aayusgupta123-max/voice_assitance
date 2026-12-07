"""
JARVIS Universal Multi-Language Translator
Translates text between 100+ languages using auto-detection,
with automatic local llama.cpp fallback when offline.
"""

import re
import json
import urllib.request
import urllib.parse
from typing import Optional, Tuple

try:
    from local_llm import ask_local_llm, is_llama_server_running
except ImportError:
    ask_local_llm = lambda msg, hist, sys_p, max_tokens=180: (False, "")
    is_llama_server_running = lambda base_url=None: False


LANGUAGE_CODES = {
    "english": "en",
    "hindi": "hi",
    "punjabi": "pa",
    "urdu": "ur",
    "bengali": "bn",
    "tamil": "ta",
    "telugu": "te",
    "marathi": "mr",
    "gujarati": "gu",
    "kannada": "kn",
    "malayalam": "ml",
    "nepali": "ne",
    "spanish": "es",
    "french": "fr",
    "german": "de",
    "italian": "it",
    "portuguese": "pt",
    "russian": "ru",
    "arabic": "ar",
    "japanese": "ja",
    "korean": "ko",
    "chinese": "zh-CN",
    "mandarin": "zh-CN",
    "turkish": "tr",
    "thai": "th",
    "vietnamese": "vi",
    "indonesian": "id",
    "dutch": "nl",
    "polish": "pl",
    "greek": "el",
    "swedish": "sv",
    "persian": "fa",
    "farsi": "fa",
    "hebrew": "he",
    "ukrainian": "uk",
    "malay": "ms",
    "swahili": "sw",
    "latin": "la",
    "sanskrit": "sa",
}


def _resolve_lang_code(lang_name: str) -> Optional[str]:
    clean = lang_name.strip().lower()
    if clean in LANGUAGE_CODES:
        return LANGUAGE_CODES[clean]
    if len(clean) == 2 and clean.isalpha():
        return clean
    return None


def translate_text(text: str, target_lang: str) -> str:
    """Translate text to target_lang using Google Translate, with local LLM offline fallback."""
    code = _resolve_lang_code(target_lang)
    if not code:
        return f"I do not recognize the target language '{target_lang}', Sir."

    clean_text = text.strip()
    if not clean_text:
        return "Please provide the text you would like me to translate, Sir."

    # 1. Online translation (100+ languages, auto-detects source)
    try:
        url = (
            "https://translate.googleapis.com/translate_a/single"
            f"?client=gtx&sl=auto&tl={urllib.parse.quote(code)}&dt=t&q={urllib.parse.quote(clean_text)}"
        )
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=6) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            translated = "".join(part[0] for part in data[0] if part and part[0])
            if translated:
                return f"In {target_lang.title()}, Sir: {translated}"
    except Exception:
        pass

    # 2. Offline fallback via local llama.cpp if running
    if is_llama_server_running():
        ok, reply = ask_local_llm(
            f"Translate this into {target_lang} and output only the translation: {clean_text}",
            [],
            "You are a precise translator. Output only the translated text.",
            max_tokens=160,
        )
        if ok and reply:
            return f"In {target_lang.title()} (offline), Sir: {reply}"

    return (
        f"Translation to {target_lang.title()} requires an internet connection or an active local .gguf brain, Sir."
    )


def handle_translate_command(text: str) -> Tuple[bool, str]:
    """Parse natural voice/text translation requests."""
    t = text.strip()
    tl = t.lower()

    if not any(k in tl for k in ("translate", "how do you say", "say ", "in ")):
        return False, ""

    # Pattern 1: "translate <phrase> to/into/in <lang>"
    m = re.match(r"^(?:jarvis\s+)?translate\s+(.+?)\s+(?:to|into|in)\s+([a-zA-Z\-]+)\s*$", t, re.IGNORECASE)
    if m:
        phrase, lang = m.group(1).strip(" \"'"), m.group(2).strip()
        if _resolve_lang_code(lang):
            return True, translate_text(phrase, lang)

    # Pattern 2: "how do you say <phrase> in <lang>" / "say <phrase> in <lang>"
    m = re.match(r"^(?:how do you say|how to say|say)\s+(.+?)\s+in\s+([a-zA-Z\-]+)\s*\??$", t, re.IGNORECASE)
    if m:
        phrase, lang = m.group(1).strip(" \"'"), m.group(2).strip()
        if _resolve_lang_code(lang):
            return True, translate_text(phrase, lang)

    # Pattern 3: "translate to <lang> <phrase>"
    m = re.match(r"^(?:jarvis\s+)?translate\s+(?:to|into)\s+([a-zA-Z\-]+)\s+(.+)$", t, re.IGNORECASE)
    if m:
        lang, phrase = m.group(1).strip(), m.group(2).strip(" \"'")
        if _resolve_lang_code(lang):
            return True, translate_text(phrase, lang)

    return False, ""
