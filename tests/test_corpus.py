import json
import tempfile
import unittest
from pathlib import Path

from models.retriever import Retriever
from preprocessing import ingest_knowledge_base as ingestion
from preprocessing.validate_corpus import audit, CORPUS_FILES
from test.evaluate_corpus import load_questions

ROOT = Path(__file__).resolve().parents[1]


class CuratedCorpusTests(unittest.TestCase):
    def test_repository_corpus_audit_and_coverage(self):
        report = audit()
        self.assertFalse(report["errors"], report)
        self.assertEqual(report["records"], 188)
        self.assertEqual(report["counts"], {"ap_monuments.json": 44, "ap_gi_products.json": 20,
                                          "ap_culture.json": 18, "ap_history.json": 6,
                                          "ap_history_expansion.json": 100})
        self.assertGreaterEqual(report["publishers"], 10)

    def test_stable_identity_and_every_label_exists(self):
        keys = set()
        chunks = set()
        for filename in CORPUS_FILES:
            items = ingestion.load_file(ROOT / "datasets" / filename, filename)
            self.assertEqual(items, ingestion.load_file(ROOT / "datasets" / filename, filename))
            for text, meta in items:
                keys.add((filename, meta["record_id"]))
                self.assertNotIn(meta["chunk_id"], chunks)
                chunks.add(meta["chunk_id"])
                self.assertTrue(meta["source_publisher"])
                self.assertTrue(meta["source_locator"])
                self.assertTrue(meta["last_verified"])
        self.assertEqual(len(load_questions("phase35")), 24)
        self.assertEqual(len(load_questions("phase36")), 24)
        questions = load_questions("phase35") + load_questions("phase36")
        for q in questions:
            self.assertTrue(q["expected_facts"])
            self.assertTrue({(r["source_file"], r["record_id"]) for r in q["relevant_records"]} <= keys)

    def test_historical_district_not_presented_as_current_location(self):
        text, meta = ingestion.load_file(ROOT / "datasets/ap_monuments.json", "ap_monuments.json")[0]
        self.assertEqual(meta["district"], "")
        self.assertEqual(meta["district_as_reported"], "Anantapuramu")
        self.assertEqual(meta["source_date"], "2022-03-24")
        self.assertEqual(meta["latitude"], "")
        doc = {"id": meta["chunk_id"], "text": text, "metadata": meta}
        prompt = Retriever.build_context_from_documents([doc])
        self.assertIn("Historical district as reported by source: Anantapuramu", prompt)
        self.assertIn("Source date: 2022-03-24", prompt)
        self.assertIn("Publisher: Ministry of Culture", prompt)
        source = Retriever.build_sources([doc])[0]
        self.assertEqual(source["source_locator"], meta["source_locator"])

    def test_audit_rejects_invalid_and_duplicate_rows(self):
        items = json.loads((ROOT / "datasets/ap_monuments.json").read_text())
        row = items[0]
        broken = {**row, "source_url": "file:///secret", "district": "Invented",
                  "latitude": 999, "longitude": 0}
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "bad.json"
            p.write_text(json.dumps([row, broken, {}]))
            report = audit(Path(tmp), ("bad.json",))
        errors = " ".join(report["errors"])
        self.assertIn("duplicate ID", errors)
        self.assertIn("HTTPS source", errors)
        self.assertIn("invalid coordinates", errors)
        self.assertIn("current district needs independent source", errors)
        self.assertIn("missing or invalid", errors)

    def test_gi_filing_date_not_misrepresented_as_registration_date(self):
        records = json.loads((ROOT / "datasets/ap_gi_products.json").read_text())
        machilipatnam = next(r for r in records if r["id"] == "AP-GI-90")
        self.assertIn("2007-04-16", machilipatnam["text"])
        self.assertIn("filing date is not necessarily the registration date", machilipatnam["text"])
        self.assertEqual(machilipatnam["source_date"], "2025-12-31")
        self.assertIn("Controller General", machilipatnam["source_publisher"])

    def test_history_expansion_coverage_and_metadata(self):
        from collections import Counter
        path = ROOT / "datasets/ap_history_expansion.json"
        records = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(len(records), 100)
        self.assertEqual(len({r["text"] for r in records}), 100)
        self.assertGreaterEqual(len({r["source_url"] for r in records}), 50)
        self.assertEqual(Counter(r["history_period"] for r in records), {
            "Ancient and early medieval": 25, "Medieval": 24, "Early modern and colonial": 16,
            "Modern": 7, "Freedom movement and state formation": 10, "Archaeological evidence": 18,
        })
        text, meta = ingestion.load_file(path, path.name)[0]
        self.assertEqual(meta["history_period"], records[0]["history_period"])
        self.assertFalse(meta["district"])
        self.assertFalse(meta["latitude"])
        doc = {"id": meta["chunk_id"], "text": text, "metadata": meta}
        self.assertIn("Historical period: " + meta["history_period"],
                      Retriever.build_context_from_documents([doc]))
        self.assertEqual(Retriever.build_sources([doc])[0]["history_period"], meta["history_period"])
        self.assertEqual(Retriever.build_sources([doc])[0]["source_url"], records[0]["source_url"])

    def test_history_audit_rejects_invalid_period(self):
        row = json.loads((ROOT / "datasets/ap_history_expansion.json").read_text(encoding="utf-8"))[0]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ap_history_expansion.json"
            path.write_text(json.dumps([{**row, "history_period": "invented"}]), encoding="utf-8")
            report = audit(Path(tmp), (path.name,))
        self.assertIn("invalid historical collection identity or period", " ".join(report["errors"]))
