[← На главную](../README.md) · [Как пользоваться помощником](normocontrol.md)

# Установка и настройка

Для проверки, оформления и ответов на вопросы вместе подключите плагин «Нормоконтроль ИрГУПС». Если ваш сервис поддерживает импорт отдельных навыков, можно выбрать один из них. Возможность загружать документы, запускать скрипты и создавать файлы зависит от сервиса.

Для **DeepSeek Harness, Qwen Code и Kimi Code CLI** откройте [инструкцию по подключению](clients.md). В ней есть общий проект с тремя навыками и отдельные способы установки для Qwen Code и Kimi Code CLI.

Если вам нужен только образец документа, скачайте его из [каталога шаблонов Word](../plugins/irgups-normocontrol/materials/references/README.md). Для этого плагин не требуется.

## Подключить отдельный скилл

Если у вас есть готовые ZIP с навыками и ваш сервис принимает такие архивы, выберите нужный файл и импортируйте его через раздел управления навыками.

| Задача | Архив |
| --- | --- |
| [Проверить работу](normocontrol.md#проверить-работу) | `irgups-normocontrol-review.zip` |
| [Оформить документ](normocontrol.md#оформить-документ) | `irgups-normocontrol-create.zip` |
| [Уточнить правило](normocontrol.md#уточнить-правило) | `irgups-normocontrol-guide.zip` |

Чтобы собрать ZIP самостоятельно, скачайте исходный код и выполните команду из корня репозитория. Нужен Python 3. Для вывода укажите новый каталог.

```sh
python -B plugins/irgups-normocontrol/skills/_shared/package_skills.py --out dist/skills
```

Архивы появятся в `dist/skills`. Сборка включает общие материалы положения и шаблоны. Если скопировать только папку одного навыка из исходников, эти материалы в неё не попадут.

## Подключить весь плагин в Gemini CLI

В Gemini CLI нормоконтроль устанавливается как расширение. Его манифест `gemini-extension.json` лежит в корне `plugins/irgups-normocontrol/`. При запуске клиент читает имена и описания навыков, а при выборе подходящего навыка загружает его инструкции. [Справочник расширений Google](https://geminicli.com/docs/extensions/reference/) · [Agent Skills в Gemini CLI](https://geminicli.com/docs/cli/skills/)

Если у вас установлен Gemini CLI, скачайте ветку `russian` и установите расширение из каталога плагина. Если репозиторий уже скачан, выполните последние три команды из его корня.

```bash
git clone --branch russian https://github.com/ArveoSoft/irgups-aishka.git
cd irgups-aishka
gemini extensions install ./plugins/irgups-normocontrol
gemini extensions list
gemini skills list
```

Проверьте, что в списке расширений есть `irgups-normocontrol`, а у трёх навыков статус `Enabled`. Запустите `gemini` в папке с работой. Для первой проверки задайте [вопрос о содержании](normocontrol.md#уточнить-правило).

## Подготовить среду для работы с файлами

Для скриптов навыков используйте Python 3.11 или 3.12. Из корня репозитория установите зависимости.

```sh
python -m pip install -r plugins/irgups-normocontrol/skills/_shared/requirements.txt
```

Для экспорта PDF нужен LibreOffice. Проверьте, что в среде экспорта доступен Times New Roman. Для сложных формул LaTeX нужен Pandoc. Инструкции по [локальному запуску и тестам](../plugins/irgups-normocontrol/skills/README.md) содержат команды для каждого навыка.

## Утилита normocontrol.py для Linux и Windows

Следующие команды запускают отдельную утилиту плагина. У самих навыков есть [собственные скрипты](../plugins/irgups-normocontrol/skills/README.md#локальная-среда).

Для этих команд нужен Python 3.10 или новее. Из корня репозитория установите зависимость и проверьте документ `work.docx`.

```bash
python -m pip install -r requirements.txt
python plugins/irgups-normocontrol/normocontrol.py review work.docx --work-type КР --output report.json
```

### Создать шаблон

```bash
python plugins/irgups-normocontrol/normocontrol.py create template.docx --work-type КП --department-code 420200 --title "Название работы"
```

### Получить справочные данные

```bash
python plugins/irgups-normocontrol/normocontrol.py guide departments
python plugins/irgups-normocontrol/normocontrol.py guide codes
python plugins/irgups-normocontrol/normocontrol.py guide standards
```

Программная проверка охватывает только доступные для анализа свойства. Вручную сверьте рамки, основные надписи, нумерацию страниц, чертежи, схемы, плакаты и соответствие заданию.

## Для разработчиков

Полный плагин находится в `plugins/irgups-normocontrol/`. Codex и Cursor читают путь `./skills/` из манифестов. Claude Code и Gemini CLI обнаруживают навыки в стандартном каталоге `skills/`.

Qwen Code читает [qwen-extension.json](../plugins/irgups-normocontrol/qwen-extension.json). В [kimi.plugin.json](../plugins/irgups-normocontrol/kimi.plugin.json) перечислены три каталога, иначе Kimi Code CLI воспринимает и `skills/README.md` как отдельный навык. [Локальный каталог Kimi](../kimi-marketplace.json) указывает на папку плагина. DeepSeek Harness загружает навыки из `.agents/skills/` в распакованном проекте.

- [Инструкция для проверки](../plugins/irgups-normocontrol/skills/irgups-normocontrol-review/SKILL.md)
- [Инструкция для оформления](../plugins/irgups-normocontrol/skills/irgups-normocontrol-create/SKILL.md)
- [Инструкция для ответов на вопросы](../plugins/irgups-normocontrol/skills/irgups-normocontrol-guide/SKILL.md)
- [Тестирование навыков и плагина](../plugins/irgups-normocontrol/skills/README.md#тестирование-после-каждого-навыка)

Из корня репозитория запустите общие тесты плагина.

```sh
python -m unittest discover -s plugins/irgups-normocontrol/tests -v
```

### Как клиенты находят логотипы

- В Codex `interface.logo` указывает на PNG карточки плагина, а `interface.composerIcon` — на SVG для поля ввода. Оба пути начинаются с корня плагина. [Манифест из каталога OpenAI](https://github.com/openai/plugins/blob/main/plugins/data-analytics/.codex-plugin/plugin.json)
- В Claude Code путь к PNG задаёт поле `icon` в `.claude-plugin/plugin.json`. Его можно проверить командой `claude plugin validate plugins/irgups-normocontrol`. [Справочник Claude Code](https://code.claude.com/docs/en/plugins-reference)
- В Cursor поле `logo` в `.cursor-plugin/plugin.json` принимает путь от корня плагина или URL. Здесь используется локальный PNG. [Схема Cursor](https://github.com/cursor/plugins/blob/main/schemas/plugin.schema.json)

Знак маркетплейса хранится в корневом каталоге `assets/` и выводится в главном README. Для индексов каталогов этих клиентов документированное поле отображения собственного логотипа маркетплейса не найдено. Открытая спецификация Agent Skills описывает ресурсы навыков в `assets/` и оставляет их отображение клиенту. [Codex](https://github.com/openai/codex/blob/main/codex-rs/core-plugins/src/marketplace.rs) · [Claude Code](https://code.claude.com/docs/en/plugin-marketplaces) · [Cursor](https://github.com/cursor/plugins/blob/main/schemas/marketplace.schema.json) · [Agent Skills](https://agentskills.io/specification)

### Галерея Gemini CLI

Для публикации в галерее Google указывает публичный GitHub-репозиторий с темой `gemini-cli-extension` и манифест в корне репозитория или архива релиза. В этом маркетплейсе каждому плагину отведён свой каталог, поэтому команда установки выше указывает на вложенный каталог. [Условия индексации галереи](https://geminicli.com/docs/extensions/releasing/)
