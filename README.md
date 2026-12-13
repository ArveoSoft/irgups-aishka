# IrGUPS

Русский | English | 繁體中文 | 简体中文 | Монгол

<img src="assets/irgups-banner.png" alt="Баннер" />

Набор навыков и плагинов для облегчения и автоматизации рабочей рутины студентов и сотрудников ИрГУПС.

## ⚠️ Предупреждение

Данный проект не является официальным и создан рядовыми студентами Иркутского государственного университета путей сообщения. 

## Нормоконтроль ИрГУПС

<img src="plugins/irgups-normocontrol/assets/logo.png" width="72" height="72" alt="Логотип плагина «Нормоконтроль ИрГУПС»" />

`plugins/irgups-normocontrol/` содержит кроссплатформенные утилиты для проверки и создания документов Microsoft Word (`.docx`). Три навыка хранятся в [каталоге skills внутри плагина](plugins/irgups-normocontrol/skills/). Codex и Cursor читают его по пути `./skills/` в своих манифестах. Claude Code и Gemini CLI обнаруживают навыки в этом же каталоге по стандартному расположению. Для отдельного импорта в клиент с поддержкой Agent Skills скопируйте каталог выбранного навыка целиком.

- [irgups-normocontrol-review](plugins/irgups-normocontrol/skills/irgups-normocontrol-review/SKILL.md) — автоматизированная проверка и отчет о замечаниях;
- [irgups-normocontrol-create](plugins/irgups-normocontrol/skills/irgups-normocontrol-create/SKILL.md) — создание редактируемого каркаса `.docx`;
- [irgups-normocontrol-guide](plugins/irgups-normocontrol/skills/irgups-normocontrol-guide/SKILL.md) — справочная информация по встроенным правилам.

<details>
<summary>Как клиенты находят логотипы</summary>

- В Codex `interface.logo` указывает на PNG карточки плагина, а `interface.composerIcon` — на SVG для поля ввода. Оба пути начинаются с корня плагина. [Манифест из каталога OpenAI](https://github.com/openai/plugins/blob/main/plugins/data-analytics/.codex-plugin/plugin.json)
- В Claude Code путь к PNG задаёт поле `icon` в `.claude-plugin/plugin.json`. Его можно проверить командой `claude plugin validate plugins/irgups-normocontrol`. [Справочник Claude Code](https://code.claude.com/docs/en/plugins-reference)
- В Cursor поле `logo` в `.cursor-plugin/plugin.json` принимает путь от корня плагина или URL. Здесь используется локальный PNG. [Схема Cursor](https://github.com/cursor/plugins/blob/main/schemas/plugin.schema.json)

Знак маркетплейса хранится в корневом каталоге `assets/` и выводится в этом README. Для индексов каталогов этих клиентов документированное поле отображения собственного логотипа маркетплейса не найдено. Открытая спецификация Agent Skills описывает ресурсы навыков в `assets/` и оставляет их отображение клиенту. [Codex](https://github.com/openai/codex/blob/main/codex-rs/core-plugins/src/marketplace.rs) · [Claude Code](https://code.claude.com/docs/en/plugin-marketplaces) · [Cursor](https://github.com/cursor/plugins/blob/main/schemas/marketplace.schema.json) · [Agent Skills](https://agentskills.io/specification)

</details>

[Полный текст положения с приложениями](plugins/irgups-normocontrol/materials/normocontrol/README.md) · [Примеры и редактируемые шаблоны Word](plugins/irgups-normocontrol/materials/references/README.md)

### Установка в Gemini CLI

В Gemini CLI нормоконтроль устанавливается как расширение. Его манифест `gemini-extension.json` лежит в корне `plugins/irgups-normocontrol/`. При запуске клиент читает имена и описания навыков, а при выборе подходящего навыка загружает его инструкции. [Справочник расширений Google](https://geminicli.com/docs/extensions/reference/) · [Agent Skills в Gemini CLI](https://geminicli.com/docs/cli/skills/)

Если у вас установлен Gemini CLI, скачайте ветку `russian` и установите расширение из каталога плагина. Если репозиторий уже скачан, выполните последние три команды из его корня.

```bash
git clone --branch russian https://github.com/ArveoSoft/irgups-aishka.git
cd irgups-aishka
gemini extensions install ./plugins/irgups-normocontrol
gemini extensions list
gemini skills list
```

В списке расширений появится `irgups-normocontrol`. У навыков `irgups-normocontrol-create`, `irgups-normocontrol-review` и `irgups-normocontrol-guide` будет статус `Enabled`. Начните сеанс `gemini` в папке работы и, например, спросите: «Сколько страниц должно быть в лабораторной по положению ИрГУПС?» Для запуска Python-утилит установите зависимости по инструкции ниже.

Для публикации в галерее Google указывает публичный GitHub-репозиторий с темой `gemini-cli-extension` и манифест в корне репозитория или архива релиза. В этом маркетплейсе каждому плагину отведён свой каталог, поэтому команда установки выше указывает на вложенный каталог. [Условия индексации галереи](https://geminicli.com/docs/extensions/releasing/)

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
