"""
JARVIS Live Overhead Aircraft Radar & Traffic Tracker
Tracks live planes flying overhead (Army/Military, Passenger, Cargo, Private)
with exact altitude in feet, aircraft details, distance, speed, and frequency history.
"""

import os
import json
import math
import time
import datetime
import threading
import urllib.request
from collections import Counter
from typing import Optional, Dict, Any, List, Tuple

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RADAR_LOG_FILE = os.path.join(BASE_DIR, "flight_radar_log.json")
_radar_lock = threading.Lock()
_location_cache: Dict[str, Any] = {"ts": 0.0, "lat": None, "lon": None, "city": None}

try:
    import config as _cfg
except ImportError:
    _cfg = None

try:
    from memory_manager import log_activity
except ImportError:
    log_activity = lambda e, d="": None


# ── Airline & Operator Lookup ─────────────────────────────────────────────────
AIRLINE_CODES = {
    "IGO": "IndiGo",
    "AIC": "Air India",
    "AXB": "Air India Express",
    "SEJ": "SpiceJet",
    "AKJ": "Akasa Air",
    "VTI": "Vistara",
    "GOW": "Go First",
    "LLR": "Alliance Air",
    "FLY": "FlyBig",
    "SXR": "Star Air",
    "IFC": "Indian Air Force",
    "IAF": "Indian Air Force",
    "VUA": "Indian Navy / Coast Guard",
    "UAE": "Emirates",
    "ETD": "Etihad Airways",
    "QTR": "Qatar Airways",
    "FDB": "flydubai",
    "ABY": "Air Arabia",
    "GFA": "Gulf Air",
    "OMA": "Oman Air",
    "SVA": "Saudia",
    "SIA": "Singapore Airlines",
    "MAS": "Malaysia Airlines",
    "THA": "Thai Airways",
    "CPA": "Cathay Pacific",
    "BAW": "British Airways",
    "DLH": "Lufthansa",
    "AFR": "Air France",
    "KLM": "KLM",
    "AFL": "Aeroflot",
    "THY": "Turkish Airlines",
    "BBC": "Biman Bangladesh",
    "MFX": "Centrum Air / Cargo",
    "QNT": "Qanot Sharq",
    "UZB": "Uzbekistan Airways",
    "FDX": "FedEx Cargo",
    "UPS": "UPS Cargo",
    "CLX": "Cargolux",
    "SQC": "Singapore Airlines Cargo",
    "GTI": "Atlas Air Cargo",
    "BOX": "AeroLogic Cargo",
    "DHX": "DHL Express",
    "DHK": "DHL Air",
    "BLX": "Blue Dart Aviation",
    "BDA": "Blue Dart Aviation",
    "IGC": "IndiGo CarGo",
    "QDA": "Quikjet Cargo",
    "ADB": "Antonov Airlines",
    "VDA": "Volga-Dnepr Cargo",
    "RCH": "US Air Force Mobility",
    "RRR": "Royal Air Force",
    "ASY": "Royal Australian Air Force",
    "CNV": "US Navy",
}

CARGO_PREFIXES = {
    "FDX", "UPS", "CLX", "SQC", "GTI", "BOX", "DHX", "DHK", "BLX", "BDA",
    "IGC", "QDA", "ADB", "VDA", "AZG", "CKK", "CKS", "CSS", "MPH", "NCA",
    "TAY", "ABX", "ATN", "MNB", "BGA",
}

MILITARY_PREFIXES = {
    "IFC", "IAF", "VUA", "RCH", "RRR", "ASY", "CNV", "NATO", "GAF", "FAF",
    "IAM", "BAF", "PLF", "KAF", "HAF", "PAT", "SPAR", "SAM", "EXEC", "AF1",
}

MILITARY_TYPES = {
    "C17", "C130", "C30J", "IL76", "IL78", "AN32", "C295", "P8", "P8I",
    "SU30", "M200", "RAFL", "JAGU", "MG29", "HAWK", "PC7", "D228", "H64",
    "AH64", "H60", "UH60", "CH47", "MI17", "MI8", "MI26", "ALH", "LCH",
    "A332M", "K35R", "KC10", "KC46", "F16", "F15", "F18", "F35", "E3TF",
    "B737M", "C27J", "V22",
}

CARGO_TYPES = {
    "B744F", "B748", "B74F", "B77F", "B77L", "B76F", "B75F", "A306", "A30B",
    "A332F", "MD11", "DC10", "AN12", "A124", "A225", "B734F", "B738F",
    "AT72F", "SF34",
}

PRIVATE_TYPES = {
    "C152", "C172", "C182", "C206", "C208", "C25A", "C25B", "C25C", "C510",
    "C525", "C550", "C56X", "C680", "C750", "GLF4", "GLF5", "GLF6", "G550",
    "G650", "GLEX", "GL5T", "GL7T", "CL30", "CL35", "CL60", "LJ35", "LJ45",
    "LJ60", "LJ75", "FA20", "FA50", "FA7X", "FA8X", "E50P", "E55P", "PC12",
    "PC24", "BE20", "BE30", "B350", "BE9L", "SR20", "SR22", "PA28", "PA34",
    "DA40", "DA42", "P28A", "R22", "R44", "R66", "B06", "B407", "B412",
    "B429", "EC35", "EC45", "H135", "H145", "AW39", "A139", "S76", "S92",
    "TBM7", "TBM8", "TBM9", "H25B", "PRM1", "BE40",
}

AIRCRAFT_MODELS = {
    "A20N": "Airbus A320neo",
    "A21N": "Airbus A321neo",
    "A319": "Airbus A319",
    "A320": "Airbus A320",
    "A321": "Airbus A321",
    "A332": "Airbus A330-200",
    "A333": "Airbus A330-300",
    "A339": "Airbus A330-900neo",
    "A359": "Airbus A350-900",
    "A35K": "Airbus A350-1000",
    "A388": "Airbus A380",
    "B737": "Boeing 737-700",
    "B738": "Boeing 737-800",
    "B739": "Boeing 737-900",
    "B38M": "Boeing 737 MAX 8",
    "B744": "Boeing 747-400",
    "B748": "Boeing 747-8",
    "B752": "Boeing 757-200",
    "B763": "Boeing 767-300",
    "B772": "Boeing 777-200",
    "B77L": "Boeing 777-200LR/F",
    "B77W": "Boeing 777-300ER",
    "B77F": "Boeing 777 Freighter",
    "B788": "Boeing 787-8 Dreamliner",
    "B789": "Boeing 787-9 Dreamliner",
    "B78X": "Boeing 787-10 Dreamliner",
    "AT72": "ATR 72",
    "AT76": "ATR 72-600",
    "DH8D": "De Havilland Dash 8-400",
    "E170": "Embraer E170",
    "E175": "Embraer E175",
    "E190": "Embraer E190",
    "C17": "Boeing C-17 Globemaster III",
    "C130": "Lockheed C-130 Hercules",
    "C30J": "Lockheed C-130J Super Hercules",
    "IL76": "Ilyushin Il-76",
    "AN32": "Antonov An-32",
    "C295": "Airbus C295",
    "C172": "Cessna 172 Skyhawk",
    "C208": "Cessna 208 Caravan",
    "PC12": "Pilatus PC-12",
    "GLEX": "Bombardier Global Express",
    "GLF5": "Gulfstream V",
    "GLF6": "Gulfstream G650",
    "ALH": "HAL Dhruv Helicopter",
    "MI17": "Mil Mi-17 Helicopter",
    "EC35": "Airbus H135 Helicopter",
    "A139": "Leonardo AW139 Helicopter",
}


def _http_get_json(url: str, timeout: int = 8) -> Optional[dict]:
    """Fetch JSON over HTTP/HTTPS with a standard browser user-agent."""
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) JARVIS-Radar/1.0"}
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        if resp.status == 200:
            return json.loads(resp.read().decode("utf-8"))
    return None


def get_user_location(force_refresh: bool = False) -> Tuple[float, float, str]:
    """Return (lat, lon, city_label) from config or live IP geolocation."""
    home_lat = getattr(_cfg, "HOME_LAT", None) if _cfg else None
    home_lon = getattr(_cfg, "HOME_LON", None) if _cfg else None
    home_city = getattr(_cfg, "HOME_CITY", None) if _cfg else None
    if home_lat is not None and home_lon is not None:
        return float(home_lat), float(home_lon), (home_city or "Home Base")

    now = time.time()
    if (
        not force_refresh
        and _location_cache["lat"] is not None
        and (now - _location_cache["ts"]) < 3600
    ):
        return _location_cache["lat"], _location_cache["lon"], _location_cache["city"]

    try:
        data = _http_get_json("http://ip-api.com/json/", timeout=5)
        if data and data.get("status") == "success":
            lat = float(data["lat"])
            lon = float(data["lon"])
            city = data.get("city") or data.get("regionName") or "your area"
            _location_cache.update({"ts": now, "lat": lat, "lon": lon, "city": city})
            return lat, lon, city
    except Exception:
        pass

    try:
        data = _http_get_json("https://ipinfo.io/json", timeout=5)
        if data and "loc" in data:
            parts = data["loc"].split(",")
            lat, lon = float(parts[0]), float(parts[1])
            city = data.get("city") or data.get("region") or "your area"
            _location_cache.update({"ts": now, "lat": lat, "lon": lon, "city": city})
            return lat, lon, city
    except Exception:
        pass

    # Fallback default (New Delhi)
    return 28.6139, 77.2090, "New Delhi"


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in kilometers."""
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 1)


def _bearing_compass(lat1: float, lon1: float, lat2: float, lon2: float) -> str:
    """Compass direction from user to aircraft."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    deg = (math.degrees(math.atan2(y, x)) + 360) % 360
    dirs = ["North", "Northeast", "East", "Southeast", "South", "Southwest", "West", "Northwest"]
    return dirs[int((deg + 22.5) // 45) % 8]


def _classify_aircraft(flight: str, reg: str, ac_type: str, category: str, db_flags: Optional[int]) -> str:
    """Classify aircraft into Army, Cargo, Private, or Passenger."""
    f = (flight or "").upper().strip()
    t = (ac_type or "").upper().strip()
    r = (reg or "").upper().strip()
    cat = (category or "").upper().strip()
    prefix = f[:3] if len(f) >= 3 and f[:3].isalpha() else ""

    # 1. Army / Military check
    if db_flags and (int(db_flags) & 1):
        return "Army"
    if prefix in MILITARY_PREFIXES or t in MILITARY_TYPES or cat == "A6":
        return "Army"
    if f.startswith("VU") and len(f) >= 4:  # Indian military/naval registrations often VU-xxx
        return "Army"

    # 2. Cargo check
    if prefix in CARGO_PREFIXES or t in CARGO_TYPES or (t.endswith("F") and len(t) >= 4):
        return "Cargo"

    # 3. Private / Helicopter / General Aviation check
    if cat in {"A1", "A2", "A7", "B2", "B6"} or t in PRIVATE_TYPES:
        return "Private"
    if f and r and f.replace("-", "") == r.replace("-", ""):
        return "Private"
    if f.startswith("VT") and len(f) == 5 and f[2:].isalpha():
        return "Private"

    # 4. Passenger / Commercial default when airline prefix or medium/heavy jet category
    if prefix in AIRLINE_CODES or cat in {"A3", "A4", "A5"}:
        return "Passenger"

    # Unidentified small/no-airline flights default to Private
    if not f:
        return "Private"
    return "Passenger"


def _resolve_operator(flight: str, category_label: str) -> str:
    """Return human-friendly airline or operator name from callsign."""
    f = (flight or "").upper().strip()
    if len(f) >= 3 and f[:3].isalpha():
        name = AIRLINE_CODES.get(f[:3])
        if name:
            return name
    if category_label == "Army":
        return "Military / Defense Aviation"
    if category_label == "Cargo":
        return "Cargo Freighter"
    if category_label == "Private":
        return "Private / General Aviation"
    return "Commercial Flight"


def _parse_alt_feet(alt_baro: Any, alt_geom: Any) -> Tuple[Optional[int], bool]:
    """Return (altitude_feet, is_on_ground)."""
    if isinstance(alt_baro, str) and alt_baro.lower() == "ground":
        return 0, True
    for val in (alt_baro, alt_geom):
        if isinstance(val, (int, float)):
            ft = int(round(val))
            return ft, (ft <= 50)
    return None, False


def _normalize_adsb_aircraft(ac: dict, user_lat: float, user_lon: float) -> Optional[dict]:
    """Normalize an adsb.lol aircraft record into a uniform structure."""
    alat = ac.get("lat")
    alon = ac.get("lon")
    if alat is None or alon is None:
        return None

    alt_ft, on_ground = _parse_alt_feet(ac.get("alt_baro"), ac.get("alt_geom"))
    flight = (ac.get("flight") or "").strip()
    reg = (ac.get("r") or "").strip()
    ac_type = (ac.get("t") or "").strip()
    desc = (ac.get("desc") or "").strip()
    adsb_cat = (ac.get("category") or "").strip()
    db_flags = ac.get("dbFlags")

    plane_class = _classify_aircraft(flight, reg, ac_type, adsb_cat, db_flags)
    operator = _resolve_operator(flight, plane_class)
    model_name = desc or AIRCRAFT_MODELS.get(ac_type.upper(), ac_type or "")

    dist_km = _haversine_km(user_lat, user_lon, float(alat), float(alon))
    direction = _bearing_compass(user_lat, user_lon, float(alat), float(alon))
    gs_knots = ac.get("gs")
    speed_kmh = int(round(float(gs_knots) * 1.852)) if isinstance(gs_knots, (int, float)) else None

    return {
        "hex": (ac.get("hex") or "").lower(),
        "flight": flight or reg or (ac.get("hex") or "UNKNOWN").upper(),
        "registration": reg,
        "type_code": ac_type,
        "model": model_name,
        "category": plane_class,
        "operator": operator,
        "alt_feet": alt_ft,
        "on_ground": on_ground,
        "speed_kmh": speed_kmh,
        "distance_km": dist_km,
        "direction": direction,
    }


def _fetch_from_adsb_lol(lat: float, lon: float, radius_nm: int) -> List[dict]:
    """Fetch live aircraft from adsb.lol point + military feeds."""
    seen_hex = {}
    urls = [f"https://api.adsb.lol/v2/point/{lat}/{lon}/{radius_nm}"]
    for url in urls:
        data = _http_get_json(url, timeout=8)
        if data and isinstance(data.get("ac"), list):
            for raw in data["ac"]:
                item = _normalize_adsb_aircraft(raw, lat, lon)
                if item and item["hex"]:
                    seen_hex[item["hex"]] = item

    # Also check military feed within radius so defense planes are never missed
    try:
        mil_data = _http_get_json("https://api.adsb.lol/v2/mil", timeout=6)
        if mil_data and isinstance(mil_data.get("ac"), list):
            max_km = radius_nm * 1.852
            for raw in mil_data["ac"]:
                item = _normalize_adsb_aircraft(raw, lat, lon)
                if item and item["distance_km"] <= max_km and item["hex"]:
                    item["category"] = "Army"
                    seen_hex[item["hex"]] = item
    except Exception:
        pass

    return list(seen_hex.values())


def _fetch_from_opensky(lat: float, lon: float, radius_nm: int) -> List[dict]:
    """Fallback live fetch via OpenSky Network API (converts meter altitudes to feet)."""
    deg_delta = (radius_nm * 1.852) / 111.0
    url = (
        f"https://opensky-network.org/api/states/all"
        f"?lamin={lat - deg_delta:.4f}&lomin={lon - deg_delta:.4f}"
        f"&lamax={lat + deg_delta:.4f}&lomax={lon + deg_delta:.4f}"
    )
    data = _http_get_json(url, timeout=8)
    states = (data or {}).get("states") or []
    results = []
    max_km = radius_nm * 1.852

    for s in states:
        if len(s) < 11 or s[5] is None or s[6] is None:
            continue
        alon, alat = float(s[5]), float(s[6])
        dist_km = _haversine_km(lat, lon, alat, alon)
        if dist_km > max_km:
            continue

        flight = (s[1] or "").strip()
        on_ground = bool(s[8])
        alt_m = s[7] if s[7] is not None else (s[13] if len(s) > 13 else None)
        alt_ft = 0 if on_ground else (int(round(float(alt_m) * 3.28084)) if alt_m is not None else None)
        vel_ms = s[9]
        speed_kmh = int(round(float(vel_ms) * 3.6)) if vel_ms is not None else None
        plane_class = _classify_aircraft(flight, "", "", "", None)

        results.append({
            "hex": (s[0] or "").lower(),
            "flight": flight or (s[0] or "UNKNOWN").upper(),
            "registration": "",
            "type_code": "",
            "model": f"Origin: {s[2]}" if s[2] else "Unknown Aircraft",
            "category": plane_class,
            "operator": _resolve_operator(flight, plane_class),
            "alt_feet": alt_ft,
            "on_ground": on_ground,
            "speed_kmh": speed_kmh,
            "distance_km": dist_km,
            "direction": _bearing_compass(lat, lon, alat, alon),
        })
    return results


def _load_radar_log() -> dict:
    """Load persistent overhead aircraft sighting history."""
    if not os.path.exists(RADAR_LOG_FILE):
        return {"sightings": []}
    try:
        with open(RADAR_LOG_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, dict) and isinstance(data.get("sightings"), list):
                return data
    except Exception:
        pass
    return {"sightings": []}


def _record_sightings(planes: List[dict]):
    """Log airborne aircraft sightings, deduplicating the same hex within 20 minutes."""
    airborne = [p for p in planes if not p.get("on_ground") and p.get("hex")]
    if not airborne:
        return

    now_ts = time.time()
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with _radar_lock:
        db = _load_radar_log()
        sightings = db["sightings"]

        # Map most recent sighting timestamp per hex
        last_seen = {}
        for s in sightings[-300:]:
            h = s.get("hex")
            if h:
                last_seen[h] = max(last_seen.get(h, 0.0), float(s.get("ts", 0.0)))

        added = 0
        for p in airborne:
            h = p["hex"]
            if (now_ts - last_seen.get(h, 0.0)) >= 1200:  # 20 min per pass
                sightings.append({
                    "ts": now_ts,
                    "time": now_str,
                    "hex": h,
                    "flight": p["flight"],
                    "operator": p["operator"],
                    "model": p["model"],
                    "category": p["category"],
                    "alt_feet": p["alt_feet"],
                    "distance_km": p["distance_km"],
                })
                last_seen[h] = now_ts
                added += 1

        if added > 0:
            db["sightings"] = sightings[-1000:]
            try:
                with open(RADAR_LOG_FILE, "w", encoding="utf-8") as f:
                    json.dump(db, f, indent=2)
            except Exception as e:
                print(f"[Flight Radar Log Error] {e}")


def scan_overhead_planes(radius_nm: Optional[int] = None) -> Tuple[List[dict], str, int]:
    """Scan live airspace around the user and auto-expand if local sky is quiet."""
    default_rad = int(getattr(_cfg, "RADAR_RADIUS_NM", 60) or 60) if _cfg else 60
    rad = radius_nm or default_rad
    lat, lon, city = get_user_location()

    planes: List[dict] = []
    try:
        planes = _fetch_from_adsb_lol(lat, lon, rad)
    except Exception as e:
        print(f"[Flight Radar] adsb.lol error: {e}")

    if not planes:
        try:
            planes = _fetch_from_opensky(lat, lon, rad)
        except Exception as e:
            print(f"[Flight Radar] OpenSky error: {e}")

    # Expand to 120 NM if fewer than 2 airborne planes found locally
    airborne = [p for p in planes if not p.get("on_ground")]
    if len(airborne) < 2 and rad < 120:
        rad = 120
        try:
            planes = _fetch_from_adsb_lol(lat, lon, rad)
        except Exception:
            pass
        if not planes:
            try:
                planes = _fetch_from_opensky(lat, lon, rad)
            except Exception:
                pass

    planes.sort(key=lambda x: (x.get("on_ground", False), x.get("distance_km", 9999)))
    _record_sightings(planes)
    return planes, city, rad


def _format_plane_detail(p: dict) -> str:
    """Format a single aircraft's details clearly with altitude in feet."""
    alt_str = f"{p['alt_feet']:,} feet" if p["alt_feet"] is not None else "unknown altitude"
    if p.get("on_ground"):
        alt_str = "on ground (0 feet)"

    label_part = f"{p['category']} - {p['operator']}"
    if p.get("model"):
        label_part += f", {p['model']}"
    parts = [f"{p['flight']} ({label_part})"]
    if p.get("registration"):
        parts.append(f"Reg {p['registration']}")
    parts.append(f"at {alt_str}")
    parts.append(f"{p['distance_km']} km {p['direction']}")
    if p.get("speed_kmh"):
        parts.append(f"speed {p['speed_kmh']} km/h")
    return ", ".join(parts)


def get_overhead_planes_report(category_filter: Optional[str] = None) -> str:
    """Build a detailed live overhead radar briefing with counts, types, and altitude in feet."""
    planes, city, rad_nm = scan_overhead_planes()
    rad_km = int(round(rad_nm * 1.852))
    airborne = [p for p in planes if not p.get("on_ground")]

    if category_filter:
        filtered = [p for p in airborne if p["category"].lower() == category_filter.lower()]
        if not filtered:
            return (
                f"Radar scan around {city} within {rad_km} km complete, Sir. "
                f"There are currently 0 {category_filter} aircraft airborne, "
                f"with {len(airborne)} total airborne planes on radar."
            )
        details = ". ".join(_format_plane_detail(p) for p in filtered[:5])
        log_activity("FLIGHT_RADAR", f"Filter={category_filter}, Count={len(filtered)}")
        return (
            f"Airspace Radar around {city}, Sir: Found {len(filtered)} {category_filter} "
            f"aircraft currently flying within {rad_km} km. {details}."
        )

    if not airborne:
        if planes:
            details = ". ".join(_format_plane_detail(p) for p in planes[:3])
            return (
                f"Radar scan around {city} within {rad_km} km shows 0 airborne aircraft right now, Sir, "
                f"and {len(planes)} on the ground: {details}."
            )
        return f"Airspace clear, Sir. No live ADS-B transponders detected within {rad_km} km of {city} right now."

    counts = Counter(p["category"] for p in airborne)
    breakdown = ", ".join(
        f"{counts[cat]} {cat}" for cat in ("Army", "Passenger", "Cargo", "Private") if counts.get(cat, 0) > 0
    )

    top_planes = airborne[:4]
    details = ". ".join(_format_plane_detail(p) for p in top_planes)
    log_activity("FLIGHT_RADAR", f"City={city}, Airborne={len(airborne)}, Breakdown={breakdown}")

    return (
        f"Live Airspace Radar over {city} (within {rad_km} km), Sir: "
        f"Tracking {len(airborne)} airborne aircraft ({breakdown}). "
        f"Closest planes: {details}."
    )


def get_plane_frequency_report() -> str:
    """Report both live overhead planes and accumulated frequency stats ('how often')."""
    # Trigger a fresh scan so live sightings are included immediately
    planes, city, rad_nm = scan_overhead_planes()
    airborne = [p for p in planes if not p.get("on_ground")]

    with _radar_lock:
        db = _load_radar_log()
        sightings = list(db.get("sightings", []))

    if not sightings:
        return get_overhead_planes_report()

    total_passes = len(sightings)
    unique_aircraft = len({s.get("hex") for s in sightings if s.get("hex")})
    cat_counts = Counter(s.get("category", "Passenger") for s in sightings)
    op_counts = Counter(s.get("operator", "Unknown") for s in sightings)
    alts = [s["alt_feet"] for s in sightings if isinstance(s.get("alt_feet"), int) and s["alt_feet"] > 0]

    breakdown = ", ".join(
        f"{cat_counts[c]} {c}" for c in ("Army", "Passenger", "Cargo", "Private") if cat_counts.get(c, 0) > 0
    )
    top_ops = ", ".join(
        f"{op} ({cnt} {'pass' if cnt == 1 else 'passes'})"
        for op, cnt in op_counts.most_common(3)
    )
    alt_summary = ""
    if alts:
        avg_ft = int(round(sum(alts) / len(alts)))
        alt_summary = f" Typical altitudes range from {min(alts):,} feet to {max(alts):,} feet, averaging {avg_ft:,} feet."

    live_summary = ""
    if airborne:
        closest = _format_plane_detail(airborne[0])
        live_summary = f" Right now, {len(airborne)} planes are airborne nearby; closest is {closest}."

    return (
        f"Overhead Air Traffic Report for {city}, Sir: Logged {total_passes} total overhead passes "
        f"across {unique_aircraft} unique aircraft ({breakdown}). "
        f"Most frequent operators above you: {top_ops}.{alt_summary}{live_summary}"
    )


def handle_flight_command(text: str) -> Tuple[bool, str]:
    """Route voice/text commands related to overhead planes, flights, and altitude."""
    t = text.lower().strip()

    plane_words = [
        "plane", "planes", "aircraft", "airplane", "airplanes",
        "flight", "flights", "chopper", "helicopter", "jet", "airspace", "radar"
    ]
    if not any(w in t for w in plane_words):
        return False, ""

    # Avoid hijacking generic system commands like "airplane mode"
    if "airplane mode" in t or "flight mode" in t:
        return False, ""

    # Category-specific requests
    if any(w in t for w in ["army", "military", "defense", "defence", "air force", "fighter"]):
        return True, get_overhead_planes_report(category_filter="Army")
    if "cargo" in t or "freighter" in t:
        return True, get_overhead_planes_report(category_filter="Cargo")
    if "private" in t or "helicopter" in t or "chopper" in t:
        return True, get_overhead_planes_report(category_filter="Private")
    if "passenger" in t or "commercial" in t:
        return True, get_overhead_planes_report(category_filter="Passenger")

    # Frequency / "often" / history queries
    if any(w in t for w in ["often", "frequent", "usually", "history", "total", "traffic report"]):
        return True, get_plane_frequency_report()

    # Default live overhead radar scan
    return True, get_overhead_planes_report()
