#!/usr/bin/env python3
"""Estimate (Innergy / Energy export, Excel or CSV) -> room schedule and Microvellum import file.
Same rules as Spec Desk's Room schedule and Microvellum tabs:

- Finds the tab and header row by itself (e.g. the "Project Spreadsheet" tab, header on row 13). Headers stacked over
  two or three rows ("ARCH" over "ELEV") are joined; a row with any number or dimension ends the header.
- "ITEM TO BE PRICED" is the item identifier (e.g. 201.01); DESCRIPTION is the product name.
- Lines with no item number whose description is a charge (freight, delivery, tax, bond, permit, insurance, overhead,
  profit, markup, contingency, discount, totals...) are skipped and listed. A $0 value is never a reason to skip, and a
  name with a product word ("Overhead cabinets", "Delivery counter") is kept.
- Zero values ("0", "0.00", "0 / ea") and "?" are left blank.
- Dimensions can stay as written (3'-0") or be converted to decimal inches (36) or millimetres (914.4); LENGTH counts as width.

Usage:
  python estimate.py ESTIMATE.xlsx --schedule schedule.xlsx            room schedule (one row per priced line)
  python estimate.py ESTIMATE.xlsx --template "MV import.xlsx" --units in --out microvellum.csv   (or .xlsx)
  python estimate.py ESTIMATE.xlsx --show                               just show what was found (tab, header row, columns, skipped lines)
Options: --sheet NAME, --header-row N (1-based) to override what it finds.
"""
import argparse, csv, os, re, sys

EST_KEYS = re.compile(r'\b(QTY|QUANTITY|LENGTH|WIDTH|HEIGHT|DEPTH|ROOM|ITEM|DESCRIPTION|FINISH|PRODUCT)\b', re.I)
NON_PRODUCT = re.compile(r'^(?:freight|shipping|delivery|crating|fuel surcharge|mobili[sz]ation|demobili[sz]ation|(?:performance |payment )?bonds?|permits?|(?:sales )?tax(?:es)?|insurance|overhead|profit|mark-?up|contingency|discount|escalation|general conditions|travel|per diem|lodging|sub-?total|grand total|total)\b', re.I)
PRODUCT_WORDS = re.compile(r'\b(?:cabinets?|casework|counters?|countertops?|desks?|shel(?:f|ves)|stations?|carts?|pedestals?|panels?|tops?|drawers?|doors?|cases?|benches?|tables?|vanit(?:y|ies)|lockers?|storage|millwork|trim|sills?|units?|islands?|racks?|bins?|windows?)\b', re.I)
ZERO = re.compile(r'^-?0(\.0+)?\s*(/\s*[a-z]+)?$', re.I)
FIELDS = [('room', 'Room #'), ('roomName', 'Room name'), ('item', 'Item / tag'), ('desc', 'Product'), ('qty', 'Qty'), ('width', 'Width'), ('height', 'Height'), ('depth', 'Depth'),
          ('material', 'Material / core'), ('finish', 'Finish / color'), ('notes', 'Special conditions')]
DIMS = {'width', 'height', 'depth'}
MV_SYN = {'room': ['room', 'room #', 'room number', 'location', 'area', 'room # s or name'], 'roomName': ['room name', 'location name'],
          'item': ['item', 'tag', 'mark', 'item #', 'item number', 'item tag', 'item to be priced'], 'desc': ['product', 'product name', 'description', 'name', 'cabinet', 'item name'],
          'qty': ['qty', 'quantity', 'count'], 'width': ['width', 'w', 'length'], 'height': ['height', 'h'], 'depth': ['depth', 'd'], 'material': ['material', 'core', 'material name'],
          'finish': ['finish', 'color', 'colour'], 'notes': ['comments', 'comment', 'notes', 'note', 'special conditions']}
nk = lambda s: re.sub(r'[^a-z0-9#]+', ' ', str(s or '').lower()).strip()


def cell(v):
    if v is None: return ''
    if isinstance(v, float) and v.is_integer(): v = int(v)
    return str(v).strip()


def read_book(path):
    if path.lower().endswith(('.csv', '.txt')):
        with open(path, newline='', encoding='utf-8-sig', errors='replace') as f:
            return {'CSV': [[c.strip() for c in r] for r in csv.reader(f)]}
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    return {ws.title: [[cell(v) for v in row] for row in ws.iter_rows(values_only=True)] for ws in wb.worksheets}


def header_row_of(aoa):
    best, bs = -1, 0
    for i, r in enumerate(aoa[:80]):
        hits = sum(1 for c in r if EST_KEYS.search(c))
        if hits > bs: bs, best = hits, i
    if bs >= 2: return best
    return next((i for i, r in enumerate(aoa) if sum(1 for c in r if c) >= 2), -1)


def parse_sheet(aoa, hi=None):
    if hi is None or hi < 0: hi = header_row_of(aoa)
    if hi < 0: raise SystemExit('No header row found.')
    end = hi
    while end + 1 < len(aoa) and end - hi < 3:
        r = [c for c in aoa[end + 1] if c]
        # a second header row holds only words ("ARCH" over "ELEV"); any number or dimension means data has started
        if not r or any(re.match(r'^-?[\d.,$%]+$', c) or re.match(r'''^\d+\s*['"]|^\d+\s+\d+/\d+\s*"?$''', c) for c in r): break
        end += 1
    width = max((len(r) for r in aoa[hi:end + 1]), default=0)
    headers = [' '.join(x for x in (re.sub(r'\s+', ' ', r[j] if j < len(r) else '').strip() for r in aoa[hi:end + 1]) if x) for j in range(width)]
    rows, nums = [], []
    for k, r in enumerate(aoa[end + 1:]):
        if sum(1 for c in r if c) >= 3: rows.append(r); nums.append(end + 2 + k)
    used = [bool(h) or any(j < len(r) and r[j] for r in rows) for j, h in enumerate(headers)]
    last = max([j for j, u in enumerate(used) if u], default=-1) + 1
    headers = [h or f'Column {j + 1}' for j, h in enumerate(headers[:last])]
    return {'headerRow': hi + 1, 'headers': headers, 'rows': [r[:last] + [''] * (last - len(r)) for r in rows], 'rowNums': nums}


def best_sheet(book):
    best, bs = None, -1
    for name, aoa in book.items():
        hi = header_row_of(aoa)
        if hi < 0: continue
        hits = sum(1 for c in aoa[hi] if EST_KEYS.search(c))
        data = sum(1 for r in aoa[hi + 1:] if sum(1 for c in r if c) >= 3)
        sc = hits * 10 + min(data, 600) / 10
        if sc > bs: bs, best = sc, name
    return best or next(iter(book))


def est_cols(headers):
    H = [nk(h) for h in headers]
    find = lambda *pats: next((i for i, h in enumerate(H) if any(re.search(p, h) for p in pats)), -1)
    return {'room': find(r'room'), 'item': find(r'item to be priced', r'^item\b', r'product code', r'item code', r'^product$'), 'desc': find(r'description', r'item name'),
            'qty': find(r'^qty', r'quantity'), 'width': find(r'^length', r'length$', r'^width', r'width$'), 'height': find(r'^height', r'height$'), 'depth': find(r'^depth', r'depth$'),
            'finish': find(r'finish id', r'^finish$', r'finish'), 'notes': find(r'comment', r'modification', r'^notes?$'),
            'elev': find(r'arch elev', r'^elev'), 'plan': find(r'arch plan', r'^plan'), 'detail': find(r'arch detail', r'^detail')}


def val(r, col, k):
    x = r[col[k]].strip() if col[k] >= 0 and col[k] < len(r) else ''
    return '' if ZERO.match(x) or x == '?' else x


def non_product(r, col):
    item = r[col['item']].strip() if col['item'] >= 0 else ''
    if item and not re.match(r'^-?0(\.0+)?$|^\?$', item): return False
    name = (r[col['desc']].strip() if col['desc'] >= 0 else '') or next((c for c in r if re.search(r'[a-z]{3}', c, re.I)), '')
    return bool(NON_PRODUCT.match(name)) and not PRODUCT_WORDS.search(name)


def to_schedule(est):
    col = est_cols(est['headers'])
    out, skipped = [], []
    for r, rn in zip(est['rows'], est['rowNums']):
        item, desc = val(r, col, 'item'), val(r, col, 'desc')
        if not item and not desc: continue
        if non_product(r, col):
            skipped.append(f"{desc or 'row ' + str(rn)} (row {rn})"); continue
        notes = '; '.join(x for x in [val(r, col, 'notes'), val(r, col, 'elev') and 'Arch elev ' + val(r, col, 'elev'),
                                      val(r, col, 'detail') and 'Arch detail ' + val(r, col, 'detail'), val(r, col, 'plan') and 'Plan ' + val(r, col, 'plan')] if x)
        out.append({'room': val(r, col, 'room'), 'roomName': '', 'item': item, 'desc': desc, 'qty': val(r, col, 'qty'), 'width': val(r, col, 'width'), 'height': val(r, col, 'height'),
                    'depth': val(r, col, 'depth'), 'material': '', 'finish': val(r, col, 'finish'), 'notes': notes, 'source': f'row {rn}'})
    return out, skipped, col


def parse_dim_inches(v):
    s = re.sub(r'[″]', '"', re.sub(r'[′’]', "'", str(v or '').strip()))
    if not s: return None
    m = re.match(r'^(\d+(?:\.\d+)?)\s*mm$', s, re.I)
    if m: return float(m.group(1)) / 25.4

    def frac(t):
        t = t.strip()
        if not t: return 0.0
        p = re.match(r'^(\d+)\s+(\d+)/(\d+)$', t)
        if p: return int(p.group(1)) + int(p.group(2)) / int(p.group(3))
        f = re.match(r'^(\d+)/(\d+)$', t)
        if f: return int(f.group(1)) / int(f.group(2))
        try: return float(t)
        except ValueError: return None
    m = re.match(r"""^(\d+(?:\.\d+)?)\s*'\s*-?\s*(.*?)\s*"?$""", s)
    if m:
        i = frac(m.group(2)); return None if i is None else float(m.group(1)) * 12 + i
    m = re.match(r'^([\d\s/.]+)\s*"?$', s)
    if m: return frac(m.group(1))
    return None


def convert(v, units):
    if units == 'asis': return v
    x = parse_dim_inches(v)
    if x is None: return v
    y = round(x * 25.4 * 10) / 10 if units == 'mm' else round(x * 1000) / 1000
    return str(int(y)) if y == int(y) else str(y)


def as_number(v):
    # Quantities and dimensions go into Excel as numbers so Microvellum and formulas read them as values.
    # Anything that isn't a plain number (3'-0", 2 ea) stays as written.
    if isinstance(v, (int, float)) or not re.fullmatch(r'-?\d+(\.\d+)?', str(v or '').strip()): return v
    f = float(v); return int(f) if f.is_integer() else f


def write_table(path, header, rows, title, numeric=()):
    if path.lower().endswith('.xlsx'):
        rows = [[as_number(v) if i in numeric else v for i, v in enumerate(r)] for r in rows]
        import openpyxl
        from openpyxl.styles import Font
        wb = openpyxl.Workbook(); ws = wb.active; ws.title = title[:31]
        ws.append(header)
        for r in rows: ws.append(r)
        for c in ws[1]: c.font = Font(bold=True)
        for i, h in enumerate(header):
            ws.column_dimensions[openpyxl.utils.get_column_letter(i + 1)].width = min(48, max(10, len(str(h)) + 2, *(len(str(r[i])) * 0.9 for r in rows[:200])))
        ws.freeze_panes = 'A2'
        wb.save(path)
    else:
        with open(path, 'w', newline='', encoding='utf-8-sig') as f:
            w = csv.writer(f, lineterminator='\r\n'); w.writerow(header); w.writerows(rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('estimate'); ap.add_argument('--sheet'); ap.add_argument('--header-row', type=int)
    ap.add_argument('--schedule'); ap.add_argument('--template'); ap.add_argument('--columns', help='Microvellum columns, comma-separated, if there is no template file')
    ap.add_argument('--units', choices=['asis', 'in', 'mm'], default='asis'); ap.add_argument('--out'); ap.add_argument('--show', action='store_true')
    a = ap.parse_args()
    book = read_book(a.estimate)
    sheet = a.sheet or best_sheet(book)
    if sheet not in book: sys.exit(f'No tab named {sheet}. Tabs: {", ".join(book)}')
    est = parse_sheet(book[sheet], (a.header_row - 1) if a.header_row else None)
    rows, skipped, col = to_schedule(est)
    print(f"{os.path.basename(a.estimate)}: tab \"{sheet}\" (tabs: {', '.join(book)}), headers on row {est['headerRow']}, {len(est['rows'])} lines.")
    print('Columns used: ' + ', '.join(f"{k} = {est['headers'][i]!r}" for k, i in col.items() if i >= 0))
    missing = [k for k in ('room', 'item', 'desc', 'qty') if col[k] < 0]
    if missing: print('Not found (check the header row or name them): ' + ', '.join(missing))
    print(f'{len(rows)} product lines.' + (f" Skipped {len(skipped)} non-product line(s) with no item number: {'; '.join(skipped)}" if skipped else ''))
    if a.show:
        for r in rows[:15]: print('  ' + ' | '.join(f"{k}={r[k]}" for k in ('room', 'item', 'desc', 'qty', 'width', 'height', 'depth', 'finish') if r[k]))
    if a.schedule:
        write_table(a.schedule, [l for _, l in FIELDS] + ['Source'], [[r[f] for f, _ in FIELDS] + [f"Estimate, {sheet} {r['source']}"] for r in rows], 'Room schedule', numeric={i for i, (f, _) in enumerate(FIELDS) if f in DIMS or f == 'qty'})
        print(f'Saved {a.schedule}')
    if a.out:
        if a.template:
            tb = read_book(a.template); aoa = next(iter(tb.values()))
            hi = next((i for i, r in enumerate(aoa) if sum(1 for c in r if c) >= 2), -1)
            if hi < 0: sys.exit('No header row in the template.')
            mv_cols = [c for c in aoa[hi] if c]
        elif a.columns:
            mv_cols = [c.strip() for c in a.columns.split(',') if c.strip()]
        else:
            mv_cols = ['Room', 'Product Name', 'Quantity', 'Width', 'Height', 'Depth', 'Material', 'Comments']
            print('No Microvellum template given: using the starter layout ' + ', '.join(mv_cols) + '. Give a file Microvellum already imports (--template) to copy its exact columns.')
        mapping = {}
        for h in mv_cols:
            H = nk(h)
            f = next((k for k, syn in MV_SYN.items() if H in syn), None) or next((k for k, syn in MV_SYN.items() if any(x in H for x in syn if len(x) > 2)), None)
            mapping[h] = f
        fin_in_mat = 'material' in mapping.values() and 'finish' not in mapping.values() and any(r['finish'] and not r['material'] for r in rows)
        if fin_in_mat:
            # Estimates carry finish tags (PL-1, QZ-1) but rarely a material column; with no Finish column in the
            # layout, the tag is the best Material value and dropping it would lose information.
            rows = [dict(r, material=r['material'] or r['finish']) for r in rows]
        print('Microvellum columns: ' + ', '.join(f"{h} <- {dict(FIELDS).get(f, '(blank)') if f else '(blank)'}" for h, f in mapping.items()))
        if fin_in_mat:
            print('Material <- the estimate\'s finish tags (PL-1...), because the layout has no Finish column. Tell the person.')
        out = [[convert(r[f], a.units) if f in DIMS else (r[f] if f else '') for h, f in mapping.items()] for r in rows]
        write_table(a.out, mv_cols, out, 'Import', numeric={i for i, f in enumerate(mapping.values()) if f in DIMS or f == 'qty'})
        print(f"Saved {a.out}: {len(out)} rows, dimensions {'as written' if a.units == 'asis' else 'in ' + ('decimal inches' if a.units == 'in' else 'millimetres')}.")


if __name__ == '__main__':
    main()
