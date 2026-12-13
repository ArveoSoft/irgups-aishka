"""Локальный сбор наблюдений об оформлении DOCX без правок."""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.hyperlink import Hyperlink


ROOT = Path(__file__).resolve().parents[1]
RULES_PATH = ROOT / "assets" / "rules.json"
if not RULES_PATH.exists():
    RULES_PATH = ROOT.parent / "_shared" / "rules.json"
RULES = json.loads(RULES_PATH.read_text(encoding="utf-8"))


def style_chain(style):
    seen = set()
    while style is not None and style.style_id not in seen:
        seen.add(style.style_id)
        yield style
        style = style.base_style


def paragraphs(container, prefix=""):
    """Нумеруй таблицы и абзацы отдельно внутри каждого контейнера."""
    para_no = table_no = 0
    for block in container.iter_inner_content():
        if isinstance(block, Table):
            table_no += 1
            seen = set()
            for row_no, row in enumerate(block.rows, 1):
                for col_no, cell in enumerate(row.cells, 1 + row.grid_cols_before):
                    if cell._tc in seen:
                        continue
                    seen.add(cell._tc)
                    location = f"{prefix}Т{table_no}[{row_no},{col_no}]/"
                    yield from paragraphs(cell, location)
        else:
            para_no += 1
            if block.text.strip():
                yield f"{prefix}А{para_no}", bool(prefix), block


def runs(paragraph):
    for part in paragraph.iter_inner_content():
        if isinstance(part, Hyperlink):
            yield from part.runs
        else:
            yield part


def first(values):
    return next((value for value in values if value is not None), None)


def font_name(sources):
    # Для кириллицы важен hAnsi. Шрифты темы требуют отдельной сверки.
    for source in sources:
        props = source._element.find(qn("w:rPr"))
        if props is None:
            continue
        fonts = props.find(qn("w:rFonts"))
        if fonts is None:
            continue
        if fonts.get(qn("w:hAnsiTheme")) or fonts.get(qn("w:asciiTheme")):
            return None
        name = fonts.get(qn("w:hAnsi")) or fonts.get(qn("w:ascii"))
        if name:
            return name
    return None


def explicit_color(sources):
    for source in sources:
        color = source.font.color
        if color.type is not None:
            # Автоматические цвета и темы зависят от редактора.
            if color.theme_color is not None or color.rgb is None:
                return None
            return str(color.rgb)
    return None


def mm(length):
    return round(length.mm, 2) if length is not None else None


def observe(location, table, para, vnd):
    text_rule = RULES["text"]
    profile = text_rule["vnd" if vnd else "academic"]
    styles = list(style_chain(para.style))
    formats = [obj.paragraph_format for obj in [para, *styles]]
    spacing = first(fmt.line_spacing for fmt in formats)
    indent = first(fmt.first_line_indent for fmt in formats)
    record = {"location": location, "text": " ".join(para.text.split())[:64],
              "style": para.style.name if para.style else None}
    missing = set()
    if spacing is None:
        missing.add("spacing")
    elif hasattr(spacing, "pt"):
        record["spacing_pt"] = round(spacing.pt, 2)
    elif spacing not in profile["spacing"]:
        record["spacing_multiple"] = spacing
    if not table:
        if indent is None:
            missing.add("indent")
        elif abs(indent.mm - RULES["paragraph"]["first_line_mm"]) > 0.05:
            record["first_line_mm"] = mm(indent)

    sizes = profile["table_pt" if table else "pt"]
    # Одно наблюдение на сочетание свойств в абзаце.
    unusual = {}
    for index, run in enumerate(runs(para), 1):
        if not run.text.strip():
            continue
        sources = [run, *style_chain(run.style), *styles]
        name = font_name(sources)
        size = first(obj.font.size for obj in sources)
        rgb = explicit_color(sources)
        if rgb is None:
            missing.add("color")
        if name is None:
            missing.add("font")
        if size is None:
            missing.add("size")
        if ((name and name.casefold() != text_rule["font"].casefold())
                or (size is not None and size.pt not in sizes)
                or (rgb is not None and rgb != text_rule["rgb"])):
            pt = size.pt if size is not None else None
            unusual.setdefault((name, pt, rgb), {
                "run": index, "sample": run.text[:32], "font": name, "pt": pt, "rgb": rgb,
            })
    if unusual:
        record["samples"] = list(unusual.values())
    return record, missing


def inspect(path, *, vnd=False, start=1, limit=25):
    if path.suffix.lower() != ".docx":
        raise ValueError("Ожидается файл DOCX.")
    doc = Document(path)
    unknown = Counter()
    results = []
    total = candidates = 0
    for location, table, paragraph in paragraphs(doc):
        total += 1
        record, missing = observe(location, table, paragraph, vnd)
        unknown.update(missing)
        if not (record.keys() & {"spacing_pt", "spacing_multiple", "first_line_mm", "samples"}):
            continue
        candidates += 1
        if start <= candidates < start + limit:
            results.append(record)
    return {
        "profile": "ВНД" if vnd else "учебная или научная работа",
        "scope": "Наблюдения, требуют сверки с контекстом. Пагинация не проверена.",
        "sections_mm": [[mm(s.page_width), mm(s.page_height)] for s in doc.sections],
        "paragraphs_seen": total,
        "paragraphs_with_unknowns": dict(unknown),
        "candidate_count": candidates,
        "candidates": results,
        "next_start": start + limit if start + limit <= candidates else None,
    }


def positive(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("Укажите положительное целое число.")
    return number


def main():
    parser = argparse.ArgumentParser(description="Собрать наблюдения об оформлении DOCX без правок")
    parser.add_argument("file", type=Path)
    parser.add_argument("--vnd", action="store_true", help="внутренний нормативный документ")
    parser.add_argument("--start", type=positive, default=1, help="номер первого наблюдения")
    parser.add_argument("--limit", type=positive, default=25, help="размер выдачи")
    args = parser.parse_args()
    try:
        report = inspect(args.file, vnd=args.vnd, start=args.start, limit=args.limit)
    except Exception as error:
        print(f"Не удалось разобрать DOCX. Проверьте путь, формат и доступность файла. {error}",
              file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
