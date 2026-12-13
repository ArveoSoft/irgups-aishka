"""Локальный поиск по материалам ИрГУПС. Показывает фрагмент и координаты источника."""
import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "assets" / "materials" / "normocontrol"
if not BASE.is_dir():
    BASE = ROOT.parent.parent / "materials" / "normocontrol"


def normal(text):
    return " ".join(text.casefold().replace("ё", "е").split())


def search(mode, query):
    needle = normal(query)
    if not needle:
        raise ValueError("Укажите поисковый запрос.")
    if mode == "section" and not re.fullmatch(r"[1-9](?:\.\d+)*", needle):
        raise ValueError("Нужен номер без точки в конце, например 7.1.3.")
    if not (BASE / "01-oblast.md").is_file():
        raise FileNotFoundError("Не найден локальный комплект положения.")
    files = [BASE / "prilozhenie-a.md"] if mode == "department" else sorted(BASE.glob("*.md"))
    matches, exact = [], []
    for path in files:
        if path.name.startswith(("00-", "README", "list-", "09-soglasovanie")):
            continue
        if mode == "section" and not path.name.startswith("0" + needle[0] + "-"):
            continue
        for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if line == "---" or line == "**Шаблоны DOCX**":
                break
            if line.startswith(("[", "![")) or not line.strip():
                continue
            row = {"file": path.name, "line": line_no, "preview": line[:500]}
            if mode == "department":
                fields = [normal(value) for value in line.strip("|").split("|")]
                if len(fields) != 3 or not re.fullmatch(r"\d{6}", fields[-1]):
                    continue
                if needle in fields:
                    exact.append(row)
            if mode == "section":
                if "." not in needle and not line.startswith("#"):
                    continue
                if re.match(r"^(?:#+ +)?" + re.escape(needle) + r"(?:\s|$)", line):
                    (matches if line.startswith("#") else exact).append(row)
            elif needle in normal(line):
                matches.append(row)
    return exact or matches


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    for option in ("section", "department", "text"):
        group.add_argument("--" + option)
    parser.add_argument("--start", type=int, default=1)
    args = parser.parse_args()
    mode = next(key for key in ("section", "department", "text") if getattr(args, key) is not None)
    try:
        if args.start < 1:
            raise ValueError("Начните с результата 1 или больше.")
        rows = search(mode, getattr(args, mode))
        index = args.start - 1
        print(json.dumps({"count": len(rows), "matches": rows[index:index+5],
                          "next_start": args.start + 5 if index + 5 < len(rows) else None},
                         ensure_ascii=False))
    except (ValueError, OSError) as exc:
        parser.exit(2, f"Ошибка поиска. {exc}\n")
