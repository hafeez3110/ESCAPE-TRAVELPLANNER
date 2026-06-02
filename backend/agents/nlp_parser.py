"""
NLP Trip Parser
Turns "luxury trip from Delhi to Goa under 40k for 5 days" into structured fields.
Travel STYLE is inferred with a Transformer (zero-shot) — the deep-learning part.
Budget, duration, and cities use regex/dictionary lookup (more reliable for these).
Falls back to keyword matching if `transformers` isn't installed.
"""
import re
import datetime

CITY_CODES = {
    "delhi": "DEL", "new delhi": "DEL", "mumbai": "BOM", "bombay": "BOM",
    "bangalore": "BLR", "bengaluru": "BLR", "goa": "GOI", "chennai": "MAA",
    "kolkata": "CCU", "hyderabad": "HYD", "pune": "PNQ", "jaipur": "JAI",
    "kochi": "COK", "ahmedabad": "AMD",
}
STYLE_LABELS = ["budget", "luxury", "adventure"]

_classifier = None
_load_failed = False

def _get_classifier():
    global _classifier, _load_failed
    if _classifier is not None or _load_failed:
        return _classifier
    try:
        from transformers import pipeline
        print("[NLP] Loading zero-shot classifier (first run downloads the model)…")
        _classifier = pipeline("zero-shot-classification",
                               model="typeform/distilbert-base-uncased-mnli")
        print("[NLP] Classifier ready.")
    except Exception as e:
        print(f"[NLP] Transformer unavailable, using keyword fallback. ({e})")
        _load_failed = True
    return _classifier

def _classify_style(text: str) -> str:
    clf = _get_classifier()
    if clf is None:
        t = text.lower()
        if any(w in t for w in ["luxury", "premium", "5 star", "lavish"]):
            return "luxury"
        if any(w in t for w in ["adventure", "trek", "hike", "thrill", "wild"]):
            return "adventure"
        return "budget"
    return clf(text, candidate_labels=STYLE_LABELS)["labels"][0]

def _extract_budget(text: str):
    t = text.lower().replace(",", "")
    m = re.search(r"(\d+(?:\.\d+)?)\s*k\b", t)
    if m:
        return int(float(m.group(1)) * 1000)
    m = re.search(r"(?:₹|rs\.?|inr)?\s*(\d{4,6})\b", t)
    return int(m.group(1)) if m else None

def _extract_duration_days(text: str):
    m = re.search(r"(\d+)\s*(?:day|days|night|nights)", text.lower())
    if m:
        return int(m.group(1))
    return 7 if "week" in text.lower() else None

def _match_city(fragment: str):
    for name, code in CITY_CODES.items():
        if re.search(rf"\b{name}\b", fragment):
            return code
    return None

def _extract_cities(text: str):
    t = text.lower()
    origin = destination = None
    # "from X to Y" — capture both in one pattern, in order
    m = re.search(r"from\s+([a-z][a-z ]*?)\s+to\s+([a-z][a-z ]*?)(?:\s+under|\s+for|\s+in|\s+with|$)", t)
    if m:
        origin = _match_city(m.group(1))
        destination = _match_city(m.group(2))
    else:
        # fall back to separate patterns
        m1 = re.search(r"from\s+([a-z][a-z ]*?)(?:\s+to|\s+under|\s+for|\s+in|$)", t)
        if m1:
            origin = _match_city(m1.group(1))
        m2 = re.search(r"to\s+([a-z][a-z ]*?)(?:\s+from|\s+under|\s+for|\s+in|$)", t)
        if m2:
            destination = _match_city(m2.group(1))
    return origin, destination

def parse_query(text: str) -> dict:
    style = _classify_style(text)
    budget = _extract_budget(text)
    days = _extract_duration_days(text)
    origin, destination = _extract_cities(text)
    today = datetime.date.today()
    end = today + datetime.timedelta(days=days) if days else None
    return {
        "category": style,
        "budget": budget,
        "origin": origin,
        "destination": destination,
        "start_date": today.isoformat(),
        "end_date": end.isoformat() if end else None,
        "style_source": "transformer (zero-shot)" if not _load_failed else "keyword fallback",
    }