# Comparing a document against the spec

## Steps

1. `python scripts/specbook.py split BOOK.pdf --work work` (if not done) and
   `python scripts/specbook.py other DOC --work work --kind Proposal` (or Contract, Scope letter, Submittal, Addendum,
   Estimate). PDF, Excel, CSV, Word and text work. It prints the passages when the document is under about 70,000
   characters; otherwise use `specbook.py search-other work "<section title and key words>"` per section to pull the
   related passages, and say so in the findings' notes ("not found in the passages shown") for gaps.
2. For each spec section: `specbook.py section work "<number>"`. If a section is very long, take it in parts of about
   30,000 characters (`--skip`).
3. Write findings for **every distinct requirement** in the section, minor ones included: submittals, mockups, testing,
   warranties, extra materials, coordination. Also list things in the other document that relate to this section's
   scope but aren't required, as `extra`.
4. Save all findings to one JSON file and run
   `python scripts/verify.py work findings.json --uncovered "<section>" [--uncovered ...]`.
5. Run the re-checking loop (`checking.md`) with the comparison checks below.
6. `python scripts/verify.py work findings.json --xlsx "<name> - comparison.xlsx"` (and `--csv` if wanted). Present
   conflicts, then gaps, exclusions, unclear items, extras, matches.

## Statuses

| Status | Meaning |
| --- | --- |
| match | The other document states the requirement consistently |
| conflict | It states something different: value, product, manufacturer, duration, standard, quantity |
| gap | It doesn't address the requirement |
| exclusion | It explicitly excludes, limits or qualifies it ("by others", "not included", "excluded") |
| unclear | It mentions it too vaguely to tell |
| extra | It includes something this section doesn't require |

## Findings format

```json
{"items": [
  {"topic": "Hinges", "status": "conflict", "sec": "06 41 16",
   "spec": {"ref": "S21", "quote": "Hinges: Concealed European-style, self-closing, 170 degree opening"},
   "other": {"ref": "O0", "quote": "Blum concealed self-closing hinges, 110 degree opening"},
   "note": "Spec: 170 degree opening; proposal: 110 degree."}
]}
```
`spec` is null for extras; `other` is null for gaps. The note gives the exact values on each side. Quotes are verbatim,
5 to 25 words.

## Comparison checks in the loop

- **Matches, conflicts and exclusions whose quotes both verify:** re-read both cited texts and decide the status again.
  Same status → confirmed. A different status is a correction only if it's backed by a quote from the other document
  that verifies. A bare "gap" can't overturn an item whose other-document quote was found: mark it disputed and keep
  the quote.
- **Gaps, unclear items, and any item whose quote doesn't verify:** search the other document afresh
  (`specbook.py search-other work "<topic, spec text, note>"`) and look for different wording, abbreviations,
  exclusions and alternates (e.g. "Edges: 3 mm PVC" is edgebanding). Found with a verified quote → corrected to the
  right status. Still nothing → confirmed as a gap. A match or conflict whose quote still can't be found → disputed.
- **Uncovered paragraphs:** every paragraph `--uncovered` lists gets a finding (or is a heading or pure boilerplate
  you can name as such).
- Watch for written-out numbers: "One-year warranty" vs "two-year warranty" is a conflict.
