"""Шаблоны титула, поля Word, колонтитулы и размеры разделов."""
import json
import re
from copy import deepcopy
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH as Align
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor
from docx.text.paragraph import Paragraph

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
MATERIALS = ASSETS / "materials"
if not MATERIALS.is_dir():
    MATERIALS = ROOT.parent.parent / "materials"
REFS = MATERIALS / "references"
RULE_FILE = ASSETS / "rules.json"
if not RULE_FILE.exists():
    RULE_FILE = ROOT.parent / "_shared" / "rules.json"
RULES = json.loads(RULE_FILE.read_text(encoding="utf-8"))
TEXT = RULES["text"]
PROFILE = TEXT["academic"]
GAP = re.compile(r"\[\[([^\[\]\n]+)\]\]")
TITLES = {
    "КР": ("kursovaya", "Курсовая работа"),
    "КП": ("kursovaya", "Курсовой проект"),
    "ДП": ("diplomny-proekt", "Дипломный проект"),
    "ДР": ("diplomny-proekt", "Дипломная работа"),
    "МД": ("diplomny-proekt", "Магистерская диссертация"),
    "ЛР": ("laboratornaya", "Отчёт по лабораторной работе"),
    "РГР": ("raschetno-graficheskaya", "Расчётно-графическая работа"),
    "К": ("laboratornaya", "Контрольная работа"),
    "Р": ("laboratornaya", "Реферат"),
    "ПП": ("praktika", "Отчёт по производственной практике"),
    "УП": ("praktika", "Отчёт по учебной практике"),
    "ОП": ("praktika", "Отчёт по преддипломной практике"),
}


def xml(tag, **attrs):
    element = OxmlElement("w:" + tag)
    for name, value in attrs.items():
        element.set(qn("w:" + name), str(value))
    return element


def field(p, code, cached):
    p.add_run()._r.append(xml("fldChar", fldCharType="begin"))
    instr = xml("instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = f" {code} "
    p.add_run()._r.append(instr)
    p.add_run()._r.append(xml("fldChar", fldCharType="separate"))
    p.add_run(str(cached))
    p.add_run()._r.append(xml("fldChar", fldCharType="end"))


def rich(p, value, size=None, bold=None):
    """Только двойные скобки обозначают пропуск. Ссылки [1] сохраняются."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Вместо пустой строки задайте поле [[что требуется]].")
    rest = GAP.sub("", value)
    if "[[" in rest or "]]" in rest:
        raise ValueError("Проверьте парные скобки в поле [[Название]].")
    for i, part in enumerate(GAP.split(value)):
        if not part:
            continue
        run = p.add_run("[" + part + "]" if i % 2 else part)
        if i % 2:
            run.font.color.rgb = RGBColor.from_string("FF0000")
        if size:
            run.font.size = Pt(size)
        if bold is not None:
            run.bold = bold


def token(meta, key, label):
    value = meta.get(key)
    return str(value).strip() if value is not None and str(value).strip() else f"[[{label}]]"


def designation(meta):
    if meta.get("designation"):
        return meta["designation"]
    fields = [meta["type"], token(meta, "code", "код"), token(meta, "program", "направление")]
    if meta["type"] in ("ДП", "ДР", "МД"):
        fields.append(token(meta, "number", "номер") + "-" + token(meta, "year", "год"))
    fields.append(token(meta, "document", "шифр документа"))
    return ".".join(fields)


def signature_line(date=None):
    """Места для собственноручного заполнения печатаются чёрным."""
    date = str(date or "").strip()
    if not date or date == "[[Дата]]":
        date = "__________"
    return date + "     __________\n     (дата)            (подпись)"


def fill_title(meta, code):
    template, label = TITLES[meta["type"]]
    title = Document(REFS / "title" / (template + ".docx"))
    faculty, department = title.paragraphs[4:6]
    for p, text in [
        (faculty, token(meta, "faculty", "Факультет или институт")),
        (department, token(meta, "department", "Кафедра")),
        (title.paragraphs[-3], token(meta, "topic", "Тема")),
        (title.paragraphs[-2], label),
        (title.paragraphs[-1], code),
    ]:
        rich(p.clear(), text)
    if template in ("kursovaya", "diplomny-proekt"):
        approval = title.paragraphs[6]
        if meta.get("approval", meta["type"] != "КП"):
            rich(approval.clear(), "К ЗАЩИТЕ ДОПУСКАЮ\nЗав. кафедрой "
                 + token(meta, "head", "ФИО") + "\n"
                 + signature_line(meta.get("approval_date")), size=PROFILE["pt"][0])
        else:
            approval._p.getparent().remove(approval._p)
    student = ("Исполнитель\nСтудент гр. " + token(meta, "group", "группа") + "\n"
               + token(meta, "student", "ФИО студента") + "\n"
               + signature_line(meta.get("student_date")))
    supervisor = ("Руководитель\n" + token(meta, "supervisor", "Должность и ФИО")
                  + "\n" + signature_line(meta.get("supervisor_date")))
    left, right = title.tables[0].rows[0].cells
    if template == "diplomny-proekt":
        extra = meta.get("approvals") or "Нормоконтролёр\n[[ФИО]]\n[[Дата]]     [[Подпись]]"
        extra = re.sub(r"\[\[Дата\]\][ \t]*\[\[Подпись\]\]", signature_line(), extra)
        extra = extra.replace("[[Подпись]]", "__________").replace("[[Дата]]", "__________")
        entries = [extra, supervisor + "\n\n" + student]
    else:
        entries = [student, supervisor]
    for cell, entry in zip((left, right), entries):
        rich(cell.paragraphs[0].clear(), entry)
    return title


def init_document(meta):
    code = designation(meta)
    title = fill_title(meta, code)
    doc = Document(REFS / "contents" / "tablichnoe.docx")
    doc.core_properties.author = ""
    doc.core_properties.last_modified_by = ""
    doc.core_properties.title = str(meta.get("topic") or TITLES[meta["type"]][1])
    # Сохраняем заголовок и таблицу образца. Вставляем титул перед ними.
    heading = doc.paragraphs[0]
    for run in heading.runs:
        run.bold = run.font.cs_bold = False
    heading.paragraph_format.keep_with_next = True
    heading.paragraph_format.space_after = Pt(14)
    boundary = heading.insert_paragraph_before()
    sec = doc.sections[0]
    for header in (sec.header, sec.first_page_header):
        for rect in header._element.iter("{urn:schemas-microsoft-com:vml}rect"):
            if rect.get("id") == "PageFrame":
                rect.set("strokeweight", f"{RULES['frame']['line_pt']:g}pt")
    for footer in (sec.footer, sec.first_page_footer):
        for elem in footer._element.iter(qn("w:p")):
            p = Paragraph(elem, footer)
            if p.text == "[всего]":
                field(p.clear(), "NUMPAGES", "—")
            elif "[" in p.text:
                value = (p.text.replace("[Обозначение документа]", code)
                         .replace("[Название работы]", token(meta, "topic", "Тема"))
                         .replace("[группа]", token(meta, "group", "группа")))
                rich(p.clear(), value, 9)
    # Отдельный раздел титула без рамки, с собственным колонтитулом.
    for item in title._element.body:
        if item.tag != qn("w:sectPr"):
            boundary._p.addprevious(deepcopy(item))
    boundary.paragraph_format.line_spacing = Pt(1)
    props = deepcopy(title.sections[0]._sectPr)
    for elem in props.xpath("./w:headerReference|./w:footerReference|./w:pgNumType"):
        props.remove(elem)
    boundary._p.get_or_add_pPr().append(props)
    first = doc.sections[0].first_page_footer
    first.is_linked_to_previous = False
    city = first.paragraphs[0]
    city.alignment = Align.CENTER
    rich(city, token(meta, "city", "Город") + " " + token(meta, "year", "год"))
    unnumbered = doc.styles.add_style("Unnumbered section", WD_STYLE_TYPE.PARAGRAPH)
    unnumbered.base_style = doc.styles["Normal"]
    unnumbered.element.get_or_add_pPr().append(xml("outlineLvl", val=0))
    for name in ("Normal", "Heading 1", "Heading 2", "Unnumbered section"):
        style = doc.styles[name]
        rpr = style.element.get_or_add_rPr()
        for elem in rpr.xpath("w:rFonts|w:color"):
            rpr.remove(elem)
        style.font.name = TEXT["font"]
        style.font.size = Pt(PROFILE["pt"][0])
        style.font.color.rgb = RGBColor.from_string(TEXT["rgb"])
        style.paragraph_format.line_spacing = PROFILE["spacing"][0]
        if name != "Normal":
            style.font.bold = style.font.cs_bold = False
            style.paragraph_format.space_after = Pt(14)
            style.element.get_or_add_pPr().insert_element_before(
                xml("suppressAutoHyphens"), "w:spacing", "w:ind", "w:outlineLvl")

    settings = doc.settings.element
    for update in settings.xpath("w:updateFields"):
        settings.remove(update)
    settings.append(xml("updateFields", val="true"))
    return doc


def switch_sheet(doc, sheet):
    """Изменение ориентации с собственной рамкой и непрерывной нумерацией."""
    size = {"A4": (210, 297), "A4-landscape": (297, 210),
            "A3": (297, 420), "A3-landscape": (420, 297)}
    if sheet not in size:
        raise ValueError(f"Недоступный формат листа {sheet}")
    width, height = size[sheet]
    prior = doc.sections[-1]
    header = deepcopy(prior.header._element)
    footer = deepcopy(prior.footer._element)
    section = doc.add_section()
    section.different_first_page_header_footer = False
    for e in section._sectPr.xpath("w:pgNumType"):
        section._sectPr.remove(e)
    section.orientation = WD_ORIENT.LANDSCAPE if width > height else WD_ORIENT.PORTRAIT
    section.page_width, section.page_height = Mm(width), Mm(height)
    section.bottom_margin = Mm(26)
    for target, source in ((section.header, header), (section.footer, footer)):
        target.is_linked_to_previous = False
        target._element[:] = list(source)
    for rect in section.header._element.iter("{urn:schemas-microsoft-com:vml}rect"):
        style = re.sub(r"width:[\d.]+pt", f"width:{Mm(width-25).pt:.4f}pt", rect.get("style"))
        rect.set("style", re.sub(r"height:[\d.]+pt", f"height:{Mm(height-10).pt:.4f}pt", style))
    if width != 210:
        section.footer.tables[0].alignment = 2
