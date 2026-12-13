"""Проверка поиска на материале, поставляемом с плагином."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from lookup import BASE, search


class LookupTests(unittest.TestCase):
    def test_exact_section(self):
        rows = search("section", "7.1.3")
        self.assertEqual(len(rows), 1)
        self.assertIn("кегль 12", rows[0]["preview"])
        self.assertEqual(len(search("section", "7.2.1")), 1)
        self.assertFalse(search("section", "7.2.100"))
        for section in ("1", "3.2", "7.1.2", "7.2.11", "9.2.6.1"):
            self.assertEqual(len(search("section", section)), 1, section)

    def test_department(self):
        by_name = search("department", "исизи")
        self.assertEqual(by_name, search("department", "420200"))
        self.assertEqual(len(by_name), 1)
        self.assertGreater(len(search("department", "транспорт")), 1)
        self.assertEqual(len(search("department", "560000")), 1)

    def test_normalization(self):
        self.assertIn("03-terminy.md", [m["file"] for m in search("text", "НОРМОКОНТРОЛЁР")])
        self.assertIn("06-04-soderzhanie.md", [m["file"] for m in search("text", "не более  10 страниц")])

    def test_routing_map(self):
        data = (ROOT / "references/normy.md").read_text(encoding="utf-8")
        for filename in re.findall(r"`([^/ `]+\.md)`", data):
            self.assertTrue((BASE / filename).is_file(), filename)

    def test_invalid_queries(self):
        for mode, query in (("text", " "), ("section", "6.*"), ("department", "")):
            with self.assertRaises(ValueError):
                search(mode, query)
