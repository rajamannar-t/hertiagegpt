"""Audit the curated heritage corpus; no API keys, models, or database required."""
import json
import math
import re
from collections import Counter
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
CORPUS_FILES = (
    "ap_monuments.json", "ap_gi_products.json", "ap_culture.json", "ap_history.json",
    "ap_history_expansion.json",
)
REQUIRED = ("id", "name", "record_type", "category", "text", "source_publisher",
            "source_url", "source_locator", "last_verified", "reuse_note")
KINDS = {"monument", "gi_product", "culture", "person", "history"}
HISTORY_PERIODS = {"Ancient and early medieval", "Medieval", "Early modern and colonial",
                   "Freedom movement and state formation", "Modern", "Archaeological evidence"}


def _date(value, *, month_allowed=False):
    if not isinstance(value, str):
        raise ValueError("date must be a string")
    if month_allowed and re.fullmatch(r"\d{4}-\d{2}", value):
        value += "-01"
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError("date must be ISO year-month-day")
    return date.fromisoformat(value)


def audit(directory=ROOT / "datasets", files=CORPUS_FILES):
    errors, records = [], []
    counts = Counter()
    seen = set()
    for filename in files:
        try:
            rows = json.loads((Path(directory) / filename).read_text(encoding="utf-8"))
            if not isinstance(rows, list) or not rows:
                raise ValueError("expected a nonempty JSON array")
        except (OSError, ValueError) as exc:
            errors.append(f"{filename}: {exc}")
            continue
        for i, record in enumerate(rows, 1):
            label = f"{filename} row {i}"
            if not isinstance(record, dict):
                errors.append(f"{label}: expected an object")
                continue
            missing = [key for key in REQUIRED if not isinstance(record.get(key), str) or not record[key].strip()]
            if missing:
                errors.append(f"{label}: missing or invalid {', '.join(missing)}")
                continue
            rid = record["id"]
            if rid in seen:
                errors.append(f"{label}: duplicate ID {rid}")
            seen.add(rid)
            if record["record_type"] not in KINDS:
                errors.append(f"{label}: invalid record_type")
            if filename == "ap_history_expansion.json":
                if (record["record_type"] != "history" or record["category"] != "History"
                        or not isinstance(record.get("history_period"), str)
                        or record["history_period"] not in HISTORY_PERIODS
                        or not rid.startswith("AP-HIST36-")):
                    errors.append(f"{label}: invalid historical collection identity or period")
            try:
                url = urlsplit(record["source_url"])
                if url.scheme != "https" or not url.hostname or url.username or url.password:
                    raise ValueError("expected an attributed HTTPS source URL")
                reviewed = _date(record["last_verified"])
                if record.get("source_date") and _date(record["source_date"], month_allowed=True) > reviewed:
                    raise ValueError("source date is after verification date")
            except (TypeError, ValueError) as exc:
                errors.append(f"{label}: {exc}")
            lat, lon = record.get("latitude"), record.get("longitude")
            if lat is not None or lon is not None:
                if (record["record_type"] != "monument"
                        or not isinstance(lat, (int, float)) or isinstance(lat, bool)
                        or not isinstance(lon, (int, float)) or isinstance(lon, bool)
                        or not math.isfinite(lat) or not math.isfinite(lon)
                        or not -90 <= lat <= 90 or not -180 <= lon <= 180
                        or (lat == lon == 0)):
                    errors.append(f"{label}: invalid coordinates or non-location coordinates")
            if record["record_type"] == "monument" and record.get("district_as_reported"):
                if not record.get("source_date"):
                    errors.append(f"{label}: historical district requires source date")
                if record.get("district") and not record.get("district_verified_source_url"):
                    errors.append(f"{label}: current district needs independent source")
            counts[filename] += 1
            records.append(record)
    return {"records": len(records), "counts": dict(counts),
            "publishers": len({r["source_publisher"] for r in records}),
            "source_urls": len({r["source_url"] for r in records}),
            "errors": errors}


def main():
    report = audit()
    print(json.dumps(report, indent=2, ensure_ascii=False))
    print("PASS: corpus structure and attribution checks" if not report["errors"]
          else "FAIL: corpus structure and attribution checks")
    print("Note: this checks structure, not independent factual accuracy or licence clearance.")
    return int(bool(report["errors"]))


if __name__ == "__main__":
    raise SystemExit(main())
