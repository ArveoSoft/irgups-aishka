import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import normocontrol


class NormocontrolSmokeTest(unittest.TestCase):
    def test_create_review_and_reference(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "sample.docx"
            normocontrol.create_template(path, work_type="КР", department_code="420200", title="Тест")
            self.assertTrue(path.is_file())
            report = normocontrol.review_docx(path, work_type="КР", department_code="420200")
            self.assertEqual(report["format"], ".docx")
            self.assertTrue(report["manual_review_required"])
            self.assertGreater(len(report["issues"]), 0)
            self.assertIn("420200", normocontrol.guide("departments"))
            self.assertIn("ГОСТ 2.104-2006", normocontrol.guide("standards")["standards"])

    def test_rejects_non_docx_output(self):
        with self.assertRaises(ValueError):
            normocontrol.create_template("bad.txt")


if __name__ == "__main__":
    unittest.main()
