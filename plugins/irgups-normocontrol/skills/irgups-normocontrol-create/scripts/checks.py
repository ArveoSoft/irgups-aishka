"""Проверки готового комплекта. Номера листов берём из последнего экспорта."""
import re

from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph
from docx.text.run import Run

from layout import RULES

HEADINGS = ("Heading 1", "Heading 2", "Unnumbered section")


def properties(paragraph, run):
    """Прямые свойства фрагмента, затем стили знака и абзаца."""
    yield run._r
    for style in (run.style, paragraph.style):
        seen = set()
        while style is not None and style.style_id not in seen:
            seen.add(style.style_id)
            yield style.element
            style = style.base_style


def red_marks(doc):
    """Координаты каждого красного фрагмента, включая ячейки и колонтитулы."""
    roots = [("Текст", doc._element)]
    roots.extend((part.partname.rsplit("/", 1)[-1], part.element)
                 for part in doc.part.package.parts
                 if part.partname.startswith(("/word/footer", "/word/header")))
    for name, root in roots:
        for i, node in enumerate(root.iter(qn("w:p")), 1):
            p = Paragraph(node, doc)
            for j, r in enumerate(node.xpath("./w:r | ./w:hyperlink/w:r"), 1):
                run = Run(r, p)
                if not run.text.strip():
                    continue
                color = next((v for el in properties(p, run)
                              for v in el.xpath("w:rPr/w:color/@w:val")), "")
                if not re.fullmatch(r"[a-fA-F0-9]{6}", color):
                    continue
                red, green, blue = bytes.fromhex(color)
                if red >= 128 and red >= 2 * max(green, blue):
                    yield f"{name}, абз. {i}, фрагмент {j}, #{color.upper()}", run.text.strip()


def bold_headings(doc):
    for p in doc.paragraphs:
        if p.style.name not in HEADINGS and p.text.strip() != "Содержание":
            continue
        for run in p.runs:
            if not run.text.strip():
                continue
            bold = next((b for el in properties(p, run) for b in el.xpath("w:rPr/w:b")), None)
            if bold is not None and bold.val:
                yield p.text.replace("\n", " ")[:100]
                break


def contents_table(doc):
    return next((t for t in doc.tables
                 if t._tbl.xpath('w:tblPr/w:tblCaption[@w:val="Содержание"]')), None)


def entries(doc):
    table = contents_table(doc)
    if table is None:
        raise ValueError("Не найдена таблица содержания.")
    for row in table.rows:
        cells = row.cells
        name = " ".join(cell.text.strip() for i, cell in enumerate(cells[:-1])
                        if cell.text.strip() and (i == 0 or cell._tc is not cells[i-1]._tc))
        yield name, cells[-1].text.strip()


def compact(text):
    return "".join(text.casefold().replace("\u00ad", "").split())


def destinations(pdf):
    """Вложенные закладки PDF в порядке следования глав."""
    def walk(items):
        for item in items:
            if isinstance(item, list):
                yield from walk(item)
            else:
                index = pdf.get_destination_page_number(item)
                if index is not None and index >= 0:
                    yield compact(item.title), index + 1
    return list(walk(pdf.outline))


def contents_pages(doc, pages, outline=()):
    """Сверяем заголовки с текстом PDF. Не принимаем второй лист содержания за главу."""
    names = [name for name, _ in entries(doc)]
    targets = [compact(name) for name in names]
    # Закладки дают точные границы даже при совпадающих названиях.
    if outline and [name for name, _ in outline] == targets:
        return [(name, num if 2 < num <= len(pages) and goal in compact(pages[num-1]) else None)
                for name, (goal, num) in zip(names, outline)]
    result = []
    pos = 2
    for name, goal in zip(names, targets):
        found = None
        for index in range(pos, len(pages)):
            lines = [compact(line) for line in pages[index].splitlines() if line.strip()]
            if any(goal == "".join(lines[i:i+n]) for i in range(len(lines)) for n in range(1, 7)):
                found = index + 1
                pos = index
                break
        result.append((name, found))
    return result


def page_warnings(doc, pages, mapping):
    """Сравниваем видимые номера в содержании, кеш DOCX и найденные страницы."""
    rows = list(entries(doc))
    if [name for name, _ in rows] != [name for name, _ in mapping]:
        yield "Список заголовков изменился. Пересоберите таблицу содержания (п. 6.4)."
        return
    first = mapping[0][1] if mapping else None
    if not first:
        yield "Не определена граница содержания. Сверьте все номера вручную (п. 6.4)."
        return
    lines = [compact(line) for page in pages[1:first-1] for line in page.splitlines() if line.strip()]
    pos = 0
    for (name, cached), (_, number) in zip(rows, mapping):
        goal = compact(name)
        visible = None
        for i in range(pos, len(lines)):
            text = ""
            for j in range(i, len(lines)):
                text += lines[j]
                if text.startswith(goal) and text[len(goal):].isdigit():
                    visible, pos = text[len(goal):], j + 1
                    break
                if not goal.startswith(text):
                    break
            if visible:
                break
        if not number or visible != str(number) or cached != str(number):
            yield (f"П. 6.4, «{name}». В DOCX — {cached}, в содержании PDF — "
                   f"{visible or 'не определено'}, начало в PDF — {number or 'не определено'}. "
                   "Обновите поля и проверьте после экспорта.")


def frame_width(page):
    """Векторная рамка LibreOffice. При неизвестной трансформации пропускаем оценку."""
    width, height = float(page.mediabox.width), float(page.mediabox.height)
    stack, points = [], []
    stroke, transformed = None, False
    stream = page.get_contents()
    if stream is None:
        return None
    # В образце рамка отстоит от левого края на 20 мм, от остальных на 5 мм.
    mm = 72 / 25.4
    expected = (20 * mm, 5 * mm, width - 5 * mm, height - 5 * mm)
    for values, op in stream.operations:
        if op == b"q":
            stack.append((stroke, transformed))
        elif op == b"Q" and stack:
            stroke, transformed = stack.pop()
        elif op == b"cm":
            transformed = True
        elif op == b"w":
            stroke = float(values[0])
        elif op == b"m":
            points = [tuple(map(float, values))]
        elif op == b"l":
            points.append(tuple(map(float, values)))
        elif op == b"re":
            x, y, w, h = map(float, values)
            points = [(x, y), (x+w, y+h)]
        elif op in (b"S", b"s", b"n", b"f", b"f*", b"B", b"B*"):
            if op in (b"S", b"s") and points and not transformed:
                xs, ys = zip(*points)
                edges = (min(xs), min(ys), max(xs), max(ys))
                if all(abs(a - b) < 1 for a, b in zip(edges, expected)):
                    return stroke
            points = []
    return None


def frame_warnings(pdf):
    expected = RULES["frame"]["line_pt"]
    unknown, wrong = [], []
    for i, page in enumerate(pdf.pages, 1):
        if i == 1:
            continue
        width = frame_width(page)
        if width is None:
            unknown.append(str(i))
        elif abs(width-expected) > .01:
            wrong.append(f"{i} ({width:g} пт)")
    if wrong:
        yield f"П. 7.1.2. Проверьте рамку {expected:g} пт в PDF на с. " + ", ".join(wrong)
    if unknown:
        yield "Толщину рамки PDF нужно измерить вручную на с. " + ", ".join(unknown)
