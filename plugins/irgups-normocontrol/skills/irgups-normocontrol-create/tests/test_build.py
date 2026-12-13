"""Проверка генерации без данных студентов и изменений шаблонов."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from docx import Document
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build_work import build, red_fields, validate
from compose import compose, equation, source_text
from layout import REFS, designation


class BuildTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.out = self.folder / "Проверка"
        self.src = self.folder / "data.json"
        self.data = json.loads((ROOT / "assets/example.json").read_text(encoding="utf-8"))

    def run_build(self):
        self.src.write_text(json.dumps(self.data), encoding="utf-8")
        return build(self.src, self.out)

    def test_priority_titles(self):
        for kind in ("КП", "КР", "ЛР", "РГР", "ДП"):
            meta = {"type": kind, "program": "23.05.05", "number": "011", "code": "420200",
                    "document": "ПЗ", "year": 2026, "topic": "Тест"}
            doc = compose({"meta": meta}, self.folder)
            text = [p.text for p in doc.paragraphs]
            self.assertIn(designation(meta), text)
            self.assertEqual("-2026" in designation(meta), kind == "ДП")
            self.assertIn("[Подпись]", red_fields(doc))
            self.assertNotIn("[Тема]", red_fields(doc))
            self.assertNotIn("Методика измерений", doc._element.xml)
            self.assertIn("PageFrame", doc.sections[1].first_page_header._element.xml)
            self.assertNotIn("PageFrame", doc.sections[0].first_page_header._element.xml)

    def test_fields_and_gaps(self):
        blocks = self.data["sections"][0]["blocks"]
        blocks.extend(["Источник [{{source1}}]. [[Не хватает данных]]", {"formula": "a+b=c"}])
        doc = compose(self.data, self.folder)
        codes = " ".join(doc._element.xpath("//w:instrText/text()"))
        for code in ("TOC ", "PAGEREF chapter", "REF obj", "SEQ table", "SEQ source"):
            self.assertIn(code, codes)
        self.assertIn("[Не хватает данных]", red_fields(doc))
        self.assertNotIn("[1]", red_fields(doc))
        self.assertEqual(len(doc._element.xpath("//m:oMath")), 1)

    def test_bibliography(self):
        record = {"family": "elektronnye", "variant": "web",
                  "fields": {"Заглавие": "Тест", "URL": "https://example.org",
                             "Дата обращения": "01.01.2026"}}
        self.assertIn("Тест [Электронный ресурс]", source_text(record))
        del record["fields"]["URL"]
        with self.assertRaises(ValueError):
            source_text(record)

    def test_bad_input(self):
        with self.assertRaises(ValueError):
            validate({"meta": {"type": "XYZ"}})
        with self.assertRaises(ValueError):
            validate({"meta": {"type": "ЛР"}, "content": ["текст"]})
        for block in ("Ссылка {{missing}}", {"table": [["а"], ["б", "в"]]},
                      {"id": "data", "formula": "x=1"}, {"figure": "../other.jpg"}):
            self.data["conclusion"] = [block]
            with self.assertRaises(ValueError):
                compose(self.data, self.folder)

    @patch("build_work.shutil.which", return_value=None)
    def test_no_converter_and_no_overwrite(self, _):
        self.assertIn("LibreOffice", self.run_build())
        self.assertEqual(len(list(self.out.iterdir())), 2)
        self.assertIn("PDF не создан", (self.out / "Отчёт о проверке.md").read_text(encoding="utf-8"))
        with self.assertRaises(FileExistsError):
            self.run_build()

    @unittest.skipUnless(shutil.which("pandoc"), "Требуется Pandoc")
    def test_fraction(self):
        self.assertTrue(equation(r"\frac{a}{b}").xpath(".//m:f", namespaces={
            "m": "http://schemas.openxmlformats.org/officeDocument/2006/math"}))

    @unittest.skipUnless(shutil.which("soffice") or shutil.which("libreoffice"), "Требуется LibreOffice")
    def test_export_and_long_intro(self):
        base = REFS / "contents/avtomaticheskoe.docx"
        before = base.read_bytes()
        self.data["intro"] = ["Проверка пагинации и нумерации. " * 120]
        self.data["sections"].append({"level": 2, "title": "Подраздел", "blocks": ["Сведения."]})
        self.data["appendices"] = [{"sheet": "A3-landscape", "blocks": [{"formula": "a+b=c"}]}]
        self.assertFalse(self.run_build())
        self.assertEqual(before, base.read_bytes())
        self.assertEqual(len(list(self.out.iterdir())), 3)
        doc = Document(self.out / "Курсовая работа.docx")
        pdf = PdfReader(self.out / "Курсовая работа.pdf")
        pages = [page.extract_text() for page in pdf.pages]
        self.assertNotIn("Лист", pages[0])
        self.assertIn("Содержание", pages[1])
        start = next(i+1 for i, page in enumerate(pages) if "Таблица 1" in page)
        self.assertGreater(start, 4)
        toc = next(p.text for p in doc.paragraphs if p.style.name == "TOC 1")
        self.assertEqual(toc.split("\t")[-1], str(start))
        self.assertRegex(pages[1], rf"Название раздела\]\s*{start}")
        self.assertGreater(float(pdf.pages[-1].mediabox.width), 1100)
        self.assertIn("Приложение А", pages[-1])
