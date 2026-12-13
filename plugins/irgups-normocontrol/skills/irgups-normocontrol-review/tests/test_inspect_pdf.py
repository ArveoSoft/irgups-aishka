"""Проверка постраничного чтения и границ выборки."""
import sys
import tempfile
import unittest
from pathlib import Path

from pypdf import PdfWriter

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from inspect_pdf import inspect_pdf


class PdfTests(unittest.TestCase):
    def test_pagination_and_rotation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "Отчёт.pdf"
            writer = PdfWriter()
            for _ in range(10):
                writer.add_blank_page(720, 360)
            writer.add_blank_page(720, 360).rotate(90)
            writer.write(path)
            before = path.read_bytes()
            first = inspect_pdf(path)
            self.assertEqual(first["page_count"], 11)
            self.assertEqual(first["next_start"], 11)
            last = inspect_pdf(path, 11)
            self.assertIsNone(last["next_start"])
            self.assertEqual(last["pages"][0]["visible_mm"], [127, 254])
            self.assertIn("просмотр", last["pages"][0]["status"])
            with self.assertRaises(ValueError):
                inspect_pdf(path, 12)
            self.assertEqual(before, path.read_bytes())
