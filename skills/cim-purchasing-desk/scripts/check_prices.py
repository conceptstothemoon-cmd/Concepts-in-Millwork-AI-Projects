"""Check extracted supplier prices for likely errors and price changes.

Usage:
  python check_prices.py prices.csv [--auto 5] [--hold 50]
                         [--baseline FILE --base-part-col COL --base-price-col COL]
                         [--out-prefix checks]

prices.csv columns: vendor,vendor_part,description,unit,price,effective_date,
                    source_doc,old_price,pallet_price,category
The baseline (CSV or Excel, e.g. an Innergy materials export) fills old_price
for parts that have none, matched on vendor part number.

Writes <prefix>.md (readable summary) and <prefix>.json (details).
"""
import argparse
import csv
import json
import re
import statistics
from collections import defaultdict
from pathlib import Path


def num(v):
    try:
        return float(str(v).replace("$", "").replace(",", "").strip())
    except (TypeError, ValueError):
        return None


def read_table(path, sheet=None):
    p = Path(path)
    if p.suffix.lower() in (".xlsx", ".xlsm", ".xls"):
        import openpyxl
        wb = openpyxl.load_workbook(p, read_only=True, data_only=True)
        ws = wb[sheet] if sheet else wb.worksheets[0]
        rows = list(ws.iter_rows(values_only=True))
        head_i = next(i for i, r in enumerate(rows) if sum(1 for c in r if c not in (None, "")) >= 2)
        head = [str(c).strip() if c is not None else "" for c in rows[head_i]]
        return [dict(zip(head, r)) for r in rows[head_i + 1:]]
    with open(p, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def size_series(rows):
    """A size in a series priced >10% below the next smaller size and below the next larger.

    Catches typos like a 20-inch slide priced under the 18-inch and 22-inch.
    """
    pat = re.compile(r"^(.*[A-Za-z\-])(\d{1,3})([A-Za-z]{0,2})$")
    dims = re.compile(r"\d[xX]$")  # "30x144" is a sheet size, not a size series
    groups = defaultdict(list)
    for r in rows:
        m = pat.match(r["vendor_part"])
        # Only treat the number as a size when the description shows it as one (12", 20 IN, 500MM, -20).
        if m and r["price"] is not None and not dims.search(m.group(1)) and re.search(r'(\b%s\s?("|IN\b|MM\b))|(-%s\b)' % (m.group(2), m.group(2)), r["description"].upper()):
            groups[(r["vendor"], m.group(1), m.group(3), r["unit"])].append((int(m.group(2)), r))
    flags = []
    for items in groups.values():
        if len(items) < 3:
            continue
        items.sort(key=lambda x: x[0])
        for i in range(1, len(items)):
            size, r = items[i]
            psize, prev = items[i - 1]
            nxt = items[i + 1] if i + 1 < len(items) else None
            if r["price"] < prev["price"] * 0.9 and (nxt is None or r["price"] < nxt[1]["price"]):
                text = f"{r['vendor_part']} ({r['description']}) is ${r['price']:.2f}, less than size {psize} at ${prev['price']:.2f}"
                if nxt:
                    text += f" and size {nxt[0]} at ${nxt[1]['price']:.2f}"
                flags.append({"type": "size_out_of_line", "vendor": r["vendor"], "part": r["vendor_part"], "text": text + ". Possible pricing error."})
    return flags


def unit_mismatch(rows):
    flags = []
    for r in rows:
        desc = (r["description"] or "").upper()
        five_gal = r["vendor_part"].endswith("-5") or re.search(r"\b5\s?G(AL)?\b", desc)
        if five_gal and r["unit"].upper() == "QT":
            flags.append({"type": "unit_mismatch", "vendor": r["vendor"], "part": r["vendor_part"],
                          "text": f"{r['vendor_part']} ({r['description']}) looks like a 5-gallon item but is priced per {r['unit']} at ${r['price']:.2f}. Check the unit."})
    return flags


def odd_rows(rows, old_drop=50):
    """Rows that need a human look: big drops (often a unit change), no unit, repeated part numbers."""
    flags, seen = [], {}
    for r in rows:
        if r["old_price"] and r["price"] is not None and (r["old_price"] - r["price"]) / r["old_price"] * 100 >= old_drop:
            flags.append({"type": "big_drop", "vendor": r["vendor"], "part": r["vendor_part"],
                          "text": f"{r['vendor_part']} ({r['description']}) dropped from ${r['old_price']:.2f} to ${r['price']:.2f}. Was the old price for a case or a different size?"})
        if not r["unit"]:
            flags.append({"type": "no_unit", "vendor": r["vendor"], "part": r["vendor_part"],
                          "text": f"{r['vendor_part']} ({r['description']}) at ${r['price']:.2f} has no unit. Check what the price is for."})
        key = (r["vendor"], r["vendor_part"])
        if r["vendor_part"]:
            if key in seen:
                prev_price, prev_desc = seen[key]
                if prev_price != r["price"]:
                    text = f"{r['vendor_part']} is listed twice with different prices (${prev_price:.2f} and ${r['price']:.2f})."
                elif prev_desc.lower() != r["description"].lower():
                    text = f"{r['vendor_part']} is listed twice with different descriptions ('{prev_desc}' and '{r['description']}')."
                else:
                    text = f"{r['vendor_part']} is listed twice."
                flags.append({"type": "duplicate_part", "vendor": r["vendor"], "part": r["vendor_part"], "text": text})
            seen.setdefault(key, (r["price"], r["description"]))
    return flags


def container_savings(rows):
    by_part = {(r["vendor"], r["vendor_part"]): r for r in rows}
    out = []
    for r in rows:
        if r["vendor_part"].endswith("-1") and r["unit"].upper() == "GA":
            big = by_part.get((r["vendor"], r["vendor_part"][:-2] + "-5"))
            if big and big["unit"].upper() == "PA" and big["price"]:
                per_gal = big["price"] / 5
                save = (r["price"] - per_gal) / r["price"]
                if save > 0:
                    out.append({"vendor": r["vendor"], "gallon_part": r["vendor_part"], "pail_part": big["vendor_part"],
                                "description": r["description"], "gallon_price": r["price"],
                                "pail_per_gallon": round(per_gal, 2), "saves_pct": round(save * 100, 1)})
    return sorted(out, key=lambda x: -x["saves_pct"])


def changes(rows, auto, hold):
    buckets = {"under_auto": [], "between": [], "over_hold": [], "down": [], "no_baseline": 0}
    for r in rows:
        if r["old_price"] in (None, 0) or r["price"] is None:
            buckets["no_baseline"] += 1
            continue
        ch = (r["price"] - r["old_price"]) / r["old_price"] * 100
        item = {"vendor": r["vendor"], "part": r["vendor_part"], "description": r["description"],
                "old": r["old_price"], "new": r["price"], "change_pct": round(ch, 1)}
        if abs(ch) < auto:
            buckets["under_auto"].append(item)
        elif ch <= -auto:
            buckets["down"].append(item)
        elif ch > hold:
            buckets["over_hold"].append(item)
        else:
            buckets["between"].append(item)
    buckets["over_hold"].sort(key=lambda x: -x["change_pct"])
    return buckets


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("prices")
    ap.add_argument("--auto", type=float, default=5)
    ap.add_argument("--hold", type=float, default=50)
    ap.add_argument("--baseline")
    ap.add_argument("--base-part-col")
    ap.add_argument("--base-price-col")
    ap.add_argument("--base-sheet", help="sheet name in an Excel baseline (default: first sheet)")
    ap.add_argument("--out-prefix", default="checks")
    a = ap.parse_args()

    rows = []
    for r in read_table(a.prices):
        rows.append({
            "vendor": (r.get("vendor") or "").strip(), "vendor_part": str(r.get("vendor_part") or "").strip(),
            "description": (r.get("description") or "").strip(), "unit": (r.get("unit") or "").strip(),
            "price": num(r.get("price")), "old_price": num(r.get("old_price")),
            "source_doc": r.get("source_doc") or "",
        })
    if a.baseline:
        if not (a.base_part_col and a.base_price_col):
            raise SystemExit("--baseline needs --base-part-col and --base-price-col")
        base_rows = read_table(a.baseline, a.base_sheet)
        if base_rows and (a.base_part_col not in base_rows[0] or a.base_price_col not in base_rows[0]):
            raise SystemExit(f"Baseline columns not found. Columns are: {list(base_rows[0].keys())}")
        base = {str(b.get(a.base_part_col) or "").strip(): num(b.get(a.base_price_col)) for b in base_rows}
        for r in rows:
            if r["old_price"] is None and base.get(r["vendor_part"]):
                r["old_price"] = base[r["vendor_part"]]

    no_price = [r for r in rows if r["price"] is None]
    rows = [r for r in rows if r["price"] is not None]
    flags = size_series(rows) + unit_mismatch(rows) + odd_rows(rows)
    for r in no_price:
        flags.append({"type": "no_price", "vendor": r["vendor"], "part": r["vendor_part"],
                      "text": f"{r['vendor_part']} ({r['description']}) has no price. Check the document."})
    savings = container_savings(rows)
    ch = changes(rows, a.auto, a.hold)
    compared = len(ch["under_auto"]) + len(ch["between"]) + len(ch["over_hold"]) + len(ch["down"])
    all_changes = [x["change_pct"] for k in ("under_auto", "between", "over_hold", "down") for x in ch[k]]
    median = round(statistics.median(all_changes), 1) if all_changes else None

    result = {"prices": len(rows), "rows_without_price": len(no_price), "by_vendor": {}, "flags": flags, "container_savings": savings,
              "changes": ch, "compared": compared, "median_change_pct": median, "limits": {"auto": a.auto, "hold": a.hold}}
    for r in rows:
        result["by_vendor"][r["vendor"]] = result["by_vendor"].get(r["vendor"], 0) + 1
    Path(a.out_prefix + ".json").write_text(json.dumps(result, indent=2), encoding="utf-8")

    md = [f"# Price checks", "", f"{len(rows)} prices: " + ", ".join(f"{v} {n}" for v, n in result["by_vendor"].items()), ""]
    md.append(f"## Flagged prices ({len(flags)})")
    md += [f"- {f['text']}" for f in flags] or ["- None"]
    md += ["", f"## Bigger container costs less per gallon ({len(savings)})"]
    md += [f"- {s['description']} ({s['gallon_part']}): ${s['gallon_price']:.2f}/gal vs ${s['pail_per_gallon']:.2f}/gal in the pail, saves {s['saves_pct']}%" for s in savings] or ["- None"]
    md += ["", f"## Changes against earlier prices ({compared} compared, {ch['no_baseline']} with no earlier price)"]
    if compared:
        md.append(f"Typical change: {median:+}%")
        md.append(f"- Under {a.auto:g}%: {len(ch['under_auto'])}")
        md.append(f"- Up {a.auto:g}% to {a.hold:g}%: {len(ch['between'])}")
        md.append(f"- Up more than {a.hold:g}%: {len(ch['over_hold'])}")
        md.append(f"- Down {a.auto:g}% or more: {len(ch['down'])}")
        if ch["over_hold"]:
            md += ["", f"### Up more than {a.hold:g}%"]
            md += [f"- {x['part']} {x['description']}: ${x['old']:.2f} to ${x['new']:.2f} ({x['change_pct']:+}%)" for x in ch["over_hold"]]
    Path(a.out_prefix + ".md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))
    print(f"\nSaved to {a.out_prefix}.md and {a.out_prefix}.json")


if __name__ == "__main__":
    main()
