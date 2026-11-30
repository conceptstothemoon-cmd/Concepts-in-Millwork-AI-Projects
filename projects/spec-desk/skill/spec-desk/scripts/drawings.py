#!/usr/bin/env python3
"""Drawing sets and PDF splitting, ported from Spec Desk.

  sheets  find each page's sheet number (title block, lower right; or the AutoCAD plot stamp ...\\M.01.dwg on CAD plots
          with no text layer) and sheet title
  check   across one or more sets: references to sheets that aren't in the loaded sets (5/A-501, SEE A-502, RE: 3/A-501),
          duplicate sheet numbers, sheet index vs the sheets actually in the PDF, pages with no sheet number,
          finish tags (PL-1, SS-1, QZ-1) and CIM item tags (201.01) with where they appear
  split-sheets   one PDF per sheet, named "<sheet> <title>.pdf", in folders by series (A/, M/...), with a sheet list, as a ZIP
  split-size     parts under a size limit for email or upload, keeping each sheet whole (drawings) or each CSI section
                 whole (spec book: give --spec-work from specbook.py split), with a parts list, as a ZIP

Usage:
  python drawings.py sheets SET.pdf
  python drawings.py check ARCH.pdf SHOP.pdf --kinds Architectural "Shop drawings"
  python drawings.py split-sheets SET.pdf --out set-by-sheet.zip
  python drawings.py split-size FILE.pdf --mb 25 --out parts.zip [--spec-work WORK]
"""
import argparse, csv, io, json, os, re, sys, zipfile
from collections import defaultdict

IDRX = re.compile(r'(?<![A-Za-z0-9])([A-Z]{1,3})[-.]?(\d{1,3}(?:\.\d{1,3})?[A-Za-z]?(?:\.\d{1,2})?)(?![A-Za-z0-9])')
WHOLEID = re.compile(r'^(?:(?:SHEET|DWG|DRAWING)\.?\s*(?:NO\.?|NUMBER|#)?\s*:?\s*)?([A-Z]{1,3})[-.]?(\d{1,3}(?:\.\d{1,3})?[A-Za-z]?(?:\.\d{1,2})?)$')
REF_STD = re.compile(r'\b(ASTM|ANSI|AWS|ICC|NFPA|UL|ASME|AISC|AAMA|ASCE|ACI|ISO|IBC|ADA|CSA|SAE|BHMA|TYPE|GRADE|NO\.?|#)\s*$', re.I)
REF_CUE = re.compile(r'(?:\bSEE|\bREF\.?|\bRE\s*:|\bSHEET|\bSHT\.?|\bDWG\.?|\bON|\bPER|\bDETAIL|\bDET\.?|\bELEV\.?|\bELEVATION|\bSECTION|\bSECT\.?|\bSIM\.?|\bAT|\bFROM|[,;&]|\bAND)\s*[:#]?\s*$', re.I)
STAMPRX = re.compile(r'\\([^\\]+?)\.dwg\s*,', re.I)
TAGRX = re.compile(r'(?<![A-Za-z0-9/.\-])([A-Z]{1,4})(-?)(\d{1,3}[A-Z]?)(?![A-Za-z0-9/])')
TAG_STOP = {'NO', 'REV', 'PG', 'PH', 'OC', 'X', 'NTS', 'TYP', 'MAX', 'MIN', 'EQ', 'SIM', 'AFF', 'DIA', 'GA', 'GAUGE', 'QTY', 'LF', 'SF'}
TB_SKIP = re.compile(r'^(?:SHEET(?:\s+(?:NO|NUMBER|TITLE))?|SCALE|DATE|DRAWN|CHECKED|PROJECT|JOB|REV(?:ISION)?S?|ISSUE[DS]?|NO\.?|SEAL|KEY ?PLAN|NORTH|PHASE|FOR CONSTRUCTION|NOT FOR CONSTRUCTION)\b|^[\d\s/.:,-]+$|\d{1,2}/\d{1,2}/\d{2,4}|\.dwg\b', re.I)
FINISH = re.compile(r'^(PL|SS|WD|QZ|SSM|LAM|MEL|VN|ST|MTL)-')


def shape(pre, num):
    m = re.match(r'^\d+', str(num))
    return f"{pre}|{len(m.group(0)) if m else 0}|{1 if re.search(r'[.]\d', str(num)) else 0}"


def read_set(path):
    """Text pieces per page with positions (0..1 across and down), merged into runs on one line like Spec Desk."""
    import pdfplumber
    pages = []
    with pdfplumber.open(path) as pdf:
        for n, page in enumerate(pdf.pages, 1):
            W, H = float(page.width), float(page.height)
            words = page.extract_words(keep_blank_chars=False, use_text_flow=False, extra_attrs=['size', 'upright'])
            hz = sorted([w for w in words if w.get('upright', True)], key=lambda w: (round(w['top'], 1), w['x0']))
            chunks = []
            for w in hz:
                h = float(w.get('size') or (w['bottom'] - w['top']) or 6)
                last = chunks[-1] if chunks else None
                if last and abs(last['top'] - w['top']) < last['h'] * 0.3 and w['x0'] - last['x1'] < last['h'] * 0.45 and w['x0'] >= last['x0']:
                    gap = w['x0'] - last['x1']
                    last['s'] += (' ' if gap > last['h'] * 0.15 else '') + w['text']; last['x1'] = w['x1']; last['h'] = max(last['h'], h)
                else:
                    chunks.append({'s': w['text'], 'x0': w['x0'], 'x1': w['x1'], 'top': w['top'], 'bottom': w['bottom'], 'h': h})
            for w in words:
                if not w.get('upright', True):
                    chunks.append({'s': w['text'], 'x0': w['x0'], 'x1': w['x1'], 'top': w['top'], 'bottom': w['bottom'], 'h': float(w.get('size') or 6)})
            for c in chunks:
                c['nx'] = (c['x0'] + c['x1']) / 2 / W; c['ny'] = (c['top'] + c['bottom']) / 2 / H
            pages.append({'n': n, 'chunks': chunks, 'annots': len(page.annots or [])})
            page.flush_cache()
    return pages


def detect_sheet(pg):
    corner = [c for c in pg['chunks'] if c['nx'] >= 0.55 and c['ny'] >= 0.55]
    maxh = max((c['h'] for c in corner), default=0)
    best, bs = None, -1
    for i, c in enumerate(pg['chunks']):
        m = WHOLEID.match(c['s'].strip())
        if not m or c['nx'] < 0.55 or c['ny'] < 0.55 or c['h'] < maxh * 0.45: continue
        score = c['h'] * 3 + c['nx'] * 10 + c['ny'] * 10
        if score > bs:
            bs = score
            best = {'prefix': m.group(1), 'num': m.group(2), 'key': (m.group(1) + m.group(2)).upper(),
                    'disp': re.sub(r'^(?:SHEET|DWG|DRAWING)\.?\s*(?:NO\.?|NUMBER|#)?\s*:?\s*', '', m.group(0)), 'ci': i}
    if best: return best
    for i, c in enumerate(pg['chunks']):
        m = STAMPRX.search(c['s'])
        if not m: continue
        name = m.group(1).strip()
        idm = re.match(r'^([A-Z]{1,3})[-.]?(\d{1,3}(?:\.\d{1,3})?[A-Za-z]?)$', name)
        if idm: return {'prefix': idm.group(1), 'num': idm.group(2), 'key': (idm.group(1) + idm.group(2)).upper(), 'disp': name, 'ci': i, 'fromStamp': True}
        return {'prefix': None, 'num': None, 'key': 'DWG:' + name.upper(), 'disp': name, 'ci': i, 'fromStamp': True}
    return None


def sheet_title(pg):
    sh = pg['chunks'][pg['sheet']['ci']] if pg.get('sheet') and pg['sheet'].get('ci') is not None else None
    best, bs = None, float('-inf')
    for i, c in enumerate(pg['chunks']):
        if sh is not None and c is sh: continue
        t = c['s'].strip()
        if c['nx'] < 0.6 or c['ny'] < 0.55 or len(t) < 4 or not re.search(r'[A-Za-z]{3}', t) or TB_SKIP.search(t) or WHOLEID.match(t): continue
        dist = ((c['nx'] - sh['nx']) ** 2 + (c['ny'] - sh['ny']) ** 2) ** 0.5 if sh else 0
        score = c['h'] * 2 - dist * 60 + (4 if sh and c['ny'] < sh['ny'] else 0)
        if score > bs: bs, best = score, t
    return re.sub(r'\s+', ' ', best)[:80] if best else ''


def load_sets(paths, kinds):
    sets = []
    for i, p in enumerate(paths):
        pages = read_set(p)
        for pg in pages:
            pg['sheet'] = detect_sheet(pg)
            pg['title'] = sheet_title(pg) if pg['sheet'] else ''
        sets.append({'name': os.path.basename(p), 'path': p, 'kind': kinds[i] if i < len(kinds) else 'Drawings', 'pages': pages})
    return sets


def label(s, pg):
    return f"{s['name']} {pg['sheet']['disp'] if pg.get('sheet') else 'no sheet number'} (PDF p. {pg['n']})"


def cmd_sheets(a):
    sets = load_sets(a.pdf, [])
    for s in sets:
        found = sum(1 for p in s['pages'] if p['sheet'])
        stamp = sum(1 for p in s['pages'] if p['sheet'] and p['sheet'].get('fromStamp'))
        textless = sum(1 for p in s['pages'] if len(p['chunks']) < 5)
        print(f"{s['name']}: {len(s['pages'])} pages, sheet number found on {found}" + (f", {stamp} from the plot stamp (no readable text)" if stamp else '') + (f", {textless} pages with almost no text (scanned or CAD plot)" if textless else ''))
        for p in s['pages']:
            print(f"  PDF p. {p['n']}: {p['sheet']['disp'] if p['sheet'] else '(no sheet number)'}  {p['title']}" + (f"  [{p['annots']} markups]" if p['annots'] else ''))


def cmd_check(a):
    sets = load_sets(a.pdf, a.kinds)
    sheets, prefixes, shapes = defaultdict(list), set(), set()
    for s in sets:
        for pg in s['pages']:
            if pg['sheet']:
                sheets[pg['sheet']['key']].append((s, pg))
                if pg['sheet']['prefix']: prefixes.add(pg['sheet']['prefix']); shapes.add(shape(pg['sheet']['prefix'], pg['sheet']['num']))
    refs, tags = defaultdict(list), defaultdict(lambda: {'byKind': defaultdict(int), 'hits': []})
    index_pages = []
    for s in sets:
        for pg in s['pages']:
            found, ids = [], {}
            for ci, c in enumerate(pg['chunks']):
                if pg['sheet'] and ci == pg['sheet'].get('ci'): continue
                for m in IDRX.finditer(c['s']):
                    if m.group(1) not in prefixes or shape(m.group(1), m.group(2)) not in shapes: continue
                    before = c['s'][:m.start()]
                    if REF_STD.search(before): continue
                    dm = re.search(r'(?:^|\s)(\d{1,2}|[A-Z]\d?)\s*/\s*$', before)
                    detail = dm.group(1) if dm else None
                    if not detail and c['s'].strip() != m.group(0) and not REF_CUE.search(before): continue
                    key = (m.group(1) + m.group(2)).upper(); ids.setdefault(key, m.group(0))
                    found.append({'key': key, 'disp': m.group(0), 'detail': detail, 'where': label(s, pg)})
                t = c['s'].strip()
                if re.match(r'^\d{3,5}\.\d{1,2}$', t):
                    tg = tags['Item ' + t]; tg['byKind'][s['kind']] += 1; tg['hits'].append(label(s, pg))
                for m in TAGRX.finditer(c['s']):
                    pre = m.group(1)
                    if pre in prefixes or pre in TAG_STOP or (len(pre) == 1 and not m.group(2)): continue
                    tg = tags[f'{pre}-{m.group(3)}']; tg['byKind'][s['kind']] += 1; tg['hits'].append(label(s, pg))
            if pg['n'] <= 4 and len(ids) >= 10:
                index_pages.append((s, pg, ids))
            else:
                for r in found: refs[r['key']].append(r)
    issues = []
    for key, lst in refs.items():
        if key in sheets: continue
        issues.append(('Reference to a missing sheet', f"{lst[0]['disp']} is referenced {len(lst)} time(s) but no sheet {lst[0]['disp']} is in the loaded drawings: " + '; '.join(sorted({r['where'] + (', detail ' + r['detail'] if r['detail'] else '') for r in lst})[:10])))
    for key, lst in sheets.items():
        by = defaultdict(list)
        for s, pg in lst: by[s['name']].append(pg)
        for name, pgs in by.items():
            if len(pgs) > 1 and not pgs[0]['sheet'].get('fromStamp'):
                issues.append(('Duplicate sheet number', f"{pgs[0]['sheet']['disp']} appears on {len(pgs)} pages of {name}: PDF pages {', '.join(str(p['n']) for p in pgs)}"))
    for s in sets:
        idx = [x for x in index_pages if x[0] is s]
        if idx:
            listed = {}
            for _, _, ids in idx: listed.update(ids)
            in_set = {pg['sheet']['key']: pg for pg in s['pages'] if pg['sheet'] and not any(pg is x[1] for x in idx)}
            not_there = [listed[k] for k in listed if k not in sheets]
            not_listed = [in_set[k]['sheet']['disp'] for k in in_set if k not in listed]
            if not_there: issues.append(('Sheet index mismatch', f"{s['name']}: the sheet index lists {len(not_there)} sheet(s) not in the PDF: {', '.join(not_there)}"))
            if not_listed: issues.append(('Sheet index mismatch', f"{s['name']}: {len(not_listed)} sheet(s) in the PDF aren't on the sheet index: {', '.join(not_listed)}"))
        none = [str(pg['n']) for pg in s['pages'] if not pg['sheet']]
        if none: issues.append(('No sheet number found', f"{s['name']}: PDF pages {', '.join(none[:40])}"))
        stamp = sum(1 for pg in s['pages'] if pg['sheet'] and pg['sheet'].get('fromStamp'))
        if stamp > len(s['pages']) * 0.5:
            issues.append(('No readable text', f"{s['name']}: {stamp} pages have no text layer; sheet numbers come from the plot stamp. References (RE:) on these sheets can only be read from the picture."))
    print('Sets: ' + '; '.join(f"{s['kind']}: {s['name']} ({len(s['pages'])} pages)" for s in sets))
    print(f"Sheets found: {len(sheets)}. References checked: {sum(len(v) for v in refs.values())}.")
    print(f"\n{len(issues)} issue(s):" if issues else '\nNo reference, duplicate or index problems found.')
    for t, msg in issues: print(f"  [{t}] {msg}")
    fin = {k: v for k, v in tags.items() if FINISH.match(k)}
    items = {k: v for k, v in tags.items() if k.startswith('Item ')}
    if fin:
        print('\nFinish tags: ' + '; '.join(f"{k} ({sum(v['byKind'].values())}x: " + ', '.join(f'{kk} {vv}' for kk, vv in v['byKind'].items()) + ')' for k, v in sorted(fin.items())))
    if items:
        print('CIM item tags: ' + ', '.join(sorted(k[5:] for k in items)))
    if a.json:
        with open(a.json, 'w') as f:
            json.dump({'issues': [{'type': t, 'detail': m} for t, m in issues], 'sheets': {k: [label(s, pg) for s, pg in v] for k, v in sheets.items()},
                       'tags': {k: {'count': sum(v['byKind'].values()), 'where': v['hits'][:50]} for k, v in tags.items()}}, f, indent=1)
        print(f'\nSaved {a.json}')


safe = lambda s: re.sub(r'\s+', ' ', re.sub(r'[\\/:*?"<>|]+', '', s)).strip()[:110]


def one_pdf(reader, pages):
    from pypdf import PdfWriter
    w = PdfWriter()
    for n in pages: w.add_page(reader.pages[n - 1])
    b = io.BytesIO(); w.write(b); return b.getvalue()


def mb(n):
    return f'{max(1, round(n / 1024))} KB' if n < 1048576 else f'{n / 1048576:.1f} MB'


def cmd_split_sheets(a):
    from pypdf import PdfReader
    s = load_sets([a.pdf], [])[0]
    reader = PdfReader(a.pdf)
    used, rows = set(), [['Sheet', 'Title', 'Series', 'PDF page', 'File', 'Size']]
    with zipfile.ZipFile(a.out, 'w', zipfile.ZIP_STORED) as z:
        for pg in s['pages']:
            disp, title = (pg['sheet']['disp'] if pg['sheet'] else ''), pg['title']
            series = pg['sheet']['prefix'].upper() if pg['sheet'] and pg['sheet']['prefix'] else 'No sheet number'
            name = safe(f"{disp}{' ' + title if title else ''}" if disp else f"PDF page {pg['n']:04d}{' ' + title if title else ''}")
            if f'{series}/{name}' in used: name += f" (PDF p. {pg['n']})"
            used.add(f'{series}/{name}')
            data = one_pdf(reader, [pg['n']])
            z.writestr(f'{series}/{name}.pdf', data)
            rows.append([disp, title, series, pg['n'], f'{series}/{name}.pdf', mb(len(data))])
        b = io.StringIO(); csv.writer(b, lineterminator='\r\n').writerows(rows)
        z.writestr('Sheet list.csv', '﻿' + b.getvalue())
    print(f"Wrote {a.out}: {len(s['pages'])} sheet PDFs in folders by series, plus Sheet list.csv")
    for r in rows[1:6]: print('  ' + r[4])


def cmd_split_size(a):
    from pypdf import PdfReader
    reader = PdfReader(a.pdf)
    limit = int(a.mb * 1048576)
    if a.spec_work:
        with open(os.path.join(a.spec_work, 'spec.json')) as f:
            spec = json.load(f)
        page_sec = {int(k): v for k, v in spec['coverage']['page_section'].items()}
        units, kind = [], 'section'
        for n in range(1, len(reader.pages) + 1):
            k = page_sec.get(n); key = k if k and re.match(r'^\d', str(k)) else None
            if units and key and units[-1]['key'] == key: units[-1]['pages'].append(n)
            else: units.append({'key': key, 'label': key or f'p. {n}', 'pages': [n]})
    else:
        s = load_sets([a.pdf], [])[0]
        units = [{'key': None, 'label': pg['sheet']['disp'] if pg['sheet'] else f"p. {pg['n']}", 'pages': [pg['n']]} for pg in s['pages']]
        kind = 'sheet'
    notes, sized = [], []
    for u in units:
        u['size'] = len(one_pdf(reader, u['pages']))
        if u['size'] > limit and len(u['pages']) > 1:
            notes.append(f"{u['label']} ({len(u['pages'])} pages, {mb(u['size'])}) is bigger than the limit, so it was split between parts.")
            for n in u['pages']: sized.append({'label': u['label'], 'pages': [n], 'size': len(one_pdf(reader, [n]))})
        else:
            if u['size'] > limit: notes.append(f"{u['label']} is {mb(u['size'])} on its own, over the limit; it's in a part by itself.")
            sized.append(u)
    groups, cur, tot = [], [], 0
    for u in sized:
        if cur and tot + u['size'] > limit: groups.append(cur); cur, tot = [], 0
        cur.append(u); tot += u['size']
    if cur: groups.append(cur)
    parts = []

    def build(g):
        data = one_pdf(reader, [n for u in g for n in u['pages']])
        if len(data) > limit and len(g) > 1:
            h = (len(g) + 1) // 2; build(g[:h]); build(g[h:])
        else: parts.append((g, data))
    for g in groups: build(g)
    base = safe(os.path.splitext(os.path.basename(a.pdf))[0])
    w = max(2, len(str(len(parts))))
    rows = [['Part', 'File', 'Size', 'First', 'Last', 'Page count']]
    with zipfile.ZipFile(a.out, 'w', zipfile.ZIP_STORED) as z:
        for i, (g, data) in enumerate(parts, 1):
            first, last = g[0]['label'], g[-1]['label']
            name = safe(f"{base} - part {i:0{w}d} of {len(parts)} ({first if first == last else first + ' to ' + last})") + '.pdf'
            z.writestr(name, data)
            rows.append([i, name, mb(len(data)), first, last, sum(len(u['pages']) for u in g)])
        b = io.StringIO(); csv.writer(b, lineterminator='\r\n').writerows(rows)
        z.writestr('Parts list.csv', '﻿' + b.getvalue())
    print(f"Wrote {a.out}: {len(parts)} parts under {a.mb} MB (largest {mb(max(len(d) for _, d in parts))}), keeping each {kind} whole" + (' where it fits. ' + ' '.join(notes) if notes else '.'))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest='cmd', required=True)
    p = sp.add_parser('sheets'); p.add_argument('pdf', nargs='+'); p.set_defaults(f=cmd_sheets)
    p = sp.add_parser('check'); p.add_argument('pdf', nargs='+'); p.add_argument('--kinds', nargs='*', default=[]); p.add_argument('--json'); p.set_defaults(f=cmd_check)
    p = sp.add_parser('split-sheets'); p.add_argument('pdf'); p.add_argument('--out', default='by-sheet.zip'); p.set_defaults(f=cmd_split_sheets)
    p = sp.add_parser('split-size'); p.add_argument('pdf'); p.add_argument('--mb', type=float, default=25); p.add_argument('--out', default='parts.zip'); p.add_argument('--spec-work'); p.set_defaults(f=cmd_split_size)
    a = ap.parse_args(); a.f(a)


if __name__ == '__main__':
    main()
