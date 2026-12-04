"""DOCX-only normocontrol review and template generation tools."""
import argparse
import json
import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt

try:
    from knowledge import (APPENDIX_LETTERS, DEPARTMENTS, DOCUMENT_CODES, OPTIONAL_ELEMENTS,
                           REQUIRED_ELEMENTS, SCHEME_PURPOSES, SCHEME_TYPES, STANDARDS,
                           WORK_TYPES, CONSTRUCTION_CODES)
except ImportError:  # package-style import
    from .knowledge import (APPENDIX_LETTERS, DEPARTMENTS, DOCUMENT_CODES, OPTIONAL_ELEMENTS,
                            REQUIRED_ELEMENTS, SCHEME_PURPOSES, SCHEME_TYPES, STANDARDS,
                            WORK_TYPES, CONSTRUCTION_CODES)

REGULATION = "Положение №П.440300.05.4.092-2017"


def _issue(code, location, message, fix, severity="warning"):
    return {"severity": severity, "code": code, "location": location, "message": message, "suggested_fix": fix}


def review_docx(path, work_type=None, department_code=None):
    """Run best-effort structural/style checks on a DOCX. Visual checks are explicitly flagged."""
    path = Path(path)
    if path.suffix.lower() != ".docx":
        raise ValueError("Поддерживается только формат .docx")
    doc = Document(str(path))
    issues = []
    paragraphs = [p for p in doc.paragraphs if p.text.strip()]
    full_text = "\n".join(p.text for p in paragraphs)
    heading_texts = [p.text.strip().lower() for p in paragraphs if p.style and p.style.name.startswith("Heading")]
    norm_text = full_text.lower()

    for required in REQUIRED_ELEMENTS:
        if required.lower() not in norm_text:
            issues.append(_issue("structure.required", "Документ", f"Не обнаружен обязательный элемент «{required}».", f"Добавьте элемент «{required}» согласно п. 6.1 ({REGULATION})."))

    if len(doc.paragraphs) > 0:
        for index, paragraph in enumerate(doc.paragraphs, 1):
            if not paragraph.text.strip():
                continue
            for run in paragraph.runs:
                if not run.text.strip():
                    continue
                if run.font.name and run.font.name != "Times New Roman":
                    issues.append(_issue("format.font", f"Абзац {index}", f"Найден шрифт «{run.font.name}», ожидается Times New Roman.", f"Установите Times New Roman согласно п. 7.1 ({REGULATION})."))
                    break
                if run.font.size and run.font.size.pt not in (14, 12, 13):
                    issues.append(_issue("format.font_size", f"Абзац {index}", f"Размер шрифта {run.font.size.pt:g} пт не входит в ожидаемые 14 пт (обычный текст), 12 пт (таблицы) или 13 пт (ВНД).", f"Проверьте размер шрифта по п. 7.1 ({REGULATION}); применимость исключений определяется типом элемента."))
                    break
            fmt = paragraph.paragraph_format
            if fmt.line_spacing is not None and isinstance(fmt.line_spacing, (float, int)) and abs(float(fmt.line_spacing) - 1.5) > 0.05:
                issues.append(_issue("format.line_spacing", f"Абзац {index}", "Межстрочный интервал отличается от 1,5.", f"Установите интервал 1,5 для обычного текста по п. 7.1 ({REGULATION}); учтите исключения для ВНД."))
            if paragraph.text.strip() and re.match(r"^\d+(?:\.\d+)*\.$", paragraph.text.strip()):
                issues.append(_issue("heading.trailing_period", f"Абзац {index}", "Номер структурного элемента заканчивается точкой.", f"Удалите точку после номера заголовка по п. 7.2 ({REGULATION})."))

    if "содержание" not in norm_text and len(doc.paragraphs) > 10:
        issues.append(_issue("structure.contents", "Документ", "Для документа объемом более 10 абзацев не найден раздел «Содержание»; фактическое число страниц нельзя надежно вывести из DOCX без рендеринга.", f"Проверьте необходимость содержания при объеме свыше 10 страниц по п. 6.4 ({REGULATION})."))

    for index, table in enumerate(doc.tables, 1):
        for row in table.rows[:2]:
            if any("номер по порядку" in cell.text.lower() for cell in row.cells):
                issues.append(_issue("table.ordinal_column", f"Таблица {index}", "Обнаружено название графы «Номер по порядку», запрещенной п. 7.6.", "Удалите эту графу; при необходимости нумерацию показателей разместите в боковике перед наименованием показателя."))
                break

    for label, pattern in (("рисунок", r"рисунк(?:е|ом|а|и|ов)?\s+\d"), ("таблица", r"таблиц(?:е|у|ы)?\s+\d")):
        caption = re.compile(rf"(?im)^\s*{label.capitalize()}\s+[А-ЯA-Z]?\d+(?:\.\d+)?\s*[-–—]")
        references = re.compile(pattern, re.IGNORECASE)
        if caption.search(full_text) and not references.search(full_text):
            issues.append(_issue(f"{label}.reference", "Текст документа", f"Есть подпись для элемента «{label}», но не обнаружена ссылка на него в тексте.", f"Добавьте обязательную ссылку на {label} в тексте по п. 7.5/7.6 ({REGULATION})."))

    if work_type and work_type not in WORK_TYPES:
        issues.append(_issue("metadata.work_type", "Параметры проверки", f"Неизвестный код вида работы: {work_type}.", "Укажите один из встроенных кодов видов работ."))
    if department_code and department_code not in DEPARTMENTS:
        issues.append(_issue("metadata.department", "Параметры проверки", f"Неизвестный код подразделения: {department_code}.", "Укажите шестизначный код из справочника подразделений ИрГУПС."))

    issues.append(_issue("visual.manual_review", "Весь документ", "Автоматический разбор не подтверждает корректность рамок и основных надписей, чертежей, схем, плакатов и визуальной верстки.", "Проведите ручную визуальную проверку, в частности по ГОСТ 2.104-2006 и Приложению И; убедитесь в корректности нумерации страниц, переносов и фактического макета."))
    return {"file": str(path), "format": ".docx", "regulation": REGULATION, "issues_count": len(issues), "issues": issues,
            "manual_review_required": True,
            "note": "Проверка эвристическая и не заменяет нормоконтролера; DOCX не предоставляет надежные сведения о финальной пагинации без рендеринга.",
            "reference_counts": {"departments": len(DEPARTMENTS), "standards": len(STANDARDS), "work_types": len(WORK_TYPES)}}


def create_template(output, work_type="КР", department_code="[КОД ПОДРАЗДЕЛЕНИЯ]", title="[ТЕМА РАБОТЫ]", student="[ФИО ИСПОЛНИТЕЛЯ]", group="[ГРУППА]", supervisor="[ФИО РУКОВОДИТЕЛЯ]", year="[ГОД]", city="Иркутск"):
    """Create a cross-platform, editable DOCX skeleton with placeholders."""
    if work_type not in WORK_TYPES:
        raise ValueError(f"Неизвестный код вида работы {work_type!r}")
    if department_code not in DEPARTMENTS and not (department_code.startswith("[") and department_code.endswith("]")):
        raise ValueError("Код подразделения должен быть известным шестизначным кодом или плейсхолдером в квадратных скобках")
    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.top_margin, section.bottom_margin = Cm(2), Cm(2)
    section.left_margin, section.right_margin = Cm(3), Cm(1.5)
    style = doc.styles["Normal"]
    style.font.name = "Times New Roman"
    style.font.size = Pt(14)
    style.paragraph_format.line_spacing = 1.5
    style.paragraph_format.first_line_indent = Cm(1)

    def centered(text, bold=False):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(text)
        r.bold = bold
        return p

    centered("ФЕДЕРАЛЬНОЕ АГЕНТСТВО ЖЕЛЕЗНОДОРОЖНОГО ТРАНСПОРТА", True)
    centered("Федеральное государственное бюджетное образовательное учреждение высшего образования")
    centered("«Иркутский государственный университет путей сообщения» (ФГБОУ ВО ИрГУПС)")
    doc.add_paragraph("[ФАКУЛЬТЕТ / ИНСТИТУТ]")
    doc.add_paragraph("[КАФЕДРА]")
    for _ in range(3):
        doc.add_paragraph("")
    centered(f"{WORK_TYPES[work_type].upper()}\n{title}", True)
    centered(f"{work_type}.{department_code}.[ШИФР НАПРАВЛЕНИЯ].[УЧЁТНЫЙ НОМЕР]-{year}.ПЗ")
    doc.add_paragraph(f"Исполнитель: {student}, группа {group}")
    doc.add_paragraph(f"Руководитель: {supervisor}")
    for _ in range(4):
        doc.add_paragraph("")
    centered(f"{city} {year}")

    for heading in ("Содержание", "Введение", "1 [НАЗВАНИЕ РАЗДЕЛА]", "Заключение", "Список использованных источников"):
        doc.add_page_break()
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0)
        r = p.add_run(heading)
        r.bold = True
        doc.add_paragraph("[СОДЕРЖАНИЕ / ТЕКСТ РАЗДЕЛА]")
    doc.add_page_break()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run("Приложение А").bold = True
    doc.add_paragraph("[НАЗВАНИЕ ПРИЛОЖЕНИЯ]\n[СОДЕРЖАНИЕ ПРИЛОЖЕНИЯ]")
    output = Path(output)
    if output.suffix.lower() != ".docx":
        raise ValueError("Выходной файл должен иметь расширение .docx")
    output.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(output))
    return output


def guide(topic):
    if topic == "departments":
        return {key: {"name": name, "short_name": short} for key, (name, short) in DEPARTMENTS.items()}
    if topic == "codes":
        return {"work_types": WORK_TYPES, "document_codes": DOCUMENT_CODES, "scheme_types": SCHEME_TYPES,
                "scheme_purposes": SCHEME_PURPOSES, "construction_codes": CONSTRUCTION_CODES,
                "examples": ["ПП.450200.23.05.05.ПЗ", "ДП.450200.23.05.05.001-2017.ПЗ"]}
    if topic == "standards":
        return {"standards": STANDARDS, "required_elements": REQUIRED_ELEMENTS, "optional_elements": OPTIONAL_ELEMENTS,
                "formatting": {"paper": "А4 (допускается А3 со складыванием до А4)", "font": "Times New Roman", "font_size_pt": 14, "table_font_size_pt": 12, "VND_font_size_pt": 13, "line_spacing": 1.5, "first_line_indent_mm": 10},
                "appendix_letters": APPENDIX_LETTERS}
    raise ValueError("Тема должна быть departments, codes или standards")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Кроссплатформенные инструменты нормоконтроля DOCX ИрГУПС")
    sub = parser.add_subparsers(dest="command", required=True)
    p_review = sub.add_parser("review", help="проверить .docx")
    p_review.add_argument("file")
    p_review.add_argument("--work-type")
    p_review.add_argument("--department-code")
    p_review.add_argument("--output", help="путь JSON-отчета; по умолчанию вывод в stdout")
    p_create = sub.add_parser("create", help="создать DOCX-каркас")
    p_create.add_argument("output")
    p_create.add_argument("--work-type", default="КР")
    p_create.add_argument("--department-code", default="[КОД ПОДРАЗДЕЛЕНИЯ]")
    p_create.add_argument("--title", default="[ТЕМА РАБОТЫ]")
    p_create.add_argument("--student", default="[ФИО ИСПОЛНИТЕЛЯ]")
    p_create.add_argument("--group", default="[ГРУППА]")
    p_create.add_argument("--supervisor", default="[ФИО РУКОВОДИТЕЛЯ]")
    p_create.add_argument("--year", default="[ГОД]")
    p_create.add_argument("--city", default="Иркутск")
    p_guide = sub.add_parser("guide", help="вывести встроенный справочник")
    p_guide.add_argument("topic", choices=("departments", "codes", "standards"))
    args = parser.parse_args(argv)
    try:
        if args.command == "review":
            result = review_docx(args.file, args.work_type, args.department_code)
            rendered = json.dumps(result, ensure_ascii=False, indent=2)
            if args.output:
                Path(args.output).write_text(rendered + "\n", encoding="utf-8")
            else:
                print(rendered)
        elif args.command == "create":
            result = create_template(args.output, args.work_type, args.department_code, args.title, args.student, args.group, args.supervisor, args.year, args.city)
            print(f"Создан шаблон: {result}")
        else:
            print(json.dumps(guide(args.topic), ensure_ascii=False, indent=2))
    except (ValueError, OSError, Exception) as exc:
        print(f"Ошибка: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
