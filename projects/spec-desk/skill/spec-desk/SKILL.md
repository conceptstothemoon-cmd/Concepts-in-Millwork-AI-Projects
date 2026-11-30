---
name: spec-desk
description: Concepts in Millwork's Spec Desk method for construction documents. Use it whenever someone works with a construction spec book / project manual (CSI MasterFormat sections like 06 41 16), asks what a spec requires (hinges, casework grade, countertops, submittals, warranties), wants a spec section summarized with sources, compares a proposal, contract, scope letter, submittal or estimate against the spec, checks drawing sets for sheet numbers and references (5/A-501, RE:), turns an estimate into a room schedule or a Microvellum import file, or splits a large spec book or drawing set PDF by section, by sheet or by file size. Use it even when the person doesn't say "Spec Desk", for any millwork, casework or architectural woodwork document question where answers must cite the exact paragraph and page.
---

# Spec Desk

This skill does what Concepts in Millwork's (CIM) Spec Desk tool does, in a conversation: read spec books and other
construction documents, answer from them with exact citations, compare documents, check drawing sets, prepare
Microvellum data and split big PDFs. The scripts are ported from Spec Desk, so sections, paragraph numbers and checks
come out the same as in the Spec Desk page.

## Ground rules (why the method looks the way it does)

- **A person decides.** Flag differences and show the evidence; don't declare errors. A difference such as 34" vs 36"
  is not automatically wrong: fillers, scribes and field dimensions are often intentional. Say "possibly intentional"
  when that could be the reason.
- **No summarizing to fit.** Work from whole sections or from the paragraphs a keyword search finds, never from a
  condensed version of the book. A missed requirement costs CIM money; a long answer costs a minute of reading.
- **Every claim is checkable.** Each statement cites a paragraph id (S12 for the spec, O7 for the other document) and
  an exact quote of 5 to 25 words copied from it. `scripts/verify.py` then checks every quote against the text. A quote
  it can't find is a red flag: re-read and fix it from the text, or mark the item for a person. Never present an
  unverified quote as fact.
- **Keep values exactly as written.** Units, standards, product names, model numbers and "or equal" language as the
  document states them. Don't round, convert or merge different values unless asked.
- **Check every answer** with the re-checking loop below before presenting it.

## Setup

Scripts live in this skill's `scripts/` folder and need Python 3 with `pdfplumber`, `pypdf` and `openpyxl` (normally
preinstalled; otherwise `pip install pdfplumber pypdf openpyxl`). Use one work folder per job (e.g. `work/`); the
scripts save what they read there so later steps reuse it. Run any script with `--help` for its options.

## What to do for each kind of request

### Open a spec book (always first when a spec book is involved)

```
python scripts/specbook.py split BOOK.pdf --work work
```
It prints every section (number, title, PDF pages, paragraph count), pages with no text layer (scanned: need OCR),
pages outside any section, and per-section issues (no END OF SECTION, footer page numbers that jump, a section that
reappears). Mention any issues briefly: they tell the person where the book itself may have problems or where reading
was weak. A 900-page book takes about a minute.

### Ask the spec / find requirements

1. Find the paragraphs: `python scripts/specbook.py search work "QUESTION WORDS" [--section "06 41 16"]`. Use the words
   the spec would use (product names, standards, "hinges", "submittals") and search again with other terms if the first
   search looks thin. When the question names a section, or a topic lives in one section, read the whole section with
   `specbook.py section work "06 41 16"` instead: complete beats clever.
2. Answer from those paragraphs only: a 2 to 4 sentence direct answer, then the points, each with its citations (id +
   exact quote). Note disagreements between paragraphs and say what the paragraphs read don't cover.
3. Save the points as JSON (`{"points": [...]}`, shape in `references/checking.md`), run
   `python scripts/verify.py work points.json`, then run the re-checking loop.
4. Present: answer, points with "Section 06 41 16 2.2.A, p. 2" style references and the quotes, what wasn't covered, and
   the check summary (see Output).

### Summarize a section with sources

Read the whole section (`specbook.py section`). Be exhaustive rather than brief: everything a subcontractor would need to
price, submit, build, test or warranty (manufacturers and models, performance values, standards, finishes, submittals,
mockups, testing, warranties, extra materials, coordination, execution). Group by category (Scope, Products,
Performance, Submittals, Quality assurance, Testing, Warranty, Execution, Coordination, Other). Cite every point, verify,
run the loop. Offer the summary as a Word or Excel file if they'll share it.

### Compare a proposal, contract, scope letter, submittal or estimate against the spec

Read `references/compare.md` first: it has the statuses, the findings format and how to handle long documents.
In short: `specbook.py other DOC --work work --kind Proposal`, then for each chosen spec section produce findings for
every requirement (match, conflict, gap, exclusion, unclear, and "extra" for things the other document adds), verify
with `verify.py --uncovered "<section>"`, run the loop, and save the table with `verify.py ... --xlsx comparison.xlsx`.
If the person doesn't name sections, suggest the millwork ones (06 20 00 finish carpentry, 06 40 00 / 06 41 00
architectural woodwork and casework, 12 36 00 countertops) and ask before doing more than a handful: each section is a
substantial piece of work.

### Drawing sets: sheet numbers, references and tags

```
python scripts/drawings.py sheets SET.pdf
python scripts/drawings.py check ARCH.pdf SHOP.pdf --kinds Architectural "Shop drawings"
```
`check` reports references to sheets that aren't in the loaded sets, duplicate sheet numbers, sheet index vs sheets in
the PDF, pages with no sheet number, and where finish tags (PL-1, SS-1) and CIM item tags (201.01) appear. CIM's drawing
conventions are in `references/cim-conventions.md`. CAD plots with no text layer get their sheet number from the
AutoCAD plot stamp; their RE: references can only be read from the picture, so say so.

Questions about what a drawing shows (a dimension, a countertop height): read the sheet's text with positions, and if
needed render the page as an image to look at it (pdfplumber `page.to_image(resolution=150)`). Quote values exactly as
they appear in the text; label anything read only from the picture as "read from the image". A full shop drawing vs
architect elevation review with side-by-side close-ups is better done in the Spec Desk page; say so if asked for one.

### Estimate to room schedule or Microvellum

```
python scripts/estimate.py ESTIMATE.xlsx --show
python scripts/estimate.py ESTIMATE.xlsx --schedule room-schedule.xlsx
python scripts/estimate.py ESTIMATE.xlsx --template "file Microvellum imports.xlsx" --units in --out microvellum.csv
```
The script finds the tab and header row itself, treats ITEM TO BE PRICED as the item number and DESCRIPTION as the
product name, skips charge lines with no item number (freight, tax, overhead...) and names them, never skips a line for
being $0, and converts dimensions (LENGTH counts as width) when asked. When the layout has a Material column but no
Finish column, the estimate's finish tags (PL-1, QZ-1) go in Material; say so. Always tell the person which lines were skipped and
which columns were used, so they can catch a wrong guess. Ask which units Microvellum expects if they didn't say
(as written, decimal inches, or mm), and ask for a file Microvellum already imports to copy its exact columns; without
one the script uses a starter layout. Details in `references/cim-conventions.md`.

### Split a big PDF

```
python scripts/specbook.py pdfs BOOK.pdf --work work --out "BOOK - split by section.zip"
python scripts/drawings.py split-sheets SET.pdf --out "SET - split by sheet.zip"
python scripts/drawings.py split-size FILE.pdf --mb 25 --out "FILE - parts under 25 MB.zip" [--spec-work work]
```
By section: one PDF per CSI section in Division folders, front matter separately, plus the section index. By sheet: one
PDF per sheet named "<sheet number> <title>.pdf" in folders by series (A/, M/...). By size: parts under the limit for
email or upload, keeping each sheet (or, with `--spec-work`, each section) whole and saying when one is bigger than the
limit on its own. Report what was made and hand over the ZIP.

## The re-checking loop (run it on every AI answer: Ask, summaries, comparisons, drawing questions)

Spec Desk re-checks every answer in rounds until a round changes nothing (at most 5). Do the same; the rules and the
`check` record are in `references/checking.md`. Each round:

1. **Look for misses:** read the source paragraphs again (for comparisons, start from `verify.py --uncovered`) and add
   any requirement or point the answer left out.
2. **Verify each item** that isn't settled yet against the text it cites: confirmed, corrected, or disputed.
3. **Stop** when a round adds nothing and changes nothing.

Corrections are only accepted when backed by text in the document: the item's quotes must verify, and any number the
correction brings in must be in the cited text (`verify.py work --fix "new" --old "old" --cites S21`). Each item is
corrected at most once; anything else becomes **disputed: needs a person**, with the suggested correction shown. Don't
quietly drop disputed items: they are the most useful part of the answer for the reviewer.

## Output

- Lead with the answer or the key differences (conflicts, gaps, exclusions first), then the detail.
- Cite as "06 41 16 2.2.A, p. 2" (section, paragraph, PDF page) with the quote; for the other document, its page.
- End with a short check summary, e.g. "Checked in 2 rounds: 18 confirmed, 1 corrected, 2 added on a second look,
  1 needs a person", and list the items that need a person with the reason.
- For comparisons and schedules, also save an Excel file (and CSV if asked) and give it to the person.
- Keep a person in charge: "possibly intentional", "not found in the passages read", "read from the image" are honest
  labels, not weaknesses.

## Privacy

These are client and company documents. On a personal Claude plan (Free, Pro, Max), chats can be used for model training
unless "Help improve Claude" is off in settings; CIM's company documents belong in a Claude Team or Enterprise account.
If someone pastes pricing or client documents and you can tell they're on a personal account, mention this once.
