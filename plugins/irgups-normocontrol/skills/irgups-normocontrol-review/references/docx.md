# Analyzing a DOCX file without editing

## Getting started

Execute the commands yourself if the client provides a terminal and the file is available locally. You’ll need Python 3 and `python-docx>=1.1.2,<2.0` from the project’s dependencies. The path to the script is specified relative to the skill directory. Pass the absolute path to the file as a separate argument. On Windows, you can use `py -3` instead of `python`.

```sh
python -B -X utf8 scripts/inspect_docx.py "/путь/к/работе.docx"
```

The command reads the DOCX file and outputs JSON to the terminal. Do not redirect the output to the source document. For internal regulatory documents, add `--vnd`. Do not apply this flag to ВКР or other student assignments. If the document type is unknown, first verify it if it affects the check.

If Python, libraries, or file access are unavailable, use the built-in document reader, page viewer, or a PDF of the same version. If an error occurs while opening the file, request a readable copy. Do not interpret empty output or an error as a successful check.

## Interpreting the results

1. Read `sections_mm`. Each pair gives sheet width and height in millimeters for a Word section. Allowing for rounding, 210.01 × 297 corresponds to А4. Distinguish Word sections from chapters of the paper.
2. `paragraphs_seen` is the number of available non-empty paragraphs, including tables. This is not the number of pages. `paragraphs_with_unknowns` indicates the number of paragraphs from which at least one value of this property could not be extracted. Do not substitute arbitrary default values.
3. `candidate_count` gives the number of locations to investigate. Determine the violation count separately. For each entry in `candidates`, check its text and style context. `А3` means the third paragraph, counting empty ones. `Т2[3,1]/А1` means the second table, third row, first grid column and first paragraph in that cell. A nested table adds its own prefix. Merged cells are counted once.
4. `samples` shows the first instance of each suspicious combination of font, size and color within a paragraph. `run` is the sequence number of the text run, `pt` is the кегль in points and `rgb` is the explicitly specified color (black is `000000`). A value of `null` means unknown. For academic work, assess 12 pt separately in a body paragraph and in a table under clause 7.1.3. Exclude auxiliary text, special characters, formulas, subscripts, superscripts and other elements requiring separate judgment.
5. `spacing_multiple` is the line spacing multiplier. `spacing_pt` — value in points when using a different specification method, such as «точно» or «минимум». Do not compare points with a multiplier of 1.5. `first_line_mm` reflects the property of the first line. Verify the alignment method, lists, tab stops, and the actual text boundary. A zero indent on the титульный лист or in a caption does not in itself indicate a violation.
6. If `next_start` contains a number, repeat the command with `--start` and that number. By default, 25 observations are returned. An example of the next batch is `--start 26 --limit 25`. Do not consider a single batch to be a complete check.

## Additional requirements

The script examines direct properties, character and paragraph style chains, regular paragraphs, hyperlinks, and tables. It does not replicate all of Word’s formatting rules. Themes, table styles, list settings, document defaults, automatic color, tracked changes, and the contents of fields, shapes, footnotes, and headers and footers require separate verification. For questionable sections, check the actual formatting in the editor or in a PDF with accessible text properties.

For structure, captions, and cross-references, read the document itself. For page count, table of contents, рамки, pagination and breaks, review the rendered pages. If only JSON is available, limit your output to observations and explicitly identify any omissions.

The full plugin also includes the `normocontrol.py review` command. If a user has submitted a report using it, double-check each comment against the source text. In particular, the number of paragraphs does not determine the necessity of a table of contents, word matches do not confirm the presence of a structural element, and the manual review flag does not constitute a violation.
