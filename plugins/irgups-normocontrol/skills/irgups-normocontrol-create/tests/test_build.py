"""Проверка генерации без данных студентов и изменений шаблонов."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from docx import Document
from docx.shared import RGBColor
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build_work import build, red_fields, validate
from checks import (bold_headings, contents_pages, contents_table, destinations, entries,
                    frame_warnings, page_warnings, red_marks)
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
            self.assertNotIn("[Подпись]", red_fields(doc))
            self.assertNotIn("[Дата]", red_fields(doc))
            self.assertIn("[ФИО студента]", red_fields(doc))
            self.assertIn("__________", doc.tables[0].cell(0, 0).text)
            self.assertNotIn("[Тема]", red_fields(doc))
            self.assertNotIn("Методика измерений", doc._element.xml)
            self.assertIn("PageFrame", doc.sections[1].first_page_header._element.xml)
            self.assertNotIn("PageFrame", doc.sections[0].first_page_header._element.xml)

    def test_fields_and_gaps(self):
        blocks = self.data["sections"][0]["blocks"]
        blocks.extend(["Источник [{{source1}}]. [[Не хватает данных]]", {"formula": "a+b=c"}])
        doc = compose(self.data, self.folder)
        codes = " ".join(doc._element.xpath("//w:instrText/text()"))
        self.assertNotIn("TOC ", codes)
        for code in ("PAGEREF chapter", "REF obj", "SEQ table", "SEQ source"):
            self.assertIn(code, codes)
        self.assertIn("[Не хватает данных]", red_fields(doc))
        self.assertNotIn("[1]", red_fields(doc))
        self.assertEqual(len(doc._element.xpath("//m:oMath")), 1)

    def test_signature_blocks_and_dates(self):
        self.data["meta"].update(student_date="01.02.2026", supervisor_date="[[Дата]]")
        doc = compose(self.data, self.folder)
        approval = next(p for p in doc.paragraphs if "К ЗАЩИТЕ" in p.text)
        self.assertEqual(approval.text.count("__________"), 2)
        self.assertEqual(approval.runs[-1].font.size.pt, 14)
        student, supervisor = doc.tables[0].rows[0].cells
        self.assertIn("01.02.2026", student.text)
        self.assertEqual(student.text.count("__________"), 1)
        self.assertEqual(supervisor.text.count("__________"), 2)
        self.assertFalse(any("_" in text for _, text in red_marks(doc)))

    def test_contents_and_headings(self):
        self.data["sections"].append({"title": "Подраздел", "level": 2, "blocks": ["Текст"]})
        doc = compose(self.data, self.folder)
        table = contents_table(doc)
        self.assertEqual(table._tbl.xpath("w:tblPr/w:tblBorders/*/@w:val"), ["nil"] * 6)
        self.assertEqual([name for name, _ in entries(doc)], [
            "Введение", "1 [Название раздела]", "1.1 Подраздел",
            "Заключение", "Список использованных источников"])
        self.assertEqual(table.cell(0, 1).text, "Введение")
        self.assertEqual(table.cell(2, 0).text, "1.1")
        self.assertEqual(table.cell(3, 0).text, "Заключение")
        self.assertEqual(table.cell(4, 0).text, "Список использованных источников")
        self.assertAlmostEqual(table.cell(1, 0).paragraphs[0].paragraph_format.left_indent.mm, 10, 1)
        self.assertEqual(list(bold_headings(doc)), [])
        for style in ("Heading 1", "Heading 2", "Unnumbered section"):
            self.assertIs(doc.styles[style].font.bold, False)
        numbering = doc.part.numbering_part.element
        self.assertEqual(numbering.xpath("w:abstractNum[last()]/w:lvl/w:rPr/w:b/@w:val"), ["0", "0"])
        self.data["sections"][0]["title"] = "Новая глава"
        self.assertIn("1 Новая глава", dict(entries(compose(self.data, self.folder))))

    def test_inherited_formatting_and_repeated_color(self):
        doc = Document()
        doc.styles["Heading 1"].font.bold = True
        doc.add_heading("Один", 1)
        doc.add_heading("Два", 1).runs[0].bold = False
        self.assertEqual(list(bold_headings(doc)), ["Один"])
        doc.styles["Normal"].font.color.rgb = RGBColor.from_string("CF0000")
        doc.add_paragraph("____")
        doc.add_table(1, 1).cell(0, 0).text = "____"
        doc.add_paragraph("____").runs[0].font.color.rgb = RGBColor.from_string("000000")
        found = [where for where, text in red_marks(doc) if text == "____"]
        self.assertEqual(len(set(found)), 2)
        self.assertTrue(all("#CF0000" in where for where in found))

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
        base = REFS / "contents/tablichnoe.docx"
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
        self.assertEqual(dict(entries(doc))["1 [Название раздела]"], str(start))
        self.assertEqual(list(frame_warnings(pdf)), [])
        self.assertRegex(pages[1], rf"Название раздела\]\s*{start}")
        self.assertGreater(float(pdf.pages[-1].mediabox.width), 1100)
        self.assertIn("Приложение А", pages[-1])

    @unittest.skipUnless(shutil.which("soffice") or shutil.which("libreoffice"), "Требуется LibreOffice")
    def test_long_contents_and_page_mismatch(self):
        self.data["sections"] = []
        for n in range(3):
            self.data["sections"].append({"title": f"Глава {n+1}", "blocks": ["Описание."]})
            for _ in range(4 if n == 0 else 5):
                self.data["sections"].append({
                    "level": 2, "title": "Подробное описание учебного процесса в течение семестра "
                    "с учётом расписания занятий и особенностей программы обучения",
                    "blocks": ["Текст."]})
        self.assertFalse(self.run_build())
        doc = Document(self.out / "Курсовая работа.docx")
        pdf = PdfReader(self.out / "Курсовая работа.pdf")
        pages = [page.extract_text() for page in pdf.pages]
        mapping = contents_pages(doc, pages, destinations(pdf))
        self.assertEqual(len(mapping), 20)
        self.assertGreater(mapping[0][1], 3)
        self.assertEqual(list(page_warnings(doc, pages, mapping)), [])
        contents_table(doc).cell(0, 2).text = "99"
        mismatch = list(page_warnings(doc, pages, mapping))
        self.assertEqual(len(mismatch), 1)
        self.assertIn("Введение", mismatch[0])
        self.assertIn("99", mismatch[0])
