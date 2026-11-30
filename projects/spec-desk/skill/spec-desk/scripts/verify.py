#!/usr/bin/env python3
"""Check every quote in an answer, summary or comparison against the documents (Spec Desk's verifyQuote rule),
list spec paragraphs no finding covers, check that a correction only brings in numbers its source has,
and save comparison findings as CSV / Excel.

Findings file (JSON), either shape:
  {"points": [{"statement": "...", "citations": [{"ref": "S21", "quote": "exact words"}], "check": {...}}]}
  {"items":  [{"topic": "...", "status": "match|conflict|gap|exclusion|unclear|extra", "sec": "06 41 16",
               "spec": {"ref": "S21", "quote": "..."} | null, "other": {"ref": "O0", "quote": "..."} | null,
               "note": "...", "check": {"status": "confirmed|corrected|disputed", "n": 1, "was": "...", "note": "..."}}]}
S ids come from specbook.py split (work/spec.json), O ids from specbook.py other (work/other.json).

Usage:
  python verify.py WORK findings.json                     report every citation: found / NOT FOUND
  python verify.py WORK findings.json --uncovered "06 41 16"   also list that section's paragraphs no finding cites
  python verify.py WORK findings.json --csv out.csv --xlsx out.xlsx   save a comparison table (Spec Desk's columns)
  python verify.py WORK --fix "corrected statement" --old "old statement" --cites S21 S23
                                                          may this correction be accepted? (numbers must be in the cited text)
Exit code 0 always; read the report.
"""
import argparse, csv, json, os, re, sys


def norm_q(s):
    s = str(s or '').lower()
    s = re.sub(r'[“”"]', '"', s); s = re.sub(r"[‘’']", "'", s); s = re.sub(r'[–—‑−]', '-', s)
    s = re.sub(r'-\s+', '-', s)
    return re.sub(r'\s+', ' ', s).strip()


def verify_quote(quote, source):
    """Same rule as Spec Desk: every part of the quote (split at '...') must appear in the source, ignoring case,
    curly quotes, dash styles and line breaks."""
    if not quote or not source:
        return False
    src = norm_q(source)
    parts = [re.sub(r'^[.,;:]+|[.,;:]+$', '', p.strip()) for p in re.split(r'\.\.\.|…', norm_q(quote))]
    parts = [p for p in parts if len(p) > 3]
    return bool(parts) and all(p in src for p in parts)


NUM = re.compile(r'\d+(?:[./]\d+)?')


def fix_backed(fix, old, sources):
    """A corrected statement may only bring in numbers the cited text contains."""
    old_n = set(NUM.findall(norm_q(old)))
    src_n = set(NUM.findall(norm_q(' '.join(sources))))
    new = [x for x in NUM.findall(norm_q(fix)) if x not in old_n]
    missing = [x for x in new if x not in src_n]
    return not missing, missing


def load_work(work):
    spec = {}
    if os.path.exists(os.path.join(work, 'spec.json')):
        with open(os.path.join(work, 'spec.json')) as f:
            d = json.load(f)
        spec = {r['id']: r for r in d['records']}
        spec['_sections'] = d['sections']
    other = {}
    if os.path.exists(os.path.join(work, 'other.json')):
        with open(os.path.join(work, 'other.json')) as f:
            o = json.load(f)
        other = {c['id']: c for c in o['passages']}
        other['_meta'] = {'name': o['name'], 'kind': o['kind']}
    return spec, other


def resolve(ref, spec, other):
    ref = str(ref or '').strip()
    if ref.startswith('S') and ref in spec:
        r = spec[ref]; return r['text'], f"{r['sec']} {r['label']}, p. {r['page']}".strip()
    if ref.startswith('O') and ref in other:
        c = other[ref]; return c['text'], f"{other['_meta']['kind']} {c['where']}"
    return None, None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('work'); ap.add_argument('findings', nargs='?')
    ap.add_argument('--uncovered', action='append', default=[])
    ap.add_argument('--csv'); ap.add_argument('--xlsx')
    ap.add_argument('--fix'); ap.add_argument('--old', default=''); ap.add_argument('--cites', nargs='*', default=[])
    a = ap.parse_args()
    spec, other = load_work(a.work)

    if a.fix is not None:
        srcs = [resolve(c, spec, other)[0] or '' for c in a.cites]
        ok, missing = fix_backed(a.fix, a.old, srcs)
        print('ACCEPTABLE: every new number is in the cited text.' if ok else f"NOT ACCEPTABLE: {', '.join(missing)} not found in the cited text. Mark the item disputed and show the suggestion for a person.")
        return
    if not a.findings:
        sys.exit('Give a findings file, or --fix.')
    with open(a.findings) as f:
        data = json.load(f)
    rows, bad, good, cited = [], 0, 0, set()
    if 'items' in data:
        print(f"{len(data['items'])} comparison findings")
        for k, it in enumerate(data['items'], 1):
            marks = []
            for side in ('spec', 'other'):
                c = it.get(side)
                if not c: continue
                text, label = resolve(c.get('ref'), spec, other)
                ok = bool(text) and verify_quote(c.get('quote'), text)
                c['found'] = ok; c['label'] = label or f"unknown reference {c.get('ref')}"
                if side == 'spec' and text: cited.add(c['ref'])
                good += ok; bad += not ok
                if not ok: marks.append(f"{side} quote NOT FOUND in {c['label']}")
            chk = (it.get('check') or {}).get('status', '')
            print(f"  {k}. [{it.get('status')}] {it.get('topic')}{' (' + chk + ')' if chk else ''}" + (' -- ' + '; '.join(marks) if marks else ' -- quotes found'))
            rows.append(it)
    else:
        pts = data.get('points', [])
        print(f"{len(pts)} statements")
        for k, p in enumerate(pts, 1):
            marks = []
            for c in p.get('citations', []):
                text, label = resolve(c.get('ref'), spec, other)
                ok = bool(text) and verify_quote(c.get('quote'), text)
                c['found'] = ok; c['label'] = label or f"unknown reference {c.get('ref')}"
                if text and str(c.get('ref', '')).startswith('S'): cited.add(c['ref'])
                good += ok; bad += not ok
                if not ok: marks.append(f"quote NOT FOUND in {c['label']}")
            if not p.get('citations'): marks.append('no source cited')
            chk = (p.get('check') or {}).get('status', '')
            print(f"  {k}. {p.get('statement', '')[:90]}{' (' + chk + ')' if chk else ''}" + (' -- ' + '; '.join(marks) if marks else ' -- quotes found'))
    print(f"\nQuotes found: {good}. Not found: {bad}." + (' Anything not found must be re-read and corrected from the text, or marked disputed for a person.' if bad else ''))
    checks = {}
    for x in data.get('items', data.get('points', [])):
        s = (x.get('check') or {}).get('status')
        if s: checks[s] = checks.get(s, 0) + 1
    if checks: print('Check status: ' + ', '.join(f'{v} {k}' for k, v in checks.items()))
    with open(a.findings, 'w') as f:
        json.dump(data, f, indent=1)

    for secq in a.uncovered:
        secq_n = secq.replace(' ', '')
        recs = [r for k, r in spec.items() if not k.startswith('_') and r['sec'].replace(' ', '') == secq_n and r['kind'] == 'para' and len(r['text']) >= 30]
        miss = [r for r in recs if r['id'] not in cited]
        print(f"\n{secq}: {len(recs) - len(miss)} of {len(recs)} paragraphs are cited by a finding." + (' Not covered yet (read these again and report on each):' if miss else ''))
        for r in miss:
            print(f"  [{r['id']}] ({r['sec']} {r['label']}, p. {r['page']}) {r['text'][:160]}")

    if (a.csv or a.xlsx) and 'items' in data:
        kind = (other.get('_meta') or {}).get('kind', 'Other document')
        head = ['Status', 'Spec section', 'Topic', 'Spec quote', 'Spec reference', 'Spec quote verified', f'{kind} quote', f'{kind} reference', f'{kind} quote verified', 'Note', 'Checked']
        table = [head]
        order = ['conflict', 'gap', 'exclusion', 'unclear', 'extra', 'match']
        for it in sorted(rows, key=lambda x: order.index(x.get('status')) if x.get('status') in order else 9):
            s, o, chk = it.get('spec') or {}, it.get('other') or {}, it.get('check') or {}
            checked = {'confirmed': 'Confirmed', 'corrected': 'Corrected (was: ' + str(chk.get('was', '')) + ')', 'disputed': 'NEEDS A PERSON: ' + str(chk.get('note', ''))}.get(chk.get('status'), '')
            table.append([str(it.get('status', '')).capitalize(), it.get('sec', ''), it.get('topic', ''), s.get('quote', ''), s.get('label', ''), ('Yes' if s.get('found') else 'No') if s else '',
                          o.get('quote', ''), o.get('label', ''), ('Yes' if o.get('found') else 'No') if o else '', it.get('note', ''), checked])
        if a.csv:
            with open(a.csv, 'w', newline='', encoding='utf-8-sig') as f:
                csv.writer(f).writerows(table)
            print(f'\nSaved {a.csv}')
        if a.xlsx:
            import openpyxl
            from openpyxl.styles import Font, PatternFill, Alignment
            wb = openpyxl.Workbook(); ws = wb.active; ws.title = 'Comparison'
            for r in table: ws.append(r)
            for c in ws[1]: c.font = Font(bold=True)
            fills = {'Conflict': 'F8D7DA', 'Gap': 'FFF3CD', 'Exclusion': 'FFE5D0', 'Unclear': 'E2E3E5', 'Extra': 'DCEBFA', 'Match': 'D4EDDA'}
            for row in ws.iter_rows(min_row=2):
                fc = fills.get(row[0].value)
                if fc: row[0].fill = PatternFill('solid', fgColor=fc)
                for c in row: c.alignment = Alignment(wrap_text=True, vertical='top')
            for col, w in zip('ABCDEFGHIJK', [11, 11, 26, 45, 22, 10, 45, 22, 10, 50, 30]):
                ws.column_dimensions[col].width = w
            ws.freeze_panes = 'A2'
            wb.save(a.xlsx)
            print(f'Saved {a.xlsx}')


if __name__ == '__main__':
    main()
