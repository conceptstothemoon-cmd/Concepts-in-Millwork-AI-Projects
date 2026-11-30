# Citations, verification and the re-checking loop

## Citation format

Spec paragraphs are `S<n>` (from `specbook.py split`); the other document's passages are `O<n>` (from
`specbook.py other`). Every statement carries at least one citation: the id plus an exact quote of 5 to 25 words copied
from that paragraph. A long quote may skip words with `...` between parts; each part must still be copied exactly.

Points file (Ask, summaries, drawing answers):
```json
{"points": [
  {"category": "Products", "statement": "Hinges are concealed European-style, self-closing, 170 degree opening, BHMA A156.9 Grade 1.",
   "citations": [{"ref": "S21", "quote": "Hinges: Concealed European-style, self-closing, 170 degree opening"}],
   "check": {"status": "confirmed", "n": 1, "note": "Matches 2.2.A."}}
]}
```
Comparison file: see `compare.md`.

`verify.py work FILE.json` marks each citation `found: true/false` in the file and prints a report. It accepts
differences in case, curly vs straight quotes, dash styles and line breaks, nothing else.

## The loop

Run after the first answer is written, before presenting it. Track the round number.

Each round:
1. **Look for misses.** Read the cited section(s) or the searched paragraphs again, slowly, for requirements the answer
   is missing or gets wrong: values, units, standards, manufacturers, model numbers, submittals, mockups, testing,
   warranties, extra materials, coordination, execution, exceptions, "or equal". For comparisons, start from the list
   `verify.py --uncovered "<section>"` prints. Add each new item with its citations and `"round": N`. Don't add near
   duplicates of existing items.
2. **Verify the open items.** An item is open if it has no `check` yet, or its check is `corrected` or `disputed` with
   `n` < 2 (each item gets at most two looks). Run `verify.py` first, then re-read each open item against the text
   it cites, strictly (numbers, units, standards, product names, conditions):
   - The text says exactly this and the quotes verify → `{"status": "confirmed", "n": n+1}`. If the item had been
     corrected, keep `corrected` and its `was`, add "checked again and confirmed" to the note.
   - Close, but a value or condition is wrong → a correction. Accept it only if (a) the item's quotes verify, (b) every
     number the correction brings in is in the cited text (`verify.py work --fix "<new>" --old "<old>" --cites S..`
     says ACCEPTABLE), and (c) the item hasn't been corrected before. Then `{"status": "corrected", "n": n+1,
     "was": "<old statement or status>", "note": "<why>"}` and update the item.
   - Otherwise → `{"status": "disputed", "n": n+1, "note": "<why, plus 'Suggested: ...' if you have a fix>"}`.
     A quote that doesn't verify is disputed unless you can re-quote the same claim exactly from the text.
3. **Count** items added and items whose status changed. If both are zero, the loop has settled: stop. Otherwise start
   the next round. Stop after 5 rounds regardless, and say it was stopped at the limit while still changing things.

For comparisons, the per-item checks are in `compare.md` (re-reading both sides, and a fresh search of the other
document for gaps).

## Why these rules

- Quotes are checked by a script because a model can produce a quote that sounds right and isn't in the document.
- A correction needs text behind it for the same reason: a "fix" that brings in a value the document doesn't contain is
  a new error, not a correction.
- At most one correction per item stops an answer from flip-flopping between readings; a second disagreement means a
  person should look.
- Rounds stop when nothing changes, so short answers cost one round and long ones get the attention they need.

## Reporting

End with: rounds run and why the loop stopped ("settled after round 2"), counts (confirmed, corrected, added on a later
look, need a person), then each disputed item with its note. In tables, add a "Checked" column: Confirmed / Corrected
(was: ...) / NEEDS A PERSON: reason.
