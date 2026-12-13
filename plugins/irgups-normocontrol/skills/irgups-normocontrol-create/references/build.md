# Assemble an academic document

Run commands from the skill directory. You need Python 3, python-docx 1.1.2–1.x and pypdf. For export, you need LibreOffice with an accessible `soffice` or `libreoffice` executable. Fractions, exponents and other LaTeX markup require Pandoc. On Windows, you may use `py -3` instead of `python`. Do not upload the paper to an online converter. Verify that Times New Roman is installed on the system to avoid font substitution during export.

1. Read `assets/example.json`. Create a separate UTF-8 JSON file in a working folder outside the plugin. Do not modify the examples or the original work.
2. Fill in the fields according to the schema below. Use only the author’s data and verified information. The example illustrates the structure. Copy its demonstration table only if needed.
3. Run `python -B -X utf8 scripts/build_work.py "абсолютный путь к JSON" "новый каталог результата"`. Specify a unique name to save the previous version.
4. Code 0 indicates that three files have been compiled, with no guarantee that they will pass validation. If you receive code 2, review the error, correct the data, or use a template. If you receive code 3, the DOCX file and report are saved without a PDF. Locate an available local export and rerun the validation after doing so. Never rename a DOCX file to a PDF.
5. Open the result and refine it according to the acceptance checklist. If you make changes to the DOCX file, re-export the PDF and update the report.

## JSON fields

Pass all text fields as strings. You may omit a metadata field if its value is unknown. Use `[[что требуется]]` in text, tables and titles. The generator turns this into a red placeholder enclosed in a single pair of square brackets. Ordinary references such as `[1]` and text such as `[Электронный ресурс]` remain intact.

| Key | Description |
|---|---|
| `meta.type` | Required code per section 6.2. The generator accepts КР, КП, ДП, ДР, МД, ЛР, РГР, К, Р, УП, ПП, ОП. For other tasks, select the appropriate template separately. |
| `meta.topic`, `faculty`, `department` | Subject and complete department lines, including the words «Институт» or «Кафедра». All details listed here are included in `meta`. |
| `code`, `program`, `document` | Six-digit код подразделения, шифр направления and document designation. Use ПЗ for пояснительная записка. For ДП, ДР and МД, add `number` (учётный номер as a string, preserving leading zeros) and `year`. Use `designation` to replace the entire automatically generated designation only when the full шифр is known. |
| `student`, `group`, `supervisor`, `city`, `year` | Author’s ФИО, group, supervisor’s position and ФИО, city and year, respectively. Use `student_date` and `supervisor_date` for known dates. Keep handwritten signature fields red. |
| `approval`, `head`, `approval_date` | Whether to show the гриф допуска, the department chair’s ФИО and the date, respectively. The гриф is enabled by default for the КР template and graduation papers, and disabled for КП. Before assembly, check applicability under clause 6.2 and set `true` or `false` if needed. |
| `approvals` | For a graduation paper, provide the agreed multiline string for the left-hand approval block with `[[Дата]]` and `[[Подпись]]` fields. The default layout retains the блок нормоконтролёра. |
| `abstract`, `intro`, `conclusion` | Arrays of blocks for the optional аннотация, the введение and the заключение, respectively. From this row onward, keys are at the top level. |
| `sections` | Array of objects with `title` (no number), `level` (1 for a section, 2 for a subsection), and an array of `blocks`. Start at level 1. |
| `sources` | An array of complete entries without sequence numbers or an array of bibliographic objects. |
| `appendices` | An array of objects with an optional name `title` and an array `blocks`. Letters are assigned sequentially. |
| `sheet` | Inside a section or appendix object. `A4` is the default. The options `A4-landscape`, `A3`, and `A3-landscape` are available. Check validity according to sections 7.1.1 and 7.10.6. |

The generator takes титульные листы from `../../materials/references/title/` and styles, рамка, headers and footers from `../../materials/references/contents/avtomaticheskoe.docx`. It adapts the КР sample for КП, ДП for ДР and МД, ЛР for К and Р, and ПП for практика. Use these as a technical starting point. Verify that the form fits the specific work type and assignment. The regulation does not prescribe these filenames or defaults.

## Blocks and references

A paragraph is a single non-empty JSON string in the array of blocks. An object is a dictionary with a single primary key. Use a unique `id` consisting of Latin letters, digits, and underscores, starting with a letter, up to 31 characters. Do not use the reserved source identifiers `source1`, `source2`, and so on. In the paragraph, write `{{id}}` in place of the number. The script creates a bookmark and a REF field. In an appendix, the letter is already included in the number.

```json
[
  "Исходные значения приведены в таблице {{input}}.",
  {"id":"input","table":[["Показатель","Значение"],["Масса, кг","[[Масса]]"]],"caption":"Исходные значения"},
  "Плотность определяют по формуле ({{density}}).",
  {"id":"density","formula":"\\rho=\\frac{m}{V}"},
  "где m — масса, кг,",
  "V — объём, м³.",
  "Зависимость показана на рисунке {{plot}}.",
  {"id":"plot","figure":"plot.png","caption":"[[Название графика]]"}
]
```

- The table must have a rectangular grid with headings in the first row. Format merged cells, complex table breaks, and special units according to the appropriate DOCX template from `../../materials/references/tables/`. Check the height and width of the cells.
- Include only existing PNG or JPEG files alongside the JSON file or in its subdirectory. If an editable chart is required, use the template from `../../materials/references/figures/` and the user’s data. Do not replace editable source objects with a raster image.
- A simple string becomes OMML. For structured fractions, indices, roots, and powers, specify the mathematical part in LaTeX without dollar signs, and escape the backslash in JSON. Compare the rendering with the original formula. If the user requests a different format, prepare the corresponding object separately.
- For source number 1, write `[{{source1}}]` in the text. Submit complete records without a number in the order specified in section 9.1. To generate a record automatically, retrieve the list of schemas using the `python scripts/bibliography.py "../../materials/references/bibliography/elektronnye.docx" --list` command. The record object contains `family` (filename without extension), `variant`, and `fields` with exact names from the schema. If details are missing, use a standard string with red fields. Numbering is updated via Word fields. Bibliographic information is taken from JSON.
- For more complex structures, additional introductory sections, footnotes, or explicitly specified alternative numbering, supplement the copy using local samples. Do not discard unsupported elements to ensure a successful build.
