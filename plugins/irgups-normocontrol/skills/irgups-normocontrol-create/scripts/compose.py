"""Сборка редактируемых разделов, таблиц, формул и ссылок."""
import io
import json
from functools import lru_cache
import re
import subprocess
from collections import Counter
from copy import deepcopy

from docx import Document
from docx.enum.table import WD_ROW_HEIGHT_RULE
from docx.enum.text import WD_TAB_ALIGNMENT as Tab
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt

from bibliography import format_record, read_patterns
from layout import Align, PROFILE, REFS, RULES, field, init_document, rich, switch_sheet, xml

REF = re.compile(r"\{\{([A-Za-z][A-Za-z0-9_]{0,30})\}\}")
OBJECTS = {"table": "Таблица", "figure": "Рисунок", "formula": "Формула", "source": "Источник"}
LETTERS = "АБВГДЕЖИКЛМНПРСТУФХЦШЩЭЮЯ"
INDENT = Mm(RULES["paragraph"]["first_line_mm"])


@lru_cache(maxsize=1)
def pandoc_api():
    empty = subprocess.check_output(["pandoc", "-f", "markdown", "-t", "json"], input=b"", timeout=15)
    return json.loads(empty)["pandoc-api-version"]


def equation(expression):
    if not isinstance(expression, str) or not expression.strip() or "[[" in expression:
        raise ValueError("Для неизвестной формулы вставьте текстовое поле [[Формула]].")
    if any(c in expression for c in r"\^_{}"):
        if "$" in expression or "\n" in expression:
            raise ValueError("Укажите одну формулу LaTeX без ограничителей.")
        # Передаём единственный узел Math, не разбирая произвольную разметку и ссылки.
        node = {"t": "Math", "c": [{"t": "InlineMath"}, expression]}
        payload = {"pandoc-api-version": pandoc_api(), "meta": {},
                   "blocks": [{"t": "Para", "c": [node]}]}
        result = subprocess.run(["pandoc", "-f", "json", "-t", "docx"],
                                input=json.dumps(payload).encode(),
                                capture_output=True, check=True, timeout=30)
        math = Document(io.BytesIO(result.stdout))._element.xpath(".//m:oMath")
        if len(math) != 1 or result.stderr:
            raise ValueError("Проверьте синтаксис формулы LaTeX и поддержку OMML в Pandoc.")
        return deepcopy(math[0])
    math = OxmlElement("m:oMath")
    run = OxmlElement("m:r")
    text = OxmlElement("m:t")
    text.text = expression
    run.append(text)
    math.append(run)
    return math


def number_headings(doc):
    root = doc.part.numbering_part.element
    abstract_id = max(map(int, root.xpath("w:abstractNum/@w:abstractNumId")), default=-1) + 1
    num_id = max(map(int, root.xpath("w:num/@w:numId")), default=0) + 1
    abstract = xml("abstractNum", abstractNumId=abstract_id)
    abstract.append(xml("multiLevelType", val="multilevel"))
    for i, pattern in enumerate(("%1", "%1.%2")):
        lvl = xml("lvl", ilvl=i)
        lvl.extend([xml("start", val=1), xml("numFmt", val="decimal"),
                    xml("pStyle", val=f"Heading{i+1}"), xml("suff", val="space"),
                    xml("lvlText", val=pattern), xml("lvlJc", val="left")])
        props = xml("pPr")
        props.append(xml("ind", left=0, firstLine=INDENT.twips))
        lvl.append(props)
        fonts = xml("rPr")
        fonts.extend([xml("b", val=0), xml("bCs", val=0)])
        lvl.append(fonts)
        abstract.append(lvl)
    root.insert_element_before(abstract, "w:num")
    num = xml("num", numId=num_id)
    num.append(xml("abstractNumId", val=abstract_id))
    root.append(num)
    return num_id


def contents(doc, entries):
    """Заполняем копии строк приложения Г, сохраняя скрытую сетку образца."""
    table = doc.tables[1]  # После таблицы подписей на титуле.
    table._tbl.tblPr.append(xml("tblCaption", val="Содержание"))
    prototypes = list(table._tbl.tr_lst)
    for row in prototypes:
        table._tbl.remove(row)
    # Начало номера на 10 мм от края текста. Длинные номера не должны переноситься.
    longest = max(len(number) for number, _ in entries)
    width = Mm(10 + max(9, longest * 3))
    total = sum(col.width for col in table.columns)
    widths = (width, total - width - table.columns[2].width, table.columns[2].width)
    for column, size in zip(table.columns, widths):
        column.width = size
    for i, (number, name) in enumerate(entries):
        prototype = prototypes[2 if "." in number else 1 if number else 0]
        table._tbl.append(deepcopy(prototype))
        row = table.rows[-1]
        left, middle, right = row.cells
        for cell, size in zip((left, middle, right), widths):
            cell.width = size
            cell.paragraphs[0].clear()
        if number:
            num = left.paragraphs[0]
            num.alignment = Align.LEFT
            num.paragraph_format.left_indent = INDENT
            rich(num, number, bold=False)
        if not number and name not in ("Введение", "Аннотация"):
            # Заключение, список источников и приложения начинаются под номером.
            p = left.merge(middle).paragraphs[0]
            p.alignment = Align.LEFT
            p.paragraph_format.left_indent = INDENT
        else:
            p = middle.paragraphs[0]
        rich(p, name, bold=False)
        field(right.paragraphs[0], f"PAGEREF chapter{i}", "—")


def source_text(item):
    if isinstance(item, str):
        return item
    if not isinstance(item, dict) or set(item) != {"family", "variant", "fields"}:
        raise ValueError("Для записи укажите family, variant и fields.")
    family = item["family"]
    if not re.fullmatch(r"[a-z-]+", family):
        raise ValueError("Укажите имя семейства библиографии без пути.")
    patterns = read_patterns(REFS / "bibliography" / (family + ".docx"))
    return format_record(patterns, {"variant": item["variant"], "fields": item["fields"]})


def chapters(data):
    def blocks(key, gap):
        value = data.get(key) or [f"[[{gap}]]"]
        if not isinstance(value, list):
            raise ValueError(f"{key} должен быть массивом.")
        return value

    result = []
    if data.get("abstract"):
        result.append(("Аннотация", 3, blocks("abstract", "Аннотация"), "A4", ""))
    result.append(("Введение", 3, blocks("intro", "Введение"), "A4", ""))
    for section in data.get("sections") or [{"title": "[[Название раздела]]"}]:
        level = section.get("level", 1)
        if level not in (1, 2) or (level == 2 and result[-1][1] == 3):
            raise ValueError("Начните с раздела уровня 1. Для подраздела используйте 2.")
        result.append((section["title"], level, section.get("blocks") or ["[[Текст раздела]]"],
                       section.get("sheet", "A4"), ""))
    result.append(("Заключение", 3, blocks("conclusion", "Выводы по задачам"), "A4", ""))
    sources = [{"source": source_text(s), "id": f"source{i}"}
               for i, s in enumerate(blocks("sources", "Библиографическая запись"), 1)]
    result.append(("Список использованных источников", 3, sources, "A4", ""))
    for i, app in enumerate(data.get("appendices", [])):
        if i >= len(LETTERS):
            raise ValueError("Для дополнительных приложений сверьте алфавит по п. 7.10.5.")
        letter = LETTERS[i]
        name = "Приложение " + letter
        if app.get("title"):
            name += "\n" + app["title"]
        result.append((name, 3, app.get("blocks") or ["[[Материал приложения]]"],
                       app.get("sheet", "A4"), letter))
    return result


def catalog(parts):
    labels, counts = {}, Counter()
    for _, _, blocks, _, letter in parts:
        if not isinstance(blocks, list):
            raise ValueError("Поле blocks должно быть массивом.")
        for block in blocks:
            if isinstance(block, str):
                continue
            kinds = [key for key in OBJECTS if key in block]
            if len(kinds) != 1:
                raise ValueError("В блоке нужен ровно один объект.")
            kind = kinds[0]
            key = kind + letter
            counts[key] += 1
            name = block.get("id", kind + str(len(labels) + 1) if letter else kind + str(counts[key]))
            if not REF.fullmatch("{{" + name + "}}") or name in labels:
                raise ValueError(f"Недопустимый или повторный id объекта {name}.")
            block["id"] = name
            prefix = letter + "." if letter else ""
            labels[name] = (len(labels) + 1, kind, key, prefix, counts[key])
    return labels


def add_text(p, value, labels, size=None):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Обозначьте пустое поле через [[Название]].")
    for i, part in enumerate(REF.split(value)):
        if i % 2:
            if part not in labels:
                raise ValueError(f"Ссылка на неизвестный объект {part}.")
            ident, _, _, prefix, number = labels[part]
            field(p, f"REF obj{ident}", f"{prefix}{number}")
        elif part.strip():
            rich(p, part, size)
        elif part:
            p.add_run(part)


def add_number(p, label):
    ident, _, seq, prefix, number = label
    p._p.append(xml("bookmarkStart", id=ident, name=f"obj{ident}"))
    if prefix:
        p.add_run(prefix)
    field(p, "SEQ " + seq, number)
    p._p.append(xml("bookmarkEnd", id=ident))


def add_table(doc, rows, labels):
    if not isinstance(rows, list) or not rows or not all(isinstance(row, list) and row and len(row) == len(rows[0]) for row in rows):
        raise ValueError("Нужна прямоугольная таблица с заголовками.")
    table = doc.add_table(rows=len(rows), cols=len(rows[0]), style="Table Grid")
    table.rows[0]._tr.get_or_add_trPr().append(xml("tblHeader"))
    for row, values in zip(table.rows, rows):
        row.height_rule = WD_ROW_HEIGHT_RULE.AT_LEAST
        row.height = Mm(RULES["table"]["min_row_mm"])
        for cell, value in zip(row.cells, values):
            add_text(cell.paragraphs[0], str(value) if value is not None and str(value).strip() else "[[Данные]]",
                     labels, PROFILE["table_pt"][-1])


def add_block(doc, block, labels, folder):
    p = doc.add_paragraph()
    if isinstance(block, str):
        p.paragraph_format.first_line_indent = INDENT
        add_text(p, block, labels)
        return
    label = labels[block["id"]]
    kind = label[1]
    value = block[kind]
    if kind == "source":
        add_number(p, label)
        p.add_run(" ")
        rich(p, value)
    elif kind == "formula":
        fmt = p.paragraph_format
        width = doc.sections[-1].page_width - doc.sections[-1].left_margin - doc.sections[-1].right_margin
        fmt.tab_stops.add_tab_stop(int(width / 2), Tab.CENTER)
        fmt.tab_stops.add_tab_stop(width, Tab.RIGHT)
        p.add_run("\t")
        p._p.append(equation(value))
        p.add_run("\t(")
        add_number(p, label)
        p.add_run(")")
    else:
        if kind == "figure":
            path = (folder / value).resolve()
            if folder not in path.parents or path.suffix.lower() not in (".png", ".jpg", ".jpeg"):
                raise ValueError("Для рисунка укажите локальное изображение PNG или JPEG рядом с JSON.")
            p.alignment = Align.CENTER
            p.paragraph_format.keep_with_next = True
            p.add_run().add_picture(str(path), width=Mm(145))
            p = doc.add_paragraph()
            p.alignment = Align.CENTER
        p.add_run(OBJECTS[kind] + " ")
        add_number(p, label)
        if block.get("caption"):
            rich(p, " – " + block["caption"])
        if kind == "table":
            p.paragraph_format.keep_with_next = True
            add_table(doc, value, labels)


def compose(data, folder):
    parts = chapters(data)
    labels = catalog(parts)
    doc = init_document(data["meta"])
    numbering = number_headings(doc)
    entries = []
    section = sub = 0
    for name, level, *_ in parts:
        if level == 1:
            section, sub = section + 1, 0
        if level == 2:
            sub += 1
        number = {1: str(section), 2: f"{section}.{sub}", 3: ""}[level]
        entries.append((number, name.replace("\n", " ")))
    contents(doc, entries)
    sheet = "A4"
    for i, (name, level, blocks, page, _) in enumerate(parts):
        changed = page != sheet
        if changed:
            switch_sheet(doc, page)
            sheet = page
        p = doc.add_paragraph(style="Unnumbered section" if level == 3 else f"Heading {level}")
        p.paragraph_format.page_break_before = not changed and level != 2
        p.paragraph_format.keep_with_next = True
        p.paragraph_format.space_before = Pt(0)
        if level == 3:
            p.alignment = Align.CENTER
        else:
            num = p._p.get_or_add_pPr().get_or_add_numPr()
            num.get_or_add_ilvl().val = level - 1
            num.get_or_add_numId().val = numbering
        mark = len(labels) + i + 1
        p._p.append(xml("bookmarkStart", id=mark, name=f"chapter{i}"))
        rich(p, name, bold=False)
        p._p.append(xml("bookmarkEnd", id=mark))
        for block in blocks:
            add_block(doc, block, labels, folder)
    return doc
