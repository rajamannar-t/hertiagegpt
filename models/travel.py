"""Ground itinerary retrieval and map markers in actual indexed records."""
import math
import re

from models.citations import reference_numbers


def wants_itinerary(question):
    return bool(re.search(
        r"\bitinerar(?:y|ies)\b|\b(?:plan|planning)\b.{0,35}\b(?:trip|tour|visit|holiday)\b|"
        r"\b(?:\d+|one|two|three|four|five|six|seven)[ -]days?\s+(?:trip|tour|visit|plan)\b",
        question, re.IGNORECASE,
    ))


def diverse_documents(documents, limit):
    """Prefer distinct records for trips, without fabricating or changing chunks."""
    selected, duplicates, seen = [], [], set()
    for doc in documents:
        meta = doc.get("metadata") or {}
        key = (meta.get("source_file"), meta.get("record_id") or doc.get("id"))
        if key in seen:
            duplicates.append(doc)
        else:
            selected.append(doc)
            seen.add(key)
    # Retain additional passages if fewer distinct attractions were retrieved.
    return (selected + duplicates)[:limit]


def map_markers(answer, sources):
    """Map cited source records only; skip missing or unusable coordinates."""
    cited = reference_numbers(answer)
    markers = {}
    for source in sources:
        number = source.get("source_number")
        if number not in cited:
            continue
        try:
            lat, lon = float(source.get("latitude")), float(source.get("longitude"))
        except (TypeError, ValueError, OverflowError):
            continue
        if (not math.isfinite(lat) or not math.isfinite(lon)
                or not -90 <= lat <= 90 or not -180 <= lon <= 180
                or (lat == 0 and lon == 0)):
            continue
        title = source.get("title") or "Recorded location"
        # Duplicate chunks/records at an identical named location share a pin.
        key = (title.casefold().strip(), lat, lon)
        if key not in markers:
            markers[key] = {
                "title": title, "latitude": lat, "longitude": lon,
                "district": source.get("district") or "", "source_numbers": [],
            }
        markers[key]["source_numbers"].append(number)
    return list(markers.values())
