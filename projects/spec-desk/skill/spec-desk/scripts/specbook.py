#!/usr/bin/env python3
"""Spec book tools, ported from Spec Desk (index.html) so results match the Spec Desk page.

  split    PDF spec book -> CSI sections and numbered paragraphs (work folder), with a coverage report
  section  print one section's paragraphs with their ids, ready to read or quote
  search   keyword (BM25) search over the paragraphs -> best-matching paragraphs with ids
  other    a proposal / contract / scope letter (PDF, XLSX, CSV, TXT, DOCX) -> passages with ids O0, O1, ...
  pdfs     write one PDF per section (and front matter) into a ZIP, with a section index

Paragraph ids are S<n> (stable for one split). Every answer that cites the spec cites these ids with an exact quote,
which scripts/verify.py then checks against the text.

Usage:
  python specbook.py split BOOK.pdf --work WORK
  python specbook.py section WORK "06 41 16" [--max-chars 60000]
  python specbook.py search WORK "cabinet hinges drawer slides" [--section "06 41 16"] [--limit 40]
  python specbook.py other DOC --work WORK [--kind Proposal]
  python specbook.py pdfs BOOK.pdf --work WORK --out sections.zip
"""
import argparse, csv, io, json, math, os, re, sys, zipfile
from collections import Counter, defaultdict

# ---------- patterns (same as Spec Desk) ----------
START6 = re.compile(r'^SECTION\s+(\d{2})\s?(\d{2})\s?(\d{2})(?:\.(\d{2}))?(?!\d)\s*[-–—:.,]?\s*(.*)$', re.I)
START5 = re.compile(r'^SECTION\s+(\d{5})(?:\.(\d{1,2}))?(?!\d)\s*[-–—:.,]?\s*(.*)$', re.I)
ENDRX = re.compile(r'END\s+OF\s+SECTION', re.I)
FOOT6 = re.compile(r'(?<!\d)(\d{2}) ?(\d{2}) ?(\d{2})(?:\.(\d{2}))?\s*[-–—]\s*(\d{1,3})(?!\d)')
FOOT6B = re.compile(r'^(?:section\s+)?(\d{2}) (\d{2}) (\d{2})(?:\.(\d{2}))?$', re.I)
FOOT5 = re.compile(r'(?<!\d)(\d{5})(?:\.\d{1,2})?\s*[-–—]\s*(\d{1,3})(?!\d)')
ANY6 = re.compile(r'(?<![\d.])(\d{2}) (\d{2}) (\d{2})(?!\d)')
PAGERX = re.compile(r'^page\s+\d+(\s+of\s+\d+)?$', re.I)
DIVRX = re.compile(r'^DIVISION\s+\d{1,2}\b', re.I)
PART = re.compile(r'^PART\s+([1-9])\b\s*[-–—.:]?\s*(.*)$', re.I)
ART = re.compile(r'^([1-3]\.\d{1,2})\s+(?=[A-Z])(.+)$')
P1 = re.compile(r'^([A-Z])\.\s+(.+)$')
P2 = re.compile(r'^(\d{1,2})\.\s+(.+)$')
P3 = re.compile(r'^([a-z])\.\s+(.+)$')
P4 = re.compile(r'^(\d{1,2})\)\s+(.+)$')
P5 = re.compile(r'^([a-z])\)\s+(.+)$')
DIVS = {'00': 'Procurement and Contracting Requirements', '01': 'General Requirements', '02': 'Existing Conditions', '03': 'Concrete', '04': 'Masonry', '05': 'Metals',
        '06': 'Wood, Plastics, and Composites', '07': 'Thermal and Moisture Protection', '08': 'Openings', '09': 'Finishes', '10': 'Specialties', '11': 'Equipment',
        '12': 'Furnishings', '13': 'Special Construction', '14': 'Conveying Equipment', '21': 'Fire Suppression', '22': 'Plumbing',
        '23': 'Heating, Ventilating, and Air Conditioning', '26': 'Electrical', '27': 'Communications', '28': 'Electronic Safety and Security', '31': 'Earthwork',
        '32': 'Exterior Improvements', '33': 'Utilities'}


def num6(a, b, c, d=None):
    return f'{a} {b} {c}' + (f'.{d}' if d else '')


def norm_line(t):
    return re.sub(r'\s+', ' ', re.sub(r'\d+', '#', t.lower())).strip()


def is_structural(t):
    return any(rx.search(t) if rx is ENDRX else rx.match(t) for rx in (PART, ART, P1, P2, P3, P4, P5, START6, START5, ENDRX))


# ---------- reading the PDF ----------
def read_pages(pdf_path):
    """Lines of text per page, top to bottom. pdfplumber keeps lines the way Spec Desk's pdf.js reading does."""
    pages = []
    try:
        import pdfplumber
        with pdfplumber.open(pdf_path) as pdf:
            for i, page in enumerate(pdf.pages, 1):
                lines = [re.sub(r'\s+', ' ', ln['text']).strip() for ln in page.extract_text_lines(layout=False, strip=True)]
                pages.append({'n': i, 'lines': [l for l in lines if l]})
                page.flush_cache()
        return pages
    except ImportError:
        pass
    from pypdf import PdfReader
    for i, page in enumerate(PdfReader(pdf_path).pages, 1):
        txt = page.extract_text() or ''
        pages.append({'n': i, 'lines': [re.sub(r'\s+', ' ', l).strip() for l in txt.split('\n') if l.strip()]})
    return pages


def match_start(t, i, legacy):
    m = (START5 if legacy else START6).match(t)
    if not m:
        return None
    upper = t.startswith('SECTION')
    if not ((upper and i < 15) or i < 3):
        return None
    rest = (m.group(3) if legacy else m.group(5)) or ''
    if re.search(r'["“”]', rest):          # 'Section 07 92 00 "Joint Sealants"' is a reference, not a heading
        return None
    if not upper and t.endswith('.'):
        return None
    num = (m.group(1) + ('.' + m.group(2) if m.group(2) else '')) if legacy else num6(*m.group(1, 2, 3, 4))
    return {'num': num, 'title': re.sub(r'^[-–—:.\s]+', '', rest).strip()[:120]}


def find_footer(L, legacy):
    idx = list(range(len(L) - 1, max(-1, len(L) - 5), -1)) + [i for i in range(min(4, len(L))) if i < len(L) - 4]
    for i in idx:
        t = L[i]
        if legacy:
            m = FOOT5.search(t)
            if m:
                return {'num': m.group(1), 'idx': int(m.group(2)), 'line': i}
        else:
            m = FOOT6.search(t)
            if m:
                return {'num': num6(*m.group(1, 2, 3, 4)), 'idx': int(m.group(5)), 'line': i}
            b = FOOT6B.match(t)
            if b:
                return {'num': num6(*b.group(1, 2, 3, 4)), 'idx': None, 'line': i}
    return None


COMMON = set('the and of to a in for or with be shall by as on at from that this is are not all each section product products material materials installation install requirements work provide including comply specified manufacturer manufacturers part general submittals system finish surface surfaces type unless other than such per where before after required'.split())


def page_quality(lines):
    text = ' '.join(lines)
    chars = len(re.sub(r'\s', '', text))
    if not lines:
        return {'q': 0.0, 'why': 'No text layer (probably a scanned image; needs OCR)', 'scan': True}
    if chars < 15:
        return {'q': None, 'why': 'Blank or nearly blank page'}
    odd = sum(1 for ch in text if ch == '�' or (ord(ch) < 32 and ch != '\t') or 0xE000 <= ord(ch) <= 0xF8FF)
    clean = 1 - odd / max(1, len(text))
    words = re.findall(r'[a-z]{3,}', text.lower())
    common = sum(1 for w in words if w in COMMON)
    word_factor = 1 if len(words) < 40 else min(1, (common / len(words)) / 0.08)
    q = max(0.0, min(1.0, clean * clean * (0.1 + 0.9 * word_factor)))
    why = f'{round((1 - clean) * 100)}% unreadable symbols' if clean < 0.97 else ('Words don’t read as English; the font encoding may be scrambled' if word_factor < 0.8 else '')
    return {'q': q, 'why': why}


# ---------- splitting into sections and paragraphs ----------
def analyze(pages):
    N = len(pages)
    six = sum(1 for p in pages for t in p['lines'][:15] if START6.match(t))
    five = sum(1 for p in pages for t in p['lines'][:15] if not START6.match(t) and START5.match(t))
    legacy = five > six

    def edge(L):
        return set(range(min(3, len(L)))) | set(range(max(0, len(L) - 3), len(L)))
    freq = Counter()
    for p in pages:
        seen = set()
        for i in edge(p['lines']):
            k = norm_line(p['lines'][i])
            if len(k) >= 3 and k not in seen:
                seen.add(k); freq[k] += 1
    boiler_min = max(4, round(N * 0.02))
    for p in pages:
        p['skip'] = set()
        for i in edge(p['lines']):
            t = p['lines'][i]
            if is_structural(t):
                continue
            if freq[norm_line(t)] >= boiler_min or PAGERX.match(t) or (FOOT5 if legacy else FOOT6).search(t) or (not legacy and FOOT6B.match(t)):
                p['skip'].add(i)

    secs, order = {}, []

    def get_sec(num, title, page):
        s = secs.get(num)
        if not s:
            s = {'num': num, 'title': title or '', 'div': num[:2], 'pages': set(), 'lines': [], 'hasEnd': False, 'closed': False,
                 'footers': [], 'issues': [], 'headerFound': False}
            secs[num] = s; order.append(s)
        elif s['closed']:
            s['issues'].append(f'Shows up again on page {page} after it ended. Check for a duplicate or misplaced page.')
            s['closed'] = False
        if not s['title'] and title:
            s['title'] = title
        return s

    page_map, cur, seen_any = [], None, False
    for p in pages:
        L, skip = p['lines'], p['skip']
        info = {'n': p['n'], 'kind': None, 'secs': Counter()}
        body = [l for i, l in enumerate(L) if i not in skip]
        body_chars = sum(len(l) for l in body)
        foot = find_footer(L, legacy)
        start_idx, start = -1, None
        for i in range(min(15, len(L))):
            s = match_start(L[i], i, legacy)
            if not s:
                continue
            if cur and s['num'] == cur['num']:
                skip.add(i); continue
            if cur and foot and foot['num'] == cur['num']:
                continue
            start_idx, start = i, s; break
        if start_idx < 0 and len(body) <= 6 and any(DIVRX.match(l) for l in L):
            info['kind'] = 'divider'
            if cur: cur['closed'] = True
            cur = None; page_map.append(info); continue
        if start_idx < 0 and not legacy:
            nums = {m.group(0) for i, l in enumerate(L) if i not in skip for m in ANY6.finditer(l)}
            foot_is_cur = foot and cur and foot['num'] == cur['num']
            if len(nums) >= 5 and not foot_is_cur and not any(PART.match(l) for l in L):
                info['kind'] = 'toc'; page_map.append(info); continue
        if start_idx < 0 and foot and (not cur or foot['num'] != cur['num']):
            cur = get_sec(foot['num'], '', p['n']); seen_any = True
        for i, t in enumerate(L):
            if i == start_idx:
                title = start['title']
                if not title and i + 1 < len(L) and not is_structural(L[i + 1]) and len(L[i + 1]) < 90:
                    title = L[i + 1]; skip.add(i + 1)
                if cur: cur['closed'] = True
                cur = get_sec(start['num'], title, p['n'])
                cur['headerFound'] = True; seen_any = True
                cur['pages'].add(p['n']); info['secs'][cur['num']] += 1
                continue
            if not cur:
                continue
            cur['pages'].add(p['n'])
            if i in skip:
                continue
            info['secs'][cur['num']] += 1
            if ENDRX.search(t):
                cur['hasEnd'] = True; cur['closed'] = True; cur = None; continue
            if cur['title'] and t.lower() == cur['title'].lower() and (i < 3 or i >= len(L) - 3):
                continue
            cur['lines'].append((p['n'], t))
        if cur and not L:
            cur['pages'].add(p['n'])
        if foot and foot['num'] in secs and foot['num'] in info['secs']:
            secs[foot['num']]['footers'].append((p['n'], foot['idx']))
        if not L or body_chars < 15:
            info['kind'] = 'blank'
        elif info['secs']:
            info['kind'] = 'section'
        else:
            info['kind'] = 'orphan' if seen_any else 'front'
        if info['secs']:
            info['primary'] = info['secs'].most_common(1)[0][0]
        elif cur and info['kind'] == 'blank':
            info['primary'] = cur['num']
        page_map.append(info)

    records = []
    for s in order:
        s['records'] = parse_records(s, records)
        pg = sorted(s['pages'])
        s['pageList'] = pg; s['first'] = pg[0] if pg else None; s['last'] = pg[-1] if pg else None
        for a, b in zip(pg, pg[1:]):
            if b != a + 1:
                s['issues'].append(f'Pages aren’t continuous: jumps from page {a} to {b}.'); break
        f = [x for x in s['footers'] if x[1] is not None]
        if len(f) >= 2:
            if f[0][1] != 1 and s['headerFound']:
                s['issues'].append(f'Footer page numbers start at {f[0][1]}, not 1. The first page may be missing or unnumbered.')
            for (pa, ia), (pb, ib) in zip(f, f[1:]):
                if ib != ia + 1 and ib != ia:
                    s['issues'].append(f'Footer numbering jumps from {s["num"]} - {ia} to {s["num"]} - {ib} (PDF pages {pa} to {pb}). A page may be missing.')
        if not s['headerFound']:
            s['issues'].append('No "SECTION" heading found; picked up from page footers.')
        if not s['hasEnd']:
            s['issues'].append('No "END OF SECTION" line found. Check the last page.')
        if not any(r['kind'] in ('para', 'article') for r in s['records']):
            s['issues'].append('No numbered paragraphs recognized. The text may be scanned or formatted unusually.')
    quality = [page_quality(p['lines']) for p in pages]
    return order, records, page_map, quality, legacy


def parse_records(sec, records):
    art = art_title = ''
    stack, last, recs = [], None, []

    def push(kind, label, text, page):
        nonlocal last
        last = {'id': f'S{len(records)}', 'sec': sec['num'], 'kind': kind, 'label': label, 'text': text, 'page': page, 'lastPage': page, 'head': art_title}
        records.append(last); recs.append(last)
    lab = lambda: '.'.join([x for x in [art] + stack if x])
    for page, t in sec['lines']:
        m = PART.match(t)
        if m:
            art = art_title = ''; stack = []
            push('part', 'Part ' + m.group(1), f'PART {m.group(1)} {m.group(2)}' if m.group(2) else t, page); continue
        m = ART.match(t)
        if m:
            art, art_title, stack = m.group(1), m.group(2).strip(), []
            push('article', art, art_title, page); continue
        m = P1.match(t)
        if m:
            stack = [m.group(1)]; push('para', lab(), m.group(2), page); continue
        m = P2.match(t)
        if m and len(stack) >= 1:
            stack = [stack[0], m.group(1)]; push('para', lab(), m.group(2), page); continue
        m = P3.match(t)
        if m and len(stack) >= 2:
            stack = stack[:2] + [m.group(1)]; push('para', lab(), m.group(2), page); continue
        m = P4.match(t)
        if m and len(stack) >= 3:
            stack = stack[:3] + [m.group(1) + ')']; push('para', lab(), m.group(2), page); continue
        m = P5.match(t)
        if m and len(stack) >= 4:
            stack = stack[:4] + [m.group(1) + ')']; push('para', lab(), m.group(2), page); continue
        if last and last['kind'] != 'part':
            last['text'] = last['text'] + t if re.search(r'[A-Za-z]-$', last['text']) else last['text'] + ' ' + t
            last['lastPage'] = page
        else:
            push('text', '', t, page)
    return recs


def ranges(nums):
    out, nums = [], sorted(nums)
    i = 0
    while i < len(nums):
        j = i
        while j + 1 < len(nums) and nums[j + 1] == nums[j] + 1:
            j += 1
        out.append(str(nums[i]) if i == j else f'{nums[i]}–{nums[j]}')
        i = j + 1
    return out


def cmd_split(a):
    pages = read_pages(a.pdf)
    order, records, page_map, quality, legacy = analyze(pages)
    os.makedirs(a.work, exist_ok=True)
    sections = [{'num': s['num'], 'title': s['title'], 'division': f"{s['div']} {DIVS.get(s['div'], '')}".strip(), 'first': s['first'], 'last': s['last'],
                 'pages': s['pageList'], 'paragraphs': sum(1 for r in s['records'] if r['kind'] == 'para'), 'hasEnd': s['hasEnd'],
                 'headerFound': s['headerFound'], 'issues': s['issues']} for s in order]
    kinds = Counter(pm['kind'] for pm in page_map)
    no_text = [pm['n'] for pm, q in zip(page_map, quality) if q.get('scan')]
    poor = [{'page': pm['n'], 'why': q['why']} for pm, q in zip(page_map, quality) if q['q'] is not None and q['q'] < 0.8 and not q.get('scan')]
    unassigned = [pm['n'] for pm in page_map if pm['kind'] in ('orphan',)]
    coverage = {'pdf': os.path.basename(a.pdf), 'pages': len(pages), 'sections': len(order), 'paragraphs': len(records),
                'numbering': 'legacy 5-digit (MasterFormat 1995)' if legacy else '6-digit (MasterFormat 2004+)',
                'page_kinds': dict(kinds), 'pages_without_text': ranges(no_text), 'pages_hard_to_read': poor[:50],
                'pages_outside_any_section': ranges(unassigned),
                'page_section': {pm['n']: pm.get('primary') or pm['kind'] for pm in page_map}}
    with open(os.path.join(a.work, 'spec.json'), 'w') as f:
        json.dump({'coverage': coverage, 'sections': sections, 'records': records}, f)
    with open(os.path.join(a.work, 'section-index.csv'), 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(['Section', 'Title', 'Division', 'First PDF page', 'Last PDF page', 'Page count', 'Numbered paragraphs', 'END OF SECTION found', 'Issues'])
        for s in sections:
            w.writerow([s['num'], s['title'], s['division'], s['first'], s['last'], len(s['pages']), s['paragraphs'], 'Yes' if s['hasEnd'] else 'No', ' | '.join(s['issues'])])
    print(f"{coverage['pdf']}: {coverage['pages']} pages, {coverage['sections']} sections, {coverage['paragraphs']} paragraphs ({coverage['numbering']}).")
    print('Page kinds: ' + ', '.join(f'{k} {v}' for k, v in kinds.items()))
    if no_text: print('Pages with no text layer (need OCR): ' + ', '.join(ranges(no_text)))
    if unassigned: print('Pages outside any section: ' + ', '.join(ranges(unassigned)))
    if poor: print(f'{len(poor)} pages read poorly, e.g. ' + '; '.join(f"p.{x['page']}: {x['why']}" for x in poor[:3]))
    issues = [s for s in sections if s['issues']]
    print(f'{len(issues)} sections with issues' + (':' if issues else '.'))
    for s in issues[:30]:
        print(f"  {s['num']} {s['title']}: " + ' '.join(s['issues']))
    print('\nSections:')
    for s in sections:
        print(f"  {s['num']}  {s['title'][:60]}  (pp. {s['first']}–{s['last']}, {s['paragraphs']} paragraphs)")
    print(f"\nSaved {os.path.join(a.work, 'spec.json')} and section-index.csv")


def load(work):
    with open(os.path.join(work, 'spec.json')) as f:
        return json.load(f)


def fmt(r):
    pg = f"pp. {r['page']}–{r['lastPage']}" if r['lastPage'] != r['page'] else f"p. {r['page']}"
    head = f" [Article: {r['head']}]" if r['head'] and r['kind'] == 'para' else ''
    return f"[{r['id']}] ({r['sec']} {r['label']}, {pg}){head} {r['text']}".replace('  ', ' ')


def find_section(data, q):
    q = q.strip().lower()
    for s in data['sections']:
        if s['num'] == q or s['num'].replace(' ', '') == q.replace(' ', ''):
            return s
    hits = [s for s in data['sections'] if q in s['title'].lower()]
    return hits[0] if len(hits) == 1 else None


def cmd_section(a):
    data = load(a.work)
    s = find_section(data, a.section)
    if not s:
        sys.exit(f'No single section matches "{a.section}". Run split and check the section list.')
    recs = [r for r in data['records'] if r['sec'] == s['num']]
    print(f"SECTION {s['num']} {s['title']} (PDF pp. {s['first']}–{s['last']}, {len(recs)} records)")
    if s['issues']: print('Issues: ' + ' '.join(s['issues']))
    n = 0
    for r in recs:
        line = fmt(r)
        if n + len(line) > a.max_chars:
            print(f'\n... stopped at {a.max_chars} characters; read the rest with --skip {recs.index(r)}'); break
        if recs.index(r) >= a.skip:
            print(line); n += len(line)


STOP = set('a an the and or of to in on for with by at as is are be shall will from that this these those it its into not no any all each per than then such other which who may must can if under over'.split())
tokens = lambda s: [w for w in re.findall(r'[a-z0-9][a-z0-9.\-/]*[a-z0-9]|[a-z0-9]', s.lower()) if w not in STOP]


def bm25(docs, query):
    toks = [tokens(d) for d in docs]
    avg = sum(map(len, toks)) / max(1, len(toks))
    df = Counter(w for t in toks for w in set(t))
    N, scores = len(docs), []
    q = set(tokens(query))
    for i, t in enumerate(toks):
        tf, s = Counter(t), 0.0
        for w in q:
            if tf[w]:
                idf = math.log(1 + (N - df[w] + 0.5) / (df[w] + 0.5))
                s += idf * (tf[w] * 2.2) / (tf[w] + 1.2 * (0.25 + 0.75 * len(t) / avg))
        if s > 0:
            scores.append((s, i))
    return sorted(scores, reverse=True)


def cmd_search(a):
    data = load(a.work)
    recs = data['records']
    if a.section:
        s = find_section(data, a.section)
        if not s: sys.exit(f'No single section matches "{a.section}".')
        recs = [r for r in recs if r['sec'] == s['num']]
    title = {s['num']: s['title'] for s in data['sections']}
    hits = bm25([f"{r['text']} {r['head']} {title.get(r['sec'], '')}" for r in recs], a.query)
    picked, n = [], 0
    for _, i in hits:
        line = fmt(recs[i])
        if len(picked) >= a.limit or n + len(line) > a.max_chars: break
        picked.append(i); n += len(line)
    print(f'{len(picked)} of {len(hits)} matching paragraphs (best first; reading order below):')
    for i in sorted(picked):
        print(fmt(recs[i]))


def read_other(path):
    ext = os.path.splitext(path)[1].lower()
    chunks = []
    if ext == '.pdf':
        for p in read_pages(path):
            cur = ''
            for l in p['lines']:
                if len(cur) + len(l) > 700 and cur:
                    chunks.append({'where': f"p. {p['n']}", 'text': cur.strip()}); cur = ''
                cur += (' ' if cur else '') + l
            if cur.strip(): chunks.append({'where': f"p. {p['n']}", 'text': cur.strip()})
    elif ext in ('.xlsx', '.xlsm', '.xls', '.csv'):
        rows = read_table(path)
        for sheet, rnum, cells in rows:
            txt = ' | '.join(c for c in cells if c)
            if len([c for c in cells if c]) >= 2: chunks.append({'where': f'{sheet} row {rnum}', 'text': txt})
    else:
        if ext == '.docx':
            import zipfile as zf
            with zf.ZipFile(path) as z:
                xml = z.read('word/document.xml').decode('utf8')
            txt = re.sub(r'<w:p[ >].*?</w:p>', lambda m: re.sub(r'<[^>]+>', '', m.group(0)) + '\n\n', xml, flags=re.S)
            txt = re.sub(r'<[^>]+>', '', txt)
        else:
            txt = open(path, encoding='utf-8', errors='replace').read()
        for para in re.split(r'\n\s*\n', txt):
            para = re.sub(r'\s+', ' ', para).strip()
            for k in range(0, len(para), 700):
                if para[k:k + 700]: chunks.append({'where': f'paragraph {len(chunks) + 1}', 'text': para[k:k + 700]})
    for i, c in enumerate(chunks):
        c['id'] = f'O{i}'
    return chunks


def read_table(path):
    out = []
    if path.lower().endswith('.csv'):
        with open(path, newline='', encoding='utf-8-sig', errors='replace') as f:
            for i, row in enumerate(csv.reader(f), 1): out.append(('CSV', i, [c.strip() for c in row]))
        return out
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    for ws in wb.worksheets:
        for i, row in enumerate(ws.iter_rows(values_only=True), 1):
            out.append((ws.title, i, ['' if v is None else str(v).strip() for v in row]))
    return out


def cmd_other(a):
    chunks = read_other(a.doc)
    os.makedirs(a.work, exist_ok=True)
    with open(os.path.join(a.work, 'other.json'), 'w') as f:
        json.dump({'name': os.path.basename(a.doc), 'kind': a.kind, 'passages': chunks}, f)
    total = sum(len(c['text']) for c in chunks)
    print(f"{os.path.basename(a.doc)} ({a.kind}): {len(chunks)} passages, {total} characters. Saved {os.path.join(a.work, 'other.json')}")
    if total == 0: print('No text found: it may be scanned and need OCR.')
    if a.print or total <= 70000:
        for c in chunks: print(f"[{c['id']}] ({c['where']}) {c['text']}")
    else:
        print('Long document: use "search-other" to pull the passages related to each spec section.')


def cmd_search_other(a):
    with open(os.path.join(a.work, 'other.json')) as f:
        o = json.load(f)
    hits = bm25([c['text'] for c in o['passages']], a.query)
    picked, n = [], 0
    for _, i in hits:
        if n + len(o['passages'][i]['text']) > a.max_chars: break
        picked.append(i); n += len(o['passages'][i]['text'])
    print(f"{len(picked)} of {len(o['passages'])} {o['kind'].lower()} passages most related (reading order):")
    for i in sorted(picked):
        c = o['passages'][i]; print(f"[{c['id']}] ({c['where']}) {c['text']}")


def cmd_pdfs(a):
    from pypdf import PdfReader, PdfWriter
    data = load(a.work)
    reader = PdfReader(a.pdf)
    safe = lambda s: re.sub(r'\s+', ' ', re.sub(r'[\\/:*?"<>|]+', '', s)).strip()[:110]
    with zipfile.ZipFile(a.out, 'w', zipfile.ZIP_STORED) as z:
        for s in data['sections']:
            w = PdfWriter()
            for n in s['pages']: w.add_page(reader.pages[n - 1])
            b = io.BytesIO(); w.write(b)
            z.writestr(f"Division {s['num'][:2]}/{safe(s['num'] + ' - ' + (s['title'] or 'Section'))}.pdf", b.getvalue())
        extra = [int(n) for n, k in data['coverage']['page_section'].items() if k in ('front', 'orphan', 'toc')]
        if extra:
            w = PdfWriter()
            for n in sorted(extra): w.add_page(reader.pages[n - 1])
            b = io.BytesIO(); w.write(b); z.writestr('00 Front matter and unassigned pages.pdf', b.getvalue())
        z.write(os.path.join(a.work, 'section-index.csv'), 'Section index.csv')
    print(f"Wrote {a.out}: {len(data['sections'])} section PDFs" + (' + front matter' if extra else '') + ' + Section index.csv')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest='cmd', required=True)
    p = sp.add_parser('split'); p.add_argument('pdf'); p.add_argument('--work', default='work'); p.set_defaults(f=cmd_split)
    p = sp.add_parser('section'); p.add_argument('work'); p.add_argument('section'); p.add_argument('--max-chars', type=int, default=60000); p.add_argument('--skip', type=int, default=0); p.set_defaults(f=cmd_section)
    p = sp.add_parser('search'); p.add_argument('work'); p.add_argument('query'); p.add_argument('--section'); p.add_argument('--limit', type=int, default=60); p.add_argument('--max-chars', type=int, default=60000); p.set_defaults(f=cmd_search)
    p = sp.add_parser('other'); p.add_argument('doc'); p.add_argument('--work', default='work'); p.add_argument('--kind', default='Proposal'); p.add_argument('--print', action='store_true'); p.set_defaults(f=cmd_other)
    p = sp.add_parser('search-other'); p.add_argument('work'); p.add_argument('query'); p.add_argument('--max-chars', type=int, default=40000); p.set_defaults(f=cmd_search_other)
    p = sp.add_parser('pdfs'); p.add_argument('pdf'); p.add_argument('--work', default='work'); p.add_argument('--out', default='sections.zip'); p.set_defaults(f=cmd_pdfs)
    a = ap.parse_args(); a.f(a)


if __name__ == '__main__':
    main()
