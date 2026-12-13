"""Проверка общих ресурсов и сборка трёх самодостаточных ZIP вне исходных каталогов."""
import argparse
import json
import re
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

SHARED = Path(__file__).resolve().parent
SKILLS = SHARED.parent
MATERIALS = SKILLS.parent / "materials"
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


def package(skill, output):
    base = output / (skill.name + ".zip")
    with ZipFile(base, "x", ZIP_DEFLATED) as archive:
        for folder in ("assets", "references", "scripts"):
            for path in sorted((skill / folder).rglob("*")):
                if path.suffix not in {".docx", ".json", ".md", ".py", ".png"} or not path.is_file():
                    continue
                dest = f"{skill.name}/{path.relative_to(skill).as_posix()}"
                if path.suffix == ".md":
                    archive.writestr(dest, path.read_text(encoding="utf-8").replace(
                        "../../materials/", "assets/materials/"))
                else:
                    archive.write(path, dest)
        body = (skill / "SKILL.md").read_text(encoding="utf-8")
        archive.writestr(f"{skill.name}/SKILL.md", body.replace("../../materials/", "assets/materials/"))
        archive.write(SHARED / "rules.json", f"{skill.name}/assets/rules.json")
        for path in sorted(MATERIALS.rglob("*")):
            if path.suffix in {".md", ".docx", ".pdf", ".png"} and path.is_file():
                archive.write(path, f"{skill.name}/assets/materials/{path.relative_to(MATERIALS).as_posix()}")
    return base


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="Новый каталог для ZIP. Без опции только проверка.")
    args = parser.parse_args()
    verify_rules()
    for name in NAMES:
        verify(SKILLS / name)
        print(f"{name} — ресурсы найдены.")
    if args.out:
        target = args.out.resolve()
        if SKILLS in target.parents or MATERIALS in target.parents:
            parser.error("Выберите отдельный каталог за пределами исходников навыков и материалов.")
        target.mkdir(parents=True, exist_ok=False)
        for name in NAMES:
            print(package(SKILLS / name, target))


if __name__ == "__main__":
    main()
