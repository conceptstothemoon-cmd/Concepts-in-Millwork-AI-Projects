"""Apply supplier increases (percent or per-square-foot) to current Innergy costs.

Usage:
  python apply_increases.py matches.csv --out approved_increases.csv

matches.csv has one row per Innergy item an increase applies to (you decide the
matches by reading the notice and the Innergy export, then write this file):
  innergy_id,vendor,vendor_part,description,unit,old_cost,increase_type,amount,sqft,effective_date,source_doc
increase_type is "percent" (amount 49 means +49%) or "per_sqft" (amount 0.10 means
+$0.10 per square foot; sqft is the item's area, e.g. 32 for a 4x8 sheet).

Writes rows in the prices.csv layout (price = new cost, old_price = old cost) so
build_innergy_file.py can include them, and prints a table of old and new costs.
"""
import argparse
import csv


def num(v):
    try:
        return float(str(v).replace("$", "").replace(",", "").strip())
    except (TypeError, ValueError):
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("matches")
    ap.add_argument("--out", default="approved_increases.csv")
    a = ap.parse_args()
    with open(a.matches, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    out, problems = [], []
    for r in rows:
        old, amt, kind = num(r.get("old_cost")), num(r.get("amount")), (r.get("increase_type") or "").strip().lower()
        if old is None or amt is None:
            problems.append(f"{r.get('vendor_part')}: missing old cost or amount")
            continue
        if kind == "percent":
            new, how = old * (1 + amt / 100), f"+{amt:g}%"
        elif kind == "per_sqft":
            sq = num(r.get("sqft"))
            if not sq:
                problems.append(f"{r.get('vendor_part')}: per-square-foot increase needs sqft")
                continue
            new, how = old + amt * sq, f"+${amt:.2f}/sq ft x {sq:g} sq ft"
        else:
            problems.append(f"{r.get('vendor_part')}: increase_type must be percent or per_sqft")
            continue
        out.append({"vendor": r.get("vendor"), "vendor_part": r.get("vendor_part"), "description": r.get("description"),
                    "unit": r.get("unit"), "price": round(new, 2), "effective_date": r.get("effective_date"),
                    "source_doc": r.get("source_doc"), "old_price": round(old, 2), "pallet_price": "", "category": "",
                    "innergy_id": r.get("innergy_id"), "how": how})
        print(f"{r.get('innergy_id') or ''} {r.get('vendor_part')}: ${old:,.2f} -> ${new:,.2f} ({how})")
    cols = ["vendor", "vendor_part", "description", "unit", "price", "effective_date", "source_doc", "old_price", "pallet_price", "category", "innergy_id", "how"]
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(out)
    for p in problems:
        print("Not applied: " + p)
    print(f"{len(out)} items updated. Wrote {a.out}")


if __name__ == "__main__":
    main()
