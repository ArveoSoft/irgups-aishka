# irgups-aishka

Русский | English | 繁體中文 | 简体中文 | Монгол

<img width="1280" height="280" alt="Иишка-1" src="https://github.com/user-attachments/assets/7408c12a-6d2f-4a3b-9967-1a14c777a963" />

Набор навыков и плагинов для облегчения и автоматизации рабочей рутины студентов и сотрудников ИрГУПС.

## Плагин нормоконтроля ИрГУПС

`plugins/irgups-normocontrol/` содержит кроссплатформенные утилиты для проверки и создания документов Microsoft Word (`.docx`). Три пользовательских навыка находятся в `skills/`:

- `irgups-normocontrol-review` — автоматизированная проверка и отчет о замечаниях;
- `irgups-normocontrol-create` — создание редактируемого каркаса `.docx`;
- `irgups-normocontrol-guide` — справочная информация по встроенным правилам.

### Linux / Windows

Нужен Python 3.10+. Установите зависимость и проверьте документ:

```bash
python -m pip install -r requirements.txt
python plugins/irgups-normocontrol/normocontrol.py review work.docx --work-type КР --output report.json
```

Создать шаблон:

```bash
python plugins/irgups-normocontrol/normocontrol.py create template.docx --work-type КП --department-code 420200 --title "Название работы"
```

Справочные данные:

```bash
python plugins/irgups-normocontrol/normocontrol.py guide departments
python plugins/irgups-normocontrol/normocontrol.py guide codes
python plugins/irgups-normocontrol/normocontrol.py guide standards
```

Проверка сообщает о машинно-обнаружимых несоответствиях, а не заменяет экспертный нормоконтроль. Рамки, основные надписи, чертежи, схемы, плакаты и корректность визуальной верстки требуют ручной проверки в редакторе DOCX. Точный контроль пагинации и соответствия конкретному заданию также требует проверки человеком.

Тесты запускаются командой `python -m unittest discover -s plugins/irgups-normocontrol/tests -v`. Краткий статус реализации и ограничения тестирования приведены в `plugins/irgups-normocontrol/TEST_REPORT.md`.
