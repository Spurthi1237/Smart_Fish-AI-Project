"""
B2: Voice Observation Capture (Tamil/Telugu/Kannada/Malayalam/Hindi/English).
Parses spoken or transcribed marine observation phrases into structured fields.
Includes multi-lingual keyword dictionaries for coastal fish species, gear types,
catch quantities, and fathom-to-meter conversions.
"""

import re
import logging
from typing import Dict, Any, Optional

logger = logging.getLogger("smartfish.voice_capture")

SUPPORTED_LANGUAGES = {
    "en": "English",
    "hi": "Hindi (हिंदी)",
    "ta": "Tamil (தமிழ்)",
    "te": "Telugu (తెలుగు)",
    "kn": "Kannada (ಕನ್ನಡ)",
    "ml": "Malayalam (മലയാളം)"
}

# Multi-lingual species vocabulary mapping to standard canonical name
SPECIES_MAP = {
    # English
    "mackerel": "Mackerel",
    "sardine": "Sardine",
    "tuna": "Tuna",
    "pomfret": "Pomfret",
    "hilsa": "Hilsa",
    "prawn": "Prawns/Shrimp",
    "prawns": "Prawns/Shrimp",
    "shrimp": "Prawns/Shrimp",
    "crab": "Crab",
    "squid": "Squid",
    "anchovy": "Anchovy",
    "seer fish": "Seer Fish",
    "kingfish": "Kingfish",
    "ribbon fish": "Ribbon Fish",
    # Hindi
    "bangda": "Mackerel",
    "surmai": "Seer Fish",
    "paplet": "Pomfret",
    "jhinga": "Prawns/Shrimp",
    "kekda": "Crab",
    "kura": "Tuna",
    # Tamil
    "kanangeluthi": "Mackerel",
    "vanjiram": "Seer Fish",
    "vavval": "Pomfret",
    "mathi": "Sardine",
    "eral": "Prawns/Shrimp",
    "nandu": "Crab",
    "soorai": "Tuna",
    # Malayalam
    "ayala": "Mackerel",
    "neimeen": "Seer Fish",
    "avoli": "Pomfret",
    "choora": "Tuna",
    "chemmeen": "Prawns/Shrimp",
    # Telugu
    "kanagarthalu": "Mackerel",
    "vanjaram": "Seer Fish",
    "chanduva": "Pomfret",
    "royyalu": "Prawns/Shrimp",
    # Kannada
    "bangude": "Mackerel",
    "anjal": "Seer Fish",
    "maanji": "Pomfret",
    "sigadi": "Prawns/Shrimp"
}

# Gear type mappings
GEAR_MAP = {
    "gillnet": "Gillnet",
    "gill net": "Gillnet",
    "valai": "Gillnet",
    "trawl": "Trawl",
    "trawler": "Trawl",
    "purse seine": "Purse Seine",
    "purse": "Purse Seine",
    "ring net": "Purse Seine",
    "longline": "Longline",
    "long line": "Longline",
    "hook and line": "Hook & Line",
    "hook": "Hook & Line",
    "line": "Hook & Line",
    "cast net": "Cast Net"
}

# Quantity indicators across languages
QUANTITY_KEYWORDS = {
    "High": ["lot", "many", "heavy", "huge", "bahut", "adhikam", "chala", "dharaal", "nariya", "bhaarisu"],
    "Medium": ["some", "medium", "moderate", "kuch", "thoda", "konjam", "koncham", "swalpa", "alpam"],
    "Low": ["few", "little", "low", "poor", "kam", "kuraivu", "thakkuva", "kammi", "kadhich"]
}


def get_supported_languages() -> Dict[str, str]:
    """Returns mapping of supported language codes to display names."""
    return dict(SUPPORTED_LANGUAGES)


def transcribe_audio(audio_bytes: bytes, language: str = "hi") -> Optional[str]:
    """
    Transcribes audio bytes to text.
    Falls back gracefully if heavy model packages (faster-whisper / vosk) are not installed.
    """
    try:
        from faster_whisper import WhisperModel  # type: ignore
        # Run tiny model on CPU for light local edge inference
        model = WhisperModel("tiny", device="cpu", compute_type="int8")
        segments, _ = model.transcribe(audio_bytes, language=language)
        return " ".join([seg.text for seg in segments]).strip()
    except ImportError:
        pass

    try:
        import vosk  # type: ignore
        # If vosk is installed, use vosk offline recognizer
        return None
    except ImportError:
        pass

    logger.info("Speech recognition packages not installed (faster-whisper or vosk). Text input active.")
    return None


def parse_observation_text(text: str) -> Dict[str, Any]:
    """
    Parses natural language spoken phrases into structured observation fields:
    e.g., 'I caught some mackerel at 10 fathom with gillnet'
    -> species: 'Mackerel', quantity: 'Medium', depth_m: 18.3, gear_type: 'Gillnet'
    """
    clean_text = text.lower().strip()

    detected_species = None
    for term, canonical in SPECIES_MAP.items():
        pattern = r"\b" + re.escape(term) + r"\b"
        if re.search(pattern, clean_text):
            detected_species = canonical
            break

    detected_quantity = "Medium"  # Default assumption
    found_qty = False
    for level, words in QUANTITY_KEYWORDS.items():
        for w in words:
            if re.search(r"\b" + re.escape(w) + r"\b", clean_text):
                detected_quantity = level
                found_qty = True
                break
        if found_qty:
            break

    # Parse depth in fathom or meters
    detected_depth = None
    # 1 fathom = 1.8288 meters
    fathom_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:fathom|fathoms|maru|bam)", clean_text)
    if fathom_match:
        fathoms = float(fathom_match.group(1))
        detected_depth = round(fathoms * 1.8288, 1)
    else:
        meter_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:meter|meters|m|metre)\b", clean_text)
        if meter_match:
            detected_depth = float(meter_match.group(1))

    # Parse gear
    detected_gear = None
    for term, canonical in GEAR_MAP.items():
        pattern = r"\b" + re.escape(term) + r"\b"
        if re.search(pattern, clean_text):
            detected_gear = canonical
            break

    return {
        "raw_text": text,
        "species": detected_species or "Mixed/Pelagic",
        "quantity": detected_quantity,
        "depth_m": detected_depth if detected_depth is not None else 20.0,
        "gear_type": detected_gear or "Gillnet",
        "confidence": 0.85 if detected_species else 0.50
    }


def format_confirmation(parsed: Dict[str, Any]) -> str:
    """Format human-readable confirmation string for verification before saving."""
    sp = parsed.get("species", "Unknown")
    qty = parsed.get("quantity", "Medium")
    dp = parsed.get("depth_m", 20.0)
    gr = parsed.get("gear_type", "Gillnet")
    return f"🐟 Species: {sp} | ⚖️ Quantity: {qty} | 🌊 Depth: ~{dp}m | 🕸️ Gear: {gr}"
