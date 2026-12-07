"""Заполнение именованных схем из DOCX раздела 9.2 положения ИрГУПС."""
import argparse
import json
import re
import sys
from pathlib import Path
from zipfile import BadZipFile

from docx import Document
from docx.opc.exceptions import PackageNotFoundError
from docx.oxml.ns import qn


FIELD = re.compile(r"\{([^{}]+)\}")
OPTION = re.compile(r"⟨([^⟨⟩]+)⟩")


def read_patterns(path):
    patterns = {}
    for paragraph in Document(path).paragraphs:
        for mark in paragraph._p.findall(qn("w:bookmarkStart")):
            name = mark.get(qn("w:name"), "")
            if name.startswith("ref_"):
                patterns[name[4:].replace("_", "-")] = paragraph.text
    if not patterns:
        raise ValueError("В документе нет схем библиографических записей")
    return patterns


def format_record(patterns, record):
    if not isinstance(record, dict) or set(record) != {"variant", "fields"}:
        raise ValueError("Укажите variant и объект fields")
    variant, fields = record["variant"], record["fields"]
    if not isinstance(variant, str) or variant not in patterns:
        raise ValueError(f"Неизвестный вариант {variant!r}")
    if not isinstance(fields, dict) or any(
        not isinstance(value, str) or not value.strip() for value in fields.values()
    ):
        raise ValueError("Значения fields должны быть непустыми строками")
    pattern = patterns[variant]
    unexpected = fields.keys() - set(FIELD.findall(pattern))
    if unexpected:
        raise ValueError("Лишние поля: " + ", ".join(sorted(unexpected)))

    def optional(match):
        fragment = match[1]
        return fragment if any(key in fields for key in FIELD.findall(fragment)) else ""

    pattern = OPTION.sub(optional, pattern)
    missing = set(FIELD.findall(pattern)) - fields.keys()
    if missing:
        raise ValueError("Для выбранной схемы нужны поля: " + ", ".join(sorted(missing)))

    def substitute(match):
        value = fields[match[1]].strip()
        # Не дублируем точку на стыке инициалов или сокращения и следующей области.
        if match[2] and not value.endswith((".", "!", "?", "…")):
            return value + "."
        return value

    return re.sub(r"\{([^{}]+)\}(\.?)", substitute, pattern)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("template", type=Path, help="DOCX с примерами одного семейства")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--list", action="store_true", help="показать варианты и поля")
    group.add_argument("--input", type=Path, help="JSON с одной записью или массивом записей")
    args = parser.parse_args()
    try:
        patterns = read_patterns(args.template)
        if args.list:
            print(json.dumps(patterns, ensure_ascii=False, indent=2))
            return
        data = json.loads(args.input.read_text(encoding="utf-8-sig"))
        records = data if isinstance(data, list) else [data]
        if not records:
            raise ValueError("Список записей пуст")
        lines = []
        for index, record in enumerate(records, 1):
            try:
                lines.append(format_record(patterns, record))
            except ValueError as exc:
                raise ValueError(f"Запись {index}. {exc}") from exc
        print("\n".join(lines))
    except (OSError, ValueError, BadZipFile, PackageNotFoundError) as exc:
        parser.exit(2, f"Ошибка: {exc}\n")


if __name__ == "__main__":
    main()
