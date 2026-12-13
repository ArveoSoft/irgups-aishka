"""Сборка навыков по отдельности или в общем проекте. Без параметров только проверка."""
import argparse
import json
import re
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

SHARED = Path(__file__).resolve().parent
SKILLS = SHARED.parent
MATERIALS = SKILLS.parent / "materials"
REPO = SKILLS.parents[2]
NAMES = ["irgups-normocontrol-" + role for role in ("review", "guide", "create")]


def verify(skill):
    body = (skill / "SKILL.md").read_text(encoding="utf-8")
    if not body.startswith(f"---\nname: {skill.name}\ndescription: ") or len(body.splitlines()) >= 500:
        raise ValueError(f"{skill.name} — проверьте шапку и объём SKILL.md.")
    for target in re.findall(r"\]\(([^)#]+)", body):
        if not target.startswith("https://") and not (skill / target).is_file():
            raise ValueError(f"{skill.name} — отсутствует файл {target}.")
    index = (skill / "references/normy.md").read_text(encoding="utf-8")
    for filename in re.findall(r"`([^/ `]+\.md)`", index):
        if not (MATERIALS / "normocontrol" / filename).is_file():
            raise ValueError(f"{skill.name} — нет раздела {filename}.")


def verify_rules():
    rules = json.loads((SHARED / "rules.json").read_text(encoding="utf-8"))
    src = MATERIALS / "normocontrol"
    text = "\n".join(p.read_text(encoding="utf-8") for p in src.glob("*.md"))
    if rules["source"] not in text:
        raise ValueError("Сверьте номер положения с исходным документом.")
    for key, rule in rules.items():
        if key != "source" and not re.search(r"^(?:#+ )?" + re.escape(rule["section"]) + r"\s", text, re.M):
            raise ValueError(f"Не найден пункт для правила {key}.")


def write_skill(archive, skill, prefix=""):
    """Одна и та же автономная структура для отдельного ZIP и проекта."""
    root = prefix + skill.name
    for folder in ("assets", "references", "scripts"):
        for path in sorted((skill / folder).rglob("*")):
            if path.suffix not in {".docx", ".json", ".md", ".py", ".png"} or not path.is_file():
                continue
            dest = f"{root}/{path.relative_to(skill).as_posix()}"
            if path.suffix == ".md":
                archive.writestr(dest, path.read_text(encoding="utf-8").replace(
                    "../../materials/", "assets/materials/"))
            else:
                archive.write(path, dest)
    body = (skill / "SKILL.md").read_text(encoding="utf-8")
    archive.writestr(f"{root}/SKILL.md", body.replace("../../materials/", "assets/materials/"))
    archive.write(SHARED / "rules.json", f"{root}/assets/rules.json")
    for path in sorted(MATERIALS.rglob("*")):
        if path.suffix in {".md", ".docx", ".pdf", ".png"} and path.is_file():
            archive.write(path, f"{root}/assets/materials/{path.relative_to(MATERIALS).as_posix()}")


def package(skill, output):
    base = output / (skill.name + ".zip")
    with ZipFile(base, "x", ZIP_DEFLATED) as archive:
        write_skill(archive, skill)
    return base


def workspace(target):
    """Общий проект для DeepSeek Harness, Qwen Code и Kimi Code CLI."""
    target.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(target, "x", ZIP_DEFLATED) as archive:
        archive.write(REPO / "LICENSE", "IrGUPS/LICENSE")
        archive.write(SHARED / "workspace.md", "IrGUPS/README.md")
        archive.write(SHARED / "requirements.txt", "IrGUPS/requirements.txt")
        for name in NAMES:
            write_skill(archive, SKILLS / name, "IrGUPS/.agents/skills/")
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--out", type=Path, help="Новый каталог для трёх отдельных ZIP.")
    output.add_argument("--workspace", type=Path, metavar="FILE.zip",
                        help="Новый ZIP с проектом для DeepSeek Harness, Qwen Code и Kimi Code CLI.")
    args = parser.parse_args()
    verify_rules()
    for name in NAMES:
        verify(SKILLS / name)
        print(f"{name} — ресурсы найдены.")
    if not (args.out or args.workspace):
        return
    target = (args.out or args.workspace).resolve()
    if any(target.is_relative_to(root) for root in (SKILLS, MATERIALS)):
        parser.error("Выберите путь вне каталогов навыков и материалов.")
    if args.workspace:
        if target.suffix.lower() != ".zip" or target.exists():
            parser.error("Для --workspace укажите новый файл с расширением .zip.")
        print(workspace(target))
    else:
        target.mkdir(parents=True, exist_ok=False)
        for name in NAMES:
            print(package(SKILLS / name, target))


if __name__ == "__main__":
    main()
