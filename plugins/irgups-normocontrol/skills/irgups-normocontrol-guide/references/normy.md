# Question map

The files are located in `../../materials/normocontrol/` relative to the skill directory. Pages are listed in the order of the PDF pages. For each question, read the relevant row and the corresponding clause.

| Question | Where to Look | What to Distinguish |
|---|---|---|
| To whom does the regulation apply? | Sections 1 and 4, `01-oblast.md`, `04-obshchie-polozheniya.md`, pp. 4–6 | Scope of application and possible use for individual reports |
| Which ГОСТ is referenced? | Section 2, `02-standarty.md`, pp. 4–5 | Reference to the standard and the text of the standard itself |
| What do the terms mean? | Section 3, `03-terminy.md`, p. 5. For other terms, see the relevant clause | Section 3 defines нормоконтроль and нормоконтролёр. Do not pass off an explanation in your own words as a definition from the document |
| Who reviews the work and when should it be signed? | Section 5, `05-procedura.md`, pp. 6–8 | For ВКР and курсовые работы and курсовые проекты, two stages are recommended in section 5.1.7 |
| Which sections are required? | Section 6.1, `06-01-struktura.md`, p. 8 | Required elements are marked with an asterisk |
| Титульный лист, грифы, шифр | Clause 6.2, `06-02-titul.md`, приложение Б, pp. 8–9, 33–34 | Type of work, код подразделения, field of study and шифр документа are separate fields. For ВКР, check the учётный номер and year |
| Код кафедры | Приложение А, таблица А.1, `prilozhenie-a.md`, pp. 31–32 | Match the full name, abbreviation and six-digit code in the same row. If multiple matches remain, ask which unit is intended |
| Аннотация and содержание | Sections 6.3–6.4, `06-03-annotaciya.md`, `06-04-soderzhanie.md`, pp. 9–10 | If the paper is 10 pages or fewer, the table of contents may be omitted |
| Нормативные ссылки, сокращения | Sections 6.5–6.6, `06-05-ssylki.md`, `06-06-sokrashcheniya.md`, p. 10 | Distinguish a separate list of designations from a bibliography |
| Введение, основная часть, заключение | Sections 6.7–6.9, `06-07-vvedenie.md`, `06-08-osnovnaya-chast.md`, `06-09-zaklyuchenie.md`, pp. 10–11 | Explain the required structure. Writing the section belongs to create |
| Sheet, font, spacing, indentation, length | Clauses 7.1.1–7.1.5, `07-01-stranica.md`, pp. 11–12 | For academic work, the required кегль is 14 pt. Tables also allow 12 pt. The limit of 100 sheets including appendices applies to ВКР |
| Рамка and основная надпись | Section 7.1.2, `07-01-ramka.md`, `prilozhenie-i.md`, pp. 11, 43–45 | The титульный лист is excluded. Do not confuse the distance from the рамка to the text with the margins from the edge of the page |
| Headings, lists, and pagination | Section 7.2, `07-02-zagolovki.md`, `07-02-numeraciya.md`, pp. 12–13 | The титульный лист is counted, but no page number is printed on it |
| Numbers, units, formulas | Sections 7.3–7.4, `07-03-izlozhenie.md`, `07-04-formuly.md`, pp. 13–16 | Order of symbol explanations, numbering within a section and in the appendix |
| Figure captions | Section 7.5, `07-05-risunki.md`, приложение Ж, pp. 16–17, 40–42 | Number, optional title, and explanations |
| Table, its continuation, and cells | Section 7.6, `07-06-tablicy.md`, `07-06-perenos.md`, `07-06-yacheyki.md`, pp. 17–22 | Note the exception in Section 7.6.7 for tables prepared using software and the special case in Section 7.10.12 |
| Footnotes, notes, and examples | Subsections 7.7–7.9, `07-07-snoski.md`, `07-08-primechaniya.md`, `07-09-primery.md`, pp. 22–23 | Distinguish between a footnote symbol, a table note, and a separate note |
| Appendices | Subsections 6.11 and 7.10, `06-11-prilozheniya.md`, `07-10-prilozheniya.md`, pp. 11, 23–24 | Order of references, letters, and separate numbering of objects within each appendix |
| Список источников | Clause 6.10 and Section 9, `06-10-spisok.md`, `09-01-bibliografiya.md`, `09-02-zapisi.md`, pp. 11, 25–29 | Grouping methods and sample entries. Do not require strictly alphabetical order |

## How to interpret search results

- The `--section` option searches for the start of a clause or a heading. If the clause continues in the next file, read the continuation. For 7.6, check all three files on the topic.
- The `--text` option searches for a literal substring, ignoring case and treating «ё/е» as equivalent. If necessary, shorten the query to the word stem.
- The `--department` option restricts the search to rows in таблица А.1. It looks for exact matches first. Do not use the first partial match alone to choose among several departments.

The search displays no more than five matches at a time. If field `next_start` contains a number, repeat the command with `--start` and that number.
