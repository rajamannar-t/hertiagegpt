"""Real file-format parsing tests, using synthetic fixtures and shipped data."""
import json
import tempfile
import unittest
from pathlib import Path

from docx import Document
from pypdf import PdfWriter
from reportlab.pdfgen.canvas import Canvas

from preprocessing.ingest_knowledge_base import load_file


class TestFormats(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.root = Path(self.temp_dir.name)

    def test_pdf_page_metadata(self):
        path = self.root / "sample.pdf"
        pdf = Canvas(str(path))
        pdf.drawString(50, 700, "Borra Caves sample text")
        pdf.showPage()
        pdf.drawString(50, 700, "Lepakshi sample text")
        pdf.save()
        chunks = load_file(path, path.name)
        self.assertEqual([m["page_number"] for _, m in chunks], [1, 2])
        self.assertIn("Borra Caves", chunks[0][0])
        self.assertNotEqual(chunks[0][1]["chunk_id"], chunks[1][1]["chunk_id"])

    def test_pdf_without_text_fails(self):
        path = self.root / "blank.pdf"
        writer = PdfWriter()
        writer.add_blank_page(width=200, height=200)
        with path.open("wb") as output:
            writer.write(output)
        with self.assertRaisesRegex(ValueError, "No selectable text"):
            load_file(path, path.name)

    def test_docx_paragraph_and_table(self):
        path = self.root / "sample.docx"
        document = Document()
        document.add_paragraph("Borra Caves sample text")
        table = document.add_table(rows=1, cols=2)
        table.cell(0, 0).text = "District"
        table.cell(0, 1).text = "Sample district"
        document.save(path)
        chunks = load_file(path, path.name)
        text = " ".join(t for t, _ in chunks)
        self.assertIn("Borra Caves", text)
        self.assertIn("Sample district", text)
        self.assertEqual(chunks[0][1]["source_file"], "sample.docx")

    def test_utf8_text(self):
        path = self.root / "sample.txt"
        path.write_text("తెలుగు వారసత్వం\n\nAndhra Pradesh heritage", encoding="utf-8")
        chunks = load_file(path, path.name)
        self.assertIn("తెలుగు వారసత్వం", " ".join(t for t, _ in chunks))

    def test_invalid_json_fails(self):
        path = self.root / "invalid.json"
        path.write_text('{"id":', encoding="utf-8")
        with self.assertRaises(json.JSONDecodeError):
            load_file(path, path.name)
