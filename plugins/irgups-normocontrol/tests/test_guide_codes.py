import json
import re
import subprocess
import sys
import unittest
from pathlib import Path


PLUGIN = Path(__file__).resolve().parents[1]
REGULATION = PLUGIN / "materials" / "normocontrol"


class GuideCodesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        output = subprocess.check_output(
            [sys.executable, "-X", "utf8", "-B", str(PLUGIN / "normocontrol.py"), "guide", "codes"],
            encoding="utf-8",
        )
        cls.codes = json.loads(output)

    def test_graphic_codes_match_section_8_3(self):
        chapter = (REGULATION / "08-grafika.md").read_text(encoding="utf-8")
        section = chapter.split("\n8.3 ", 1)[1].split("\n8.4 ", 1)[0]
        scheme_types = re.findall(r"\b([А-ЯЁ]) – ([^,\n]+)", section)
        purposes = re.findall(r"([а-яё]+) \((\d+)\)", section)
        construction = re.findall(r"^([А-ЯЁ]{2}) – (.+?)[;.]$", section, re.MULTILINE)

        self.assertEqual(self.codes["scheme_types"], dict(scheme_types))
        self.assertEqual(self.codes["scheme_purposes"], {code: name for name, code in purposes})
        self.assertEqual(self.codes["construction_codes"], dict(construction))

    def test_title_page_codes_match_section_6_2(self):
        section = (REGULATION / "06-02-titul.md").read_text(encoding="utf-8")
        for field, pattern in [
            ("work_types", r"^- ([А-ЯЁ]+) [–-] (.+?)[;.]$"),
            ("document_codes", r"^([А-ЯЁ]+) – (.+?)[;.]$"),
        ]:
            with self.subTest(field=field):
                entries = re.findall(pattern, section, re.MULTILINE)
                expected = {code: name.replace("ё", "е") for code, name in entries}
                actual = {code: name.replace("ё", "е") for code, name in self.codes[field].items()}
                self.assertEqual(actual, expected)
