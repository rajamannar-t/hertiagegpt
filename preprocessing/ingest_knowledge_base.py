"""
HeritageGPT ingestion pipeline.
Reads datasets/ recursively: JSON, TXT, CSV, PDF, DOCX.
JSON destination objects become independent documents/chunks with metadata.
Uses deterministic IDs + ChromaDB upsert; stale cleanup is source-scoped and occurs
only after successful parsing and upserting. Never deletes the whole collection.
"""
import csv, hashlib, html, json, logging, re, sys
from urllib.parse import urljoin
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
from config import Config
from models.database import VectorDatabase

try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None
try:
    from docx import Document
except ImportError:
    Document = None

DATA_DIR = Path(getattr(Config, "DATASET_FOLDER", PROJECT_ROOT / "datasets"))
LOG_DIR = PROJECT_ROOT / "preprocessing" / "logs"
MANIFEST = LOG_DIR / f"ingestion_manifest_{Config.COLLECTION_NAME}.json"
log = logging.getLogger("heritage_ingestion")
SUPPORTED = {".json", ".txt", ".csv", ".pdf", ".docx"}
CHUNK_SIZE, CHUNK_OVERLAP, BATCH_SIZE = 1000, 120, 64

class _TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__(); self.parts=[]
    def handle_data(self, data):
        if data.strip(): self.parts.append(data.strip())

def clean(value):
    if value is None: return ""
    raw = html.unescape(str(value))
    parser = _TextExtractor()
    try:
        parser.feed(raw)
        parsed = " ".join(parser.parts)
        if parsed: raw = parsed
    except Exception:
        pass
    raw = raw.replace("\xa0", " ").replace("\x00", " ")
    return re.sub(r"\s+", " ", raw).strip()

def split_text(text, size=CHUNK_SIZE, overlap=CHUNK_OVERLAP):
    text = re.sub(r"\s+", " ", text).strip()
    if not text: return []
    if size <= 0 or overlap < 0 or overlap >= size:
        raise ValueError("Invalid chunk size/overlap configuration.")
    chunks=[]; start=0
    while start < len(text):
        end=min(start+size, len(text))
        if end < len(text):
            # Prefer a sentence or word boundary close to the target end.
            candidates=[text.rfind(mark, start+size//2, end) for mark in (". ", "! ", "? ", "; ", " ")]
            boundary=max(candidates)
            if boundary > start: end=boundary+1
        part=text[start:end].strip()
        if part: chunks.append(part)
        if end >= len(text): break
        start=max(start+1, end-overlap)
    return chunks

def scalar(value):
    if value is None: return ""
    if isinstance(value, (dict,list)): return ""
    return clean(value)

def list_names(items, key="name"):
    if not isinstance(items, list): return ""
    return ", ".join(clean(x.get(key, "")) for x in items if isinstance(x,dict) and x.get(key))

def destination_text(record):
    """Turn one AP Tourism destination object into readable, field-labelled text."""
    fields = [
        ("Destination", record.get("name")),
        ("Subtitle", record.get("subtitle")),
        ("Tourism type", record.get("tourism_type")),
        ("Category", list_names(record.get("categories"))),
        ("Town", record.get("town")),
        ("City", (record.get("city") or {}).get("name") if isinstance(record.get("city"),dict) else ""),
        ("District", record.get("district")),
        ("Introduction", record.get("introduction")),
        ("Overview", record.get("overview")),
        ("Significance", record.get("significance")),
        ("History", record.get("history")),
        ("How to reach", record.get("how_to_reach")),
        ("Highlights", record.get("highlights")),
        ("Best time to visit", record.get("best_time_to_visit")),
        ("Experiences", list_names(record.get("experiences"))),
        ("Latitude", record.get("latitude")),
        ("Longitude", record.get("longitude")),
    ]
    return "\n".join(f"{label}: {clean(value)}" for label,value in fields if clean(value))

def metadata_for(source, title, item, chunk_index, chunk_text, record_id=None):
    city=item.get("city") if isinstance(item.get("city"),dict) else {}
    categories=list_names(item.get("categories")) or scalar(item.get("category")) or scalar(item.get("tourism_type"))
    source_base=scalar(item.get("source_url"))
    relative_url=scalar(item.get("url"))
    source_url=urljoin(source_base, relative_url) if relative_url else source_base
    # Chroma metadata values must be primitive values, not nested objects/lists.
    return {
        "source_file": source,
        "source": scalar(item.get("source")) or source,
        "source_url": source_url,
        "title": clean(title) or Path(source).stem,
        "category": categories,
        # Curated records distinguish historical district labels from verified
        # current districts. Never infer a district from a locality in this corpus.
        "district": scalar(item.get("district")) or ("" if item.get("record_type") else scalar(item.get("town"))),
        "town": scalar(item.get("town")),
        "city": scalar(city.get("name")),
        "record_id": str(record_id if record_id is not None else item.get("id", "")),
        "chunk_index": int(chunk_index),
        "chunk_id": make_id(source, record_id if record_id is not None else title, chunk_index),
        "latitude": scalar(item.get("latitude")),
        "longitude": scalar(item.get("longitude")),
        "content_hash": hashlib.sha256(chunk_text.encode("utf-8")).hexdigest(),
        **{field: scalar(item.get(field)) for field in (
            "record_type", "source_publisher", "source_locator", "source_date",
            "last_verified", "reuse_note", "district_as_reported", "locality",
            "district_verified_source_url", "history_period",
        ) if scalar(item.get(field))},
    }

def make_id(source, record_key, index):
    raw=f"{source}::{record_key}::{index}"
    return "hg_" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]

def records_from_json(path, source):
    data=json.loads(path.read_text(encoding="utf-8-sig"))
    if isinstance(data,dict) and isinstance(data.get("chunks"),list):
        data=data["chunks"]
    objects=data if isinstance(data,list) else [data]
    out=[]
    for n,obj in enumerate(objects):
        if not isinstance(obj,dict):
            if not isinstance(obj, str):
                raise ValueError(f"JSON row {n + 1} must be an object or string.")
            text=clean(obj); meta={"title":path.stem,"source":path.name}
            key=f"row-{n}"
        else:
            # Existing structured chunks are supported without reserializing metadata.
            if any(k in obj for k in ("text","content","body")):
                text=clean(obj.get("text") or obj.get("content") or obj.get("body"))
                meta=obj
            else:
                text=destination_text(obj)
                meta=obj
            key=obj.get("id")
            if key is None or key == "":
                key=obj.get("record_id")
            if key is None or key == "":
                key=f"row-{n}"
        if not text: continue
        title=clean(meta.get("title") or meta.get("name") or path.stem)
        for i,part in enumerate(split_text(text)):
            out.append((part, metadata_for(source,title,meta,i,part,key)))
    return out

def paragraph_chunks(text):
    paras=[clean(p) for p in re.split(r"\n\s*\n+", text) if clean(p)]
    if not paras: paras=[clean(text)]
    grouped=[]; current=""
    for para in paras:
        if len(para)>CHUNK_SIZE:
            if current: grouped.append(current); current=""
            grouped.extend(split_text(para)); continue
        candidate=(current+"\n"+para).strip()
        if current and len(candidate)>CHUNK_SIZE:
            grouped.append(current); current=para
        else: current=candidate
    if current: grouped.append(current)
    # Apply overlap only if splitting a single large paragraph has already occurred.
    return grouped

def records_from_txt(path, source):
    text=path.read_text(encoding="utf-8-sig")
    # Remove generated chunk labels/delimiters, but do not assume chunked data is complete.
    text=re.sub(r"(?m)^Source file:\s*.*$", "", text)
    text=re.sub(r"(?m)^Chunk:\s*\d+\s*$", "", text)
    parts=paragraph_chunks(text)
    result=[]
    for i,part in enumerate(parts):
        meta={"title":path.stem,"source":path.name}
        result.append((part,metadata_for(source,path.stem,meta,i,part,path.stem)))
    return result

def records_from_csv(path, source):
    result=[]
    with path.open("r",encoding="utf-8-sig",newline="") as f:
        reader=csv.DictReader(f)
        if not reader.fieldnames: raise ValueError("CSV is missing a header row.")
        for row_num,row in enumerate(reader, start=1):
            text="\n".join(f"{k}: {clean(v)}" for k,v in row.items() if k and clean(v))
            if not text: continue
            key=row.get("id") or row.get("record_id") or row_num
            title=row.get("title") or row.get("name") or f"{path.stem} row {row_num}"
            meta=metadata_for(source,title,row,0,text,key)
            for i,part in enumerate(split_text(text)):
                meta=metadata_for(source,title,row,i,part,key); result.append((part,meta))
    return result

def records_from_pdf(path, source):
    if PdfReader is None: raise RuntimeError("PDF support missing. Install pypdf.")
    reader=PdfReader(str(path)); result=[]
    for page_no,page in enumerate(reader.pages,1):
        text=clean(page.extract_text() or "")
        for i,part in enumerate(split_text(text)):
            meta=metadata_for(source,path.stem,{"source":path.name},i,part,f"page-{page_no}")
            meta["page_number"]=page_no
            result.append((part,meta))
    if not result: raise ValueError("No selectable text found. Scanned PDFs need OCR.")
    return result

def records_from_docx(path, source):
    if Document is None: raise RuntimeError("DOCX support missing. Install python-docx.")
    doc=Document(str(path)); parts=[p.text for p in doc.paragraphs if p.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            parts.append(" | ".join(clean(c.text) for c in row.cells))
    text="\n\n".join(parts); result=[]
    for i,part in enumerate(paragraph_chunks(text)):
        meta=metadata_for(source,path.stem,{"source":path.name},i,part,path.stem)
        result.append((part,meta))
    if not result: raise ValueError("No text found in DOCX.")
    return result

def load_file(path, source):
    suffix=path.suffix.lower()
    if suffix==".json": return records_from_json(path,source)
    if suffix==".txt": return records_from_txt(path,source)
    if suffix==".csv": return records_from_csv(path,source)
    if suffix==".pdf": return records_from_pdf(path,source)
    if suffix==".docx": return records_from_docx(path,source)
    raise ValueError(f"Unsupported file extension: {suffix}")

def load_manifest():
    try: return json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else {"files":{}}
    except Exception: return {"files":{}}

def save_manifest(data):
    temp=MANIFEST.with_suffix(".tmp")
    temp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
    temp.replace(MANIFEST)

def ingest_one(path, db, manifest):
    source=path.relative_to(DATA_DIR).as_posix()
    records=load_file(path,source)
    if not records: raise ValueError("No non-empty records/chunks were produced.")
    ids=[meta["chunk_id"] for _,meta in records]
    texts=[text for text,_ in records]
    metas=[meta for _,meta in records]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate chunk IDs; check source record identifiers.")
    db.upsert_documents(ids, texts, metas, batch_size=BATCH_SIZE)
    stale = db.delete_chunks_for_source_except(source, set(ids))
    manifest.setdefault("files",{})[source]={
        "status":"success","chunk_count":len(ids),
        "sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
        "last_success_at":datetime.now(timezone.utc).isoformat(),"error":None}
    return len(ids),stale

def main():
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=Config.LOG_LEVEL,
                        format="%(asctime)s | %(levelname)s | %(message)s",
                        handlers=[logging.StreamHandler(),
                                  logging.FileHandler(LOG_DIR / "ingestion.log", encoding="utf-8")])
    if not DATA_DIR.exists():
        log.error("Dataset folder does not exist: %s",DATA_DIR); return 2
    files=sorted(p for p in DATA_DIR.rglob("*") if p.is_file() and p.suffix.lower() in SUPPORTED
                 and not p.name.startswith("~$") and not p.stem.endswith("_chunks"))
    if not files:
        log.error("No supported source files found in %s",DATA_DIR); return 2
    from preprocessing.validate_corpus import CORPUS_FILES, audit
    curated = [name for name in CORPUS_FILES if (DATA_DIR / name).exists()]
    if curated:
        report = audit(DATA_DIR, curated)
        if report["errors"]:
            for error in report["errors"]:
                log.error("Curated corpus audit: %s", error)
            return 1
    db=VectorDatabase()
    manifest=load_manifest()
    manifest["collection"] = Config.COLLECTION_NAME
    failures=0
    log.info("Starting ingestion: %d files | collection=%s | existing vectors=%d",
             len(files),Config.COLLECTION_NAME,db.count())
    for path in files:
        source=path.relative_to(DATA_DIR).as_posix()
        try:
            count,stale=ingest_one(path,db,manifest)
            log.info("SUCCESS %s: %d chunks; %d stale chunks removed",source,count,stale)
        except Exception as exc:
            failures+=1
            manifest.setdefault("files",{})[source]={
                **manifest.setdefault("files",{}).get(source,{}),
                "status":"failed","error":f"{type(exc).__name__}: {exc}",
                "last_failed_at":datetime.now(timezone.utc).isoformat()}
            log.exception("FAILED %s",source)
        save_manifest(manifest)
    missing = sorted(set(manifest.get("files", {})) - {p.relative_to(DATA_DIR).as_posix() for p in files})
    if missing:
        log.warning("Previously indexed source files now absent (retained for safety): %s", missing)
    log.info("Finished. vectors=%d; failed_files=%d",db.count(),failures)
    log.info("Manifest saved at %s",MANIFEST)
    return 1 if failures else 0

if __name__=="__main__":
    raise SystemExit(main())
