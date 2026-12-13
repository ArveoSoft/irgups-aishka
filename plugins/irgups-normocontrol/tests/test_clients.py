"""Проверки установки без сети, API-ключей и пользовательских документов."""
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

PLUGIN = Path(__file__).resolve().parents[1]
SKILLS = PLUGIN / "skills"
SHARED = SKILLS / "_shared"
NAMES = {"irgups-normocontrol-" + role for role in ("review", "guide", "create")}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def run_python(script, *args, cwd, check=True):
    return subprocess.run(
        [sys.executable, "-B", "-X", "utf8", script, *args],
        cwd=cwd, check=check, capture_output=True, encoding="utf-8",
    )


class ClientTest(unittest.TestCase):
    def test_native_plugins(self):
        base = read_json(PLUGIN / ".claude-plugin/plugin.json")
        qwen = read_json(PLUGIN / "qwen-extension.json")
        kimi = read_json(PLUGIN / "kimi.plugin.json")
        for manifest in (qwen, kimi):
            self.assertEqual(manifest["name"], base["name"])
            self.assertEqual(manifest["version"], base["version"])
        skills = PLUGIN / qwen["skills"]
        self.assertEqual(skills, SKILLS)
        self.assertEqual({p.parent.name for p in skills.glob("*/SKILL.md")}, NAMES)
        # Kimi также регистрирует отдельные .md, если передать весь каталог skills.
        self.assertCountEqual(kimi["skills"], [f"./skills/{name}" for name in NAMES])
        market = PLUGIN.parents[1] / "kimi-marketplace.json"
        catalog = read_json(market)
        self.assertEqual(catalog["version"], "2")
        entries = [item for item in catalog["plugins"] if item["id"] == kimi["name"]]
        self.assertEqual(len(entries), 1)
        self.assertEqual(market.parent / entries[0]["source"], PLUGIN)

    def test_workspace_outside_repository(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target = root / "dist/IrGUPS.zip"
            run_python(SHARED / "package_skills.py", "--workspace", target, cwd=root)
            with ZipFile(target) as archive:
                files = archive.namelist()
                self.assertEqual(len(files), len(set(files)))
                for path in files:
                    self.assertTrue(path.startswith("IrGUPS/"))
                    self.assertFalse({"..", "__pycache__", "tests", ".git"} & set(Path(path).parts))
                archive.extractall(root)
            project = root / "IrGUPS"
            self.assertTrue((project / "README.md").is_file())
            self.assertEqual((project / "requirements.txt").read_bytes(),
                             (SHARED / "requirements.txt").read_bytes())
            skills = project / ".agents/skills"
            self.assertEqual({p.name for p in skills.iterdir()}, NAMES)
            for skill in skills.iterdir():
                with self.subTest(skill=skill.name):
                    body = (skill / "SKILL.md").read_text(encoding="utf-8")
                    self.assertTrue(body.startswith(f"---\nname: {skill.name}\n"))
                    for link in re.findall(r"\]\(([^)#]+)", body):
                        if not link.startswith("https://"):
                            path = (skill / link).resolve()
                            self.assertTrue(path.is_relative_to(skill.resolve()) and path.is_file(), link)
                    for path in (skill / "references").glob("*.md"):
                        self.assertNotIn("../../materials/", path.read_text(encoding="utf-8"))
                    assets = skill / "assets"
                    self.assertEqual(read_json(assets / "rules.json"), read_json(SHARED / "rules.json"))
                    self.assertTrue((assets / "materials/normocontrol/Normokontrol.pdf").is_file())
                    self.assertTrue(any((assets / "materials/references/title").glob("*.docx")))
            guide = skills / "irgups-normocontrol-guide"
            result = run_python("scripts/lookup.py", "--department", "ИСиЗИ", cwd=guide)
            self.assertIn("420200", json.loads(result.stdout)["matches"][0]["preview"])

    def test_individual_archives_remain_standalone(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "individual"
            run_python(SHARED / "package_skills.py", "--out", output, cwd=temp)
            self.assertEqual({p.name for p in output.iterdir()}, {f"{name}.zip" for name in NAMES})
            for name in NAMES:
                with self.subTest(skill=name), ZipFile(output / f"{name}.zip") as archive:
                    self.assertTrue(all(path.startswith(name + "/") for path in archive.namelist()))
                    self.assertIn(f"{name}/assets/rules.json", archive.namelist())
                    self.assertIn(f"{name}/assets/materials/normocontrol/Normokontrol.pdf", archive.namelist())
                    self.assertNotIn(b"../../materials/", archive.read(f"{name}/SKILL.md"))

    def test_workspace_preserves_existing_files(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "existing.zip"
            target.write_bytes(b"original")
            for args in (("--workspace", target), ("--workspace", "file.docx"),
                         ("--workspace", "project.zip", "--out", "skills")):
                with self.subTest(args=args):
                    result = run_python(SHARED / "package_skills.py", *args, cwd=temp, check=False)
                    self.assertEqual(result.returncode, 2)
            self.assertEqual(target.read_bytes(), b"original")
            self.assertEqual(list(Path(temp).iterdir()), [target])


if __name__ == "__main__":
    unittest.main()
