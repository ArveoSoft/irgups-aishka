"""Run from the skill directory with python -B -m unittest discover -s tests."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.shared import Mm, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from inspect_docx import inspect


class ReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "Пример работы.docx"
        self.doc = Document()
        normal = self.doc.styles["Normal"]
        normal.font.name = "Times New Roman"
        normal.font.size = Pt(14)
        normal.paragraph_format.first_line_indent = Mm(10)
        normal.paragraph_format.line_spacing = 1.5

    def report(self, **kwargs):
        self.doc.save(self.path)
        before = self.path.read_bytes()
        result = inspect(self.path, **kwargs)
        self.assertEqual(self.path.read_bytes(), before)
        return result

    def test_inheritance_and_direct_override(self):
        base = self.doc.styles.add_style("Base", WD_STYLE_TYPE.PARAGRAPH)
        base.base_style = self.doc.styles["Normal"]
        base.font.size = Pt(12)
        derived = self.doc.styles.add_style("Derived", WD_STYLE_TYPE.PARAGRAPH)
        derived.base_style = base
        self.doc.add_paragraph("Абзац", style=derived)
        fixed = self.doc.add_paragraph("Исключение", style=derived)
        fixed.runs[0].font.size = Pt(14)
        result = self.report()
        self.assertEqual(result["candidate_count"], 1)
        self.assertEqual(result["candidates"][0]["samples"][0]["pt"], 12)

    def test_table_context_and_merged_cells(self):
        table = self.doc.add_table(rows=2, cols=2)
        cell = table.cell(0, 0).merge(table.cell(0, 1))
        cell.paragraphs[0].add_run("Таблица").font.size = Pt(12)
        table.cell(1, 0).paragraphs[0].add_run("Число").font.size = Pt(11)
        table.cell(1, 1).text = "Единица"
        result = self.report()
        self.assertEqual(result["paragraphs_seen"], 3)
        self.assertEqual([r["location"] for r in result["candidates"]], ["Т1[2,1]/А1"])

    def test_paragraph_count_is_not_page_count(self):
        for i in range(20):
            self.doc.add_paragraph(str(i))
        self.assertEqual(self.report()["candidate_count"], 0)

    def test_vnd_exception(self):
        p = self.doc.add_paragraph("Текст")
        p.runs[0].font.size = Pt(13)
        p.paragraph_format.line_spacing = 1.0
        self.assertEqual(self.report()["candidate_count"], 1)
        self.assertEqual(self.report(vnd=True)["candidate_count"], 0)

    def test_spacing_units_and_character_style(self):
        style = self.doc.styles.add_style("Typeface", WD_STYLE_TYPE.CHARACTER)
        style.font.name = "Arial"
        p = self.doc.add_paragraph()
        p.add_run("Текст", style=style)
        p.paragraph_format.line_spacing = Pt(18)
        record = self.report()["candidates"][0]
        self.assertEqual(record["samples"][0]["font"], "Arial")
        self.assertEqual(record["spacing_pt"], 18)
        self.assertNotIn("spacing_multiple", record)

    def test_direct_color_overrides_inherited_color(self):
        self.doc.styles["Normal"].font.color.rgb = RGBColor.from_string("000000")
        p = self.doc.add_paragraph("Обычный")
        p.add_run("выделенный").font.color.rgb = RGBColor.from_string("FF0000")
        sample, = self.report()["candidates"][0]["samples"]
        self.assertEqual((sample["run"], sample["rgb"]), (2, "FF0000"))

    def test_unresolved_size_is_unknown(self):
        self.doc.styles["Normal"].font.size = None
        self.doc.add_paragraph("Текст")
        result = self.report()
        self.assertEqual(result["paragraphs_with_unknowns"]["size"], 1)
        self.assertEqual(result["candidate_count"], 0)

    def test_toc_with_nested_pageref_and_body(self):
        def field_part(p, value):
            tag = "fldChar" if value in ("begin", "separate", "end") else "instrText"
            el = OxmlElement("w:" + tag)
            if tag == "fldChar":
                el.set(qn("w:fldCharType"), value)
            else:
                el.text = value
            p.add_run()._r.append(el)

        p = self.doc.add_paragraph()
        p.paragraph_format.first_line_indent = Mm(-10)
        for part in ("begin", " TO", "C ", "separate"):
            field_part(p, part)
        p.add_run("Введение")
        for part in ("begin", " PAGEREF target ", "separate"):
            field_part(p, part)
        p.add_run("3")
        field_part(p, "end")
        p = self.doc.add_paragraph("1 Название")
        p.paragraph_format.first_line_indent = Mm(-10)
        p.runs[0].font.size = Pt(11)
        field_part(p, "end")
        self.doc.add_paragraph("Основной текст").paragraph_format.first_line_indent = Mm(0)
        result = self.report()
        self.assertTrue(result["contents"]["word_field"])
        self.assertEqual(result["contents"]["entry_paragraphs"], ["А1", "А2"])
        self.assertEqual([r["location"] for r in result["candidates"]], ["А2", "А3"])
        self.assertNotIn("first_line_mm", result["candidates"][0])
        self.assertEqual(result["candidates"][1]["first_line_mm"], 0)

    def test_toc_styles_are_not_proof_of_field(self):
        for name in ("toc 2", "Оглавление 1", "Содержание 3"):
            style = self.doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
            style.base_style = self.doc.styles["Normal"]
            style.paragraph_format.first_line_indent = Mm(-5)
            self.doc.add_paragraph("Строка", style)
        result = self.report()
        self.assertFalse(result["contents"]["word_field"])
        self.assertEqual(result["contents"]["entry_paragraphs"], ["А1", "А2", "А3"])
        self.assertEqual(result["candidate_count"], 0)

    def test_plain_contents_stops_before_body(self):
        self.doc.add_paragraph("Содержание")
        for text in ("Введение\t3", "1 Название ..... 4", "Введение", "Текст\t4"):
            self.doc.add_paragraph(text).paragraph_format.first_line_indent = Mm(-5)
        result = self.report()
        self.assertEqual(result["contents"]["entry_paragraphs"], ["А2", "А3"])
        self.assertFalse(result["contents"]["word_field"])
        self.assertEqual([r["location"] for r in result["candidates"]], ["А4", "А5"])

    def test_field_in_content_control_needs_manual_review(self):
        control = OxmlElement("w:sdt")
        content = OxmlElement("w:sdtContent")
        field = OxmlElement("w:fldSimple")
        field.set(qn("w:instr"), " TOC ")
        control.append(content)
        content.append(OxmlElement("w:p"))
        content[0].append(field)
        self.doc._element.body.insert(0, control)
        result = self.report()["contents"]
        self.assertTrue(result["word_field"])
        self.assertTrue(result["in_content_control"])
        self.assertEqual(result["entry_paragraphs"], [])

    def test_auto_color_does_not_inherit_red(self):
        self.doc.styles["Normal"].font.color.rgb = RGBColor.from_string("FF0000")
        p = self.doc.add_paragraph("__________")
        color = OxmlElement("w:color")
        color.set(qn("w:val"), "auto")
        p.runs[0]._r.get_or_add_rPr().append(color)
        result = self.report()
        self.assertEqual(result["colored_lines"], [])
        self.assertEqual(result["paragraphs_with_unknowns"]["color"], 1)

    def test_table_contents_after_title(self):
        p = self.doc.add_paragraph("Титул")
        p.paragraph_format.first_line_indent = Mm(0)
        p.runs[0].font.size = Pt(12)
        self.doc.add_table(1, 1).cell(0, 0).text = "Исполнитель и руководитель"
        self.doc.add_section()
        self.doc.add_paragraph("Содержание")
        self.doc.add_table(5, 3).cell(0, 1).text = "Введение"
        self.doc.add_table(2, 1).cell(1, 0).text = "Другие данные"
        result = self.report()
        self.assertEqual(result["contents"]["tables"], [
            {"location": "Т2", "rows": 5, "marked": False}])
        record, = result["candidates"]
        self.assertNotIn("first_line_mm", record)
        self.assertEqual(record["samples"][0]["pt"], 12)

    def test_bold_observations_are_separate(self):
        style = self.doc.styles.add_style("Unnumbered section", WD_STYLE_TYPE.PARAGRAPH)
        style.base_style = self.doc.styles["Normal"]
        style.font.bold = True
        self.doc.add_paragraph("Содержание").runs[0].bold = True
        self.doc.add_paragraph("Введение", style)
        self.doc.add_paragraph("Заключение", style).runs[0].bold = False
        self.doc.add_paragraph("Термин в абзаце").runs[0].bold = True
        self.doc.add_table(1, 1).cell(0, 0).paragraphs[0].add_run("Введение").bold = True
        result = self.report()
        self.assertEqual(result["bold_headings"], ["А1", "А2"])
        self.assertEqual(result["candidate_count"], 0)

    def test_colored_lines_keep_repetitions_and_actual_rgb(self):
        style = self.doc.styles.add_style("Line", WD_STYLE_TYPE.CHARACTER)
        style.font.color.rgb = RGBColor.from_string("CF0000")
        p = self.doc.add_paragraph()
        p.add_run("________     ________", style)
        p.add_run("________", style)
        p.add_run("________", style).font.color.rgb = RGBColor.from_string("000000")
        p.add_run("[ФИО]", style)
        result = self.report()
        self.assertEqual(result["candidate_count"], 1)
        self.assertEqual(result["colored_lines"], [
            {"location": "А1", "run": 1, "rgb": "CF0000", "lines": 2},
            {"location": "А1", "run": 2, "rgb": "CF0000", "lines": 1}])

    def test_cli_chunks_and_invalid_input(self):
        for i in range(3):
            self.doc.add_paragraph(str(i)).runs[0].font.size = Pt(12)
        self.doc.save(self.path)
        cmd = [sys.executable, "-B", "-X", "utf8", str(ROOT / "scripts/inspect_docx.py"),
               str(self.path), "--limit", "2"]
        before = self.path.read_bytes()
        first = json.loads(subprocess.check_output(cmd))
        self.assertEqual(first["next_start"], 3)
        last = json.loads(subprocess.check_output(cmd + ["--start", "3"]))
        self.assertEqual(last["candidates"][0]["location"], "А3")
        self.assertIsNone(last["next_start"])
        self.assertEqual(before, self.path.read_bytes())
        self.path.write_bytes(b"not docx")
        failure = subprocess.run(cmd, capture_output=True)
        self.assertEqual(failure.returncode, 2)
        self.assertFalse(failure.stdout)
        self.assertEqual(self.path.read_bytes(), b"not docx")


if __name__ == "__main__":
    unittest.main()
