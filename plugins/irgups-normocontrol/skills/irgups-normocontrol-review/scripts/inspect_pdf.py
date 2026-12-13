"""Постраничная выборка PDF. Не оценивает соответствие по извлечённому тексту."""
import argparse
import json
from pathlib import Path

from pypdf import PdfReader


def inspect_pdf(path, start=1, limit=10):
    if path.suffix.lower() != ".pdf":
        raise ValueError("Ожидается PDF.")
    reader = PdfReader(path)
    if reader.is_encrypted and not reader.decrypt(""):
        raise ValueError("Запросите у автора читаемую копию PDF.")
    count = len(reader.pages)
    if not 1 <= start <= count or limit < 1:
        raise ValueError(f"Укажите страницу от 1 до {count} и положительный размер выдачи.")
    end = min(start + limit - 1, count)
    pages = []
    for number in range(start, end + 1):
        page = reader.pages[number - 1]
        box = page.cropbox
        dims = [round(float(x) * float(page.user_unit) * 25.4 / 72, 1)
                for x in (box.width, box.height)]
        if page.rotation % 180:
            dims.reverse()
        try:
            text = " ".join((page.extract_text() or "").split())
            state = "есть текст" if text else "нужен просмотр страницы"
        except Exception:
            state, text = "не удалось извлечь текст", ""
        pages.append({"page": number, "visible_mm": dims, "status": state,
                      "preview": text[:120]})
    return {"page_count": count, "pages": pages, "next_start": end + 1 if end < count else None}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--start", type=int, default=1)
    parser.add_argument("--limit", type=int, default=10)
    args = parser.parse_args()
    try:
        print(json.dumps(inspect_pdf(args.file, args.start, args.limit), ensure_ascii=False))
    except Exception as error:
        parser.exit(2, f"Ошибка чтения PDF. {error}\n")
