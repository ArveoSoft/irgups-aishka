"""Сборка комплекта DOCX, PDF и отчёта. Исходные данные и шаблоны не изменяются."""
import argparse
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from pypdf import PdfReader
from pypdf.errors import PyPdfError

from compose import compose
from layout import RULES, TITLES

META = {"type", "topic", "faculty", "department", "head", "approval", "approval_date",
        "student", "group", "supervisor", "student_date", "supervisor_date", "approvals",
        "city", "year", "designation", "code", "program", "document", "number"}


def validate(data):
    if not isinstance(data, dict) or not isinstance(data.get("meta"), dict):
        raise ValueError("Ожидается объект JSON с реквизитами meta.")
    meta = data["meta"]
    if meta.get("type") not in TITLES:
        raise ValueError("Уточните тип работы. Поддерживаются " + ", ".join(TITLES))
    extra = (data.keys() - {"meta", "abstract", "intro", "sections", "conclusion",
                            "sources", "appendices"}) | (meta.keys() - META)
    if extra:
        raise ValueError("Неизвестные ключи. Проверьте " + ", ".join(sorted(extra)))
    if "approval" in meta and not isinstance(meta["approval"], bool):
        raise ValueError("Поле approval принимает только true или false.")
    for key, value in meta.items():
        if key != "approval" and not isinstance(value, (str, int)) and value is not None:
            raise ValueError(f"Недопустимый формат поля meta.{key}.")
    if meta.get("code") and not re.fullmatch(r"[0-9]{6}", str(meta["code"])):
        raise ValueError("Для кода подразделения нужны шесть цифр по п. 6.2.")
    for group in data.keys() - {"meta"}:
        if not isinstance(data[group], list):
            raise ValueError(f"{group} должен быть массивом.")
    for key in ("sections", "appendices"):
        for section in data.get(key, []):
            if not isinstance(section, dict) or not isinstance(section.get("blocks", []), list):
                raise ValueError("Нужен раздел с массивом blocks.")
            allowed = {"title", "sheet", "blocks"}
            if key == "sections":
                allowed.add("level")
            if section.keys() - allowed:
                raise ValueError(f"Неизвестные поля раздела {section.keys() - allowed}.")
    for group in [data.get("abstract", []), data.get("intro", []), data.get("conclusion", []),
                  *(s.get("blocks", []) for key in ("sections", "appendices") for s in data.get(key, []))]:
        for block in group:
            if isinstance(block, dict):
                kind = block.keys() & {"table", "figure", "formula"}
                allowed = {"id"} | kind
                if kind & {"table", "figure"}:
                    allowed.add("caption")
                if len(kind) != 1 or block.keys() - allowed:
                    raise ValueError("Проверьте поля объекта. Нужен один из table, figure, formula.")


def render(docx, folder, executable):
    target = docx.with_suffix(".pdf")
    # Для каждого прохода отдельный каталог. Старый PDF не может стать результатом.
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        dest = Path(temp)
        args = [executable, "-env:UserInstallation=" + (dest / "profile").as_uri(),
                "--headless", "--convert-to", "pdf", "--outdir", str(dest), str(docx)]
        subprocess.run(args, timeout=180, capture_output=True, check=True)
        converted = dest / target.name
        if not converted.is_file() or not converted.stat().st_size:
            raise OSError("LibreOffice не создал PDF.")
        converted.replace(target)
    return PdfReader(target)


def compact(text):
    return "".join(text.casefold().split())


def contents_pages(doc, pages):
    """Ищем начало главы по заголовку после титула и содержания, сохраняя порядок."""
    result = []
    pos = 2
    for p in doc.paragraphs:
        if not p.style.name.startswith("TOC "):
            continue
        name = p.text.rsplit("\t", 1)[0]
        goal = compact(name)
        found = None
        for index in range(pos, len(pages)):
            lines = pages[index].splitlines()
            if any(compact("".join(lines[i:i+n])) == goal
                   for i in range(len(lines)) for n in (1, 2, 3)):
                found = index + 1
                break
        result.append((name, found))
        # Подраздел может начаться на той же странице.
        if found is not None:
            pos = found - 1
    return result


def cache_fields(doc, mapping, count):
    for root in (doc._element, doc.sections[1].first_page_footer._element):
        for node in root.iter(qn("w:instrText")):
            code = node.text.strip()
            if code.startswith("PAGEREF chapter"):
                value = mapping[int(code.split("chapter")[1])][1]
            elif code == "NUMPAGES":
                value = count
            else:
                continue
            # field() формирует подряд инструкцию, разделитель и сохранённый результат.
            run = node.getparent().getnext().getnext()
            run.find(qn("w:t")).text = str(value or "—")


def export(doc, path, executable):
    if not executable:
        raise OSError("Не найден LibreOffice (soffice).")
    previous = None
    for _ in range(3):
        pdf = render(path, path.parent, executable)
        pages = [page.extract_text() or "" for page in pdf.pages]
        mapping = contents_pages(doc, pages)
        current = (mapping, len(pages))
        if current == previous:
            return pdf, pages, mapping
        previous = current
        cache_fields(doc, mapping, len(pages))
        doc.save(path)
    raise ValueError("Пагинация не стабилизировалась. Проверьте содержание в редакторе.")


def red_fields(doc):
    values = []
    roots = [doc._element] + [part.element for part in doc.part.package.parts
                              if part.partname.startswith("/word/footer")]
    for root in roots:
        for run in root.xpath('.//w:r[w:rPr/w:color[@w:val="FF0000"]]'):
            value = "".join(run.xpath("w:t/text()"))
            if value and value not in values:
                values.append(value)
    return values


def report(path, kind, result, failure):
    doc = Document(path)
    gaps = red_fields(doc)
    issues, warnings, checked = [], [], []
    expected = ["Введение", "Заключение", "Список использованных источников"]
    names = [p.text for p in doc.paragraphs if p.style.name == "Unnumbered section"]
    if all(name in names for name in expected) and any(p.style.name == "Heading 1" for p in doc.paragraphs):
        checked.append("В DOCX найдены введение, раздел основной части, заключение и список источников (п. 6.1).")
    else:
        issues.append("Не все обязательные элементы найдены по стилям. Сверьте структуру с п. 6.1.")
    normal = doc.styles["Normal"]
    checked.append(f"Стиль основного текста в DOCX — {normal.font.name}, {normal.font.size.pt:g} пт, "
                   f"интервал {normal.paragraph_format.line_spacing:g} (п. 7.1.3).")
    math_count = len(doc._element.xpath(".//m:oMath"))
    checked.append(f"После открытия DOCX обнаружено формул OMML — {math_count}, "
                   f"изображений в тексте — {len(doc.inline_shapes)}, таблиц без титула — {len(doc.tables)-1}.")
    if result:
        pdf, pages, mapping = result
        checked.append(f"PDF открыт, страниц с учётом титула и приложений — {len(pages)}.")
        if len(pages) > RULES["vkr"]["max_sheets_including_appendices"] and kind in ("ДП", "МД", "ДР"):
            issues.append("Проверьте ограничение ВКР в 100 листов с приложениями по п. 7.1.5.")
        if len(pages) < 2 or "Содержание" not in pages[1]:
            warnings.append("На второй странице не найдено содержание. Проверьте переполнение титула.")
        for name, number in mapping:
            if not number:
                warnings.append(f"Не удалось подтвердить страницу раздела «{name}» (п. 6.4).")
        if all(n for _, n in mapping) and mapping:
            checked.append(f"Определены начальные страницы для {len(mapping)} строк содержания. "
                           "Проверьте видимые номера в итоговом PDF.")
        fonts = set()
        for page in pdf.pages:
            resources = page["/Resources"] if "/Resources" in page else {}
            for item in resources["/Font"].values() if "/Font" in resources else []:
                fonts.add(str(item.get_object().get("/BaseFont", "")).split("+")[-1].strip("/"))
        checked.append("Шрифты в ресурсах PDF — " + (", ".join(sorted(fonts)) or "не определены") + ".")
        if not any("timesnewroman" in compact(f) for f in fonts):
            warnings.append("В PDF не найден Times New Roman. Проверьте подстановку шрифта по п. 7.1.3 "
                            "и повторите экспорт в среде с установленным шрифтом.")
        for i, text in enumerate(pages, 1):
            if "Error: Reference source not found" in text or "Ошибка! Источник ссылки не найден" in text:
                warnings.append(f"Проверьте поля ссылок на с. {i}.")
    else:
        warnings.append("PDF не создан. " + failure)
    lines = ["# Отчёт о проверке", "", f"Документ — {path.name}. Основание — {RULES['source']}.",
             "", "Автоматическая проверка черновика. Для завершения нужна проверка оформления по страницам.",
             "", f"Замечаний — {len(issues)}. Предупреждений — {len(warnings)}. "
                 f"Различных незаполненных полей — {len(gaps)}."]
    for header, rows in [("Проверено", checked), ("Замечания", issues),
                         ("Предупреждения", warnings), ("Красные поля для заполнения", gaps)]:
        lines.extend(["", "## " + header, ""])
        lines.extend("- " + row for row in rows or ["Нет."])
    lines.extend(["", "## Не проверено автоматически", "",
                  "Сверьте реквизиты титула и шифр (6.2), страницы содержания (6.4), рамки и основные надписи "
                  "(7.1.2), пагинацию (7.2.11), разрывы, подписи, ссылки и список источников (раздел 9). "
                  "Красные поля обозначают недостающие данные и требуют заполнения до сдачи.", ""])
    return "\n".join(lines)


def build(source, destination):
    data = json.loads(source.read_text(encoding="utf-8-sig"))
    validate(data)
    if destination.exists():
        raise FileExistsError("Укажите новый каталог, чтобы сохранить предыдущий результат.")
    kind = data["meta"]["type"]
    doc = compose(data, source.resolve().parent)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        stage = Path(tmp).resolve()
        path = stage / (TITLES[kind][1] + ".docx")
        doc.save(path)
        result, failure = None, ""
        try:
            result = export(doc, path, shutil.which("soffice") or shutil.which("libreoffice"))
        except (OSError, ValueError, PyPdfError, subprocess.SubprocessError) as error:
            failure = str(error)
        summary = report(path, kind, result, failure)
        review = stage / "Отчёт о проверке.md"
        review.write_text(summary, encoding="utf-8")
        destination.mkdir()
        for item in [path, review] + ([path.with_suffix(".pdf")] if result else []):
            item.replace(destination / item.name)
    return failure


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path, help="Новый каталог комплекта")
    args = parser.parse_args()
    try:
        failure = build(args.input, args.output)
        if failure:
            parser.exit(3, f"Сохранены DOCX и отчёт. Экспорт PDF не выполнен. {failure}\n")
        print(f"Комплект для проверки сохранён в {args.output}")
    except Exception as error:
        parser.exit(2, f"Не удалось собрать комплект. Проверьте входные поля и зависимости. {error}\n")
