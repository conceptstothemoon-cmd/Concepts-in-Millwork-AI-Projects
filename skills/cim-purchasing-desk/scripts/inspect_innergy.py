"""Look at Jim's Innergy files and work out how to use them.

Usage:
  python inspect_innergy.py [--export EXPORT.xlsx|.csv] [--template TEMPLATE.xlsx|.csv] [--out innergy-setup]

For the materials export it finds the header row on each sheet, guesses which
columns hold the Innergy ID, name, vendor, vendor part number, unit and cost,
and reports how complete they are. For the import template it lists the
columns and which ones the skill knows how to fill.

Writes <out>.md (plain summary) and <out>.json (the column choices), and prints
the exact options to pass to check_prices.py and build_innergy_file.py.
"""
import argparse
import csv
import json
import re
from collections import Counter
from pathlib import Path

# Lowercased header text -> field. Checked in order; first match wins.
GUESSES = {
    "id": ["innergy id", "material id", "materialid", "item id", "product id", "id", "item number", "item #", "item no", "code"],
    "vendor_part": ["vendor part #", "vendor part number", "vendor part", "vendor item #", "vendor item number", "vendor sku", "supplier part", "supplier part number", "mfr part", "manufacturer part", "part number", "part #", "sku"],
    "name": ["name", "material name", "description", "material", "item name", "product name", "item"],
    "vendor": ["vendor", "supplier", "preferred vendor", "default vendor", "vendor name"],
    "unit": ["unit", "uom", "u/m", "unit of measure", "units"],
    "cost": ["cost", "unit cost", "cost per unit", "standard cost", "last cost", "current cost", "price", "unit price"],
    "category": ["category", "type", "material type", "group", "class"],
}
FILLABLE = {
    "id": ["innergy id", "material id", "materialid", "item id", "id", "item number"],
    "name": ["description", "name", "material", "item"],
    "unit": ["unit", "uom", "u/m"],
    "old cost": ["old cost", "previous cost", "oldcost"],
    "new cost": ["new cost", "cost", "unit cost", "price", "newcost"],
    "effective date": ["effective date", "effective", "date", "effectivedate"],
    "vendor": ["vendor", "supplier"],
    "vendor part": ["vendor part", "vendor part number", "part", "sku", "vendorpart"],
    "source": ["source", "source document", "note", "notes"],
}


def sheets(path):
    p = Path(path)
    if p.suffix.lower() in (".xlsx", ".xlsm"):
        import openpyxl
        wb = openpyxl.load_workbook(p, read_only=True, data_only=True)
        for ws in wb.worksheets:
            yield ws.title, [list(r) for r in ws.iter_rows(values_only=True)]
    else:
        with open(p, newline="", encoding="utf-8-sig") as f:
            yield p.stem, [r for r in csv.reader(f)]


def header_row(rows):
    for i, r in enumerate(rows[:40]):
        cells = [str(c).strip() for c in r if c not in (None, "")]
        if len(cells) >= 2 and sum(1 for c in cells if re.search(r"[A-Za-z]", c)) >= max(2, len(cells) * 0.6):
            return i
    return None


def guess(headers):
    low = {h.lower().strip(): h for h in headers if h}
    found = {}
    for field, names in GUESSES.items():
        for n in names:
            if n in low and low[n] not in found.values():
                found[field] = low[n]
                break
        else:
            for h_low, h in low.items():
                if any(n in h_low for n in names[:3]) and h not in found.values():
                    found[field] = h
                    break
    return found


def num(v):
    try:
        return float(str(v).replace("$", "").replace(",", "").strip())
    except (TypeError, ValueError):
        return None


def inspect_export(path):
    best = None
    for title, rows in sheets(path):
        h = header_row(rows)
        if h is None:
            continue
        headers = [str(c).strip() if c is not None else "" for c in rows[h]]
        data = [dict(zip(headers, r)) for r in rows[h + 1:] if any(c not in (None, "") for c in r)]
        cols = guess(headers)
        score = len(cols) * 1000 + len(data)
        if not best or score > best["score"]:
            best = {"sheet": title, "header_row": h + 1, "headers": [x for x in headers if x], "rows": data, "cols": cols, "score": score}
    if not best:
        return {"ok": False, "problem": "No table with column headings found."}
    c, data = best["cols"], best["rows"]
    rep = {"ok": True, "sheet": best["sheet"], "header_row": best["header_row"], "items": len(data), "columns": c, "all_headers": best["headers"]}
    if "vendor_part" in c:
        parts = [str(r.get(c["vendor_part"]) or "").strip() for r in data]
        rep["with_vendor_part"] = sum(1 for p in parts if p)
        rep["duplicate_vendor_parts"] = [p for p, n in Counter(p for p in parts if p).items() if n > 1][:20]
    if "cost" in c:
        rep["with_cost"] = sum(1 for r in data if num(r.get(c["cost"])) is not None)
    if "vendor" in c:
        rep["vendors"] = Counter(str(r.get(c["vendor"]) or "").strip() or "(blank)" for r in data).most_common(15)
    rep["missing"] = [f for f in ("id", "vendor_part", "cost") if f not in c]
    rep["sample"] = [{k: data[i].get(v) for k, v in c.items()} for i in range(min(3, len(data)))]
    return rep


def inspect_template(path):
    for title, rows in sheets(path):
        h = header_row(rows) if rows else None
        if h is None:
            continue
        headers = [str(x).strip() for x in rows[h] if x not in (None, "")]
        mapped, unmapped = {}, []
        for col in headers:
            key = col.lower().strip()
            hit = next((f for f, names in FILLABLE.items() if key == f or key in names), None)
            if hit:
                mapped[col] = hit
            else:
                unmapped.append(col)
        return {"ok": True, "sheet": title, "columns": headers, "filled": mapped, "not_filled": unmapped,
                "example_rows": [r for r in rows[h + 1:h + 3] if any(c not in (None, "") for c in r)]}
    return {"ok": False, "problem": "No column headings found."}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--export")
    ap.add_argument("--template")
    ap.add_argument("--out", default="innergy-setup")
    a = ap.parse_args()
    if not (a.export or a.template):
        raise SystemExit("Give --export and/or --template")
    result, md = {}, ["# Innergy files", ""]
    if a.export:
        e = inspect_export(a.export)
        result["export"] = {k: v for k, v in e.items() if k != "sample"}
        md.append(f"## Materials export: {Path(a.export).name}")
        if not e["ok"]:
            md.append(e["problem"])
        else:
            c = e["columns"]
            md.append(f"Sheet '{e['sheet']}', headings on row {e['header_row']}, {e['items']} items.")
            for f, label in (("id", "Innergy ID"), ("name", "Name"), ("vendor", "Vendor"), ("vendor_part", "Vendor part number"), ("unit", "Unit"), ("cost", "Cost")):
                md.append(f"- {label}: " + (f"'{c[f]}'" if f in c else "NOT FOUND"))
            if "with_vendor_part" in e:
                md.append(f"- {e['with_vendor_part']} of {e['items']} items have a vendor part number (needed to match supplier prices).")
            if e.get("duplicate_vendor_parts"):
                md.append(f"- Vendor part numbers used more than once: {', '.join(e['duplicate_vendor_parts'])}")
            if "with_cost" in e:
                md.append(f"- {e['with_cost']} items have a cost.")
            if e.get("vendors"):
                md.append("- Vendors: " + ", ".join(f"{v} ({n})" for v, n in e["vendors"]))
            if e["missing"]:
                md.append("- Missing: " + ", ".join(e["missing"]) + ". Ask Jim which column holds it, or whether the export can include it.")
            md.append(f"- All headings: {', '.join(e['all_headers'])}")
            if "vendor_part" in c and "cost" in c:
                md.append("")
                md.append("Use with check_prices.py:")
                md.append(f"  --baseline \"{a.export}\" --base-part-col \"{c['vendor_part']}\" --base-price-col \"{c['cost']}\"" + (f" --base-sheet \"{e['sheet']}\"" if Path(a.export).suffix.lower() in ('.xlsx', '.xlsm') else ""))
            if "vendor_part" in c and "id" in c:
                md.append("Use with build_innergy_file.py:")
                md.append(f"  --innergy \"{a.export}\" --id-col \"{c['id']}\" --part-col \"{c['vendor_part']}\"" + (f" --desc-col \"{c['name']}\"" if "name" in c else "")
                          + (f" --cost-col \"{c['cost']}\"" if "cost" in c else "")
                          + (f" --innergy-sheet \"{e['sheet']}\"" if Path(a.export).suffix.lower() in ('.xlsx', '.xlsm') else ""))
        md.append("")
    if a.template:
        t = inspect_template(a.template)
        result["template"] = t
        md.append(f"## Import template: {Path(a.template).name}")
        if not t["ok"]:
            md.append(t["problem"])
        else:
            md.append(f"Columns, in order: {', '.join(t['columns'])}")
            md.append("Filled by the skill: " + (", ".join(f"{k} (from {v})" for k, v in t["filled"].items()) or "none"))
            if t["not_filled"]:
                exp_cols = {h.lower() for h in (result.get("export", {}).get("all_headers") or [])}
                from_export = [c for c in t["not_filled"] if c.lower() in exp_cols]
                other = [c for c in t["not_filled"] if c.lower() not in exp_cols]
                if from_export:
                    md.append("Copied from the matching export row automatically: " + ", ".join(from_export) + ".")
                if other:
                    md.append("Not filled: " + ", ".join(other) + ". Ask Jim what goes in them (pass --fill \"Column=value\") or whether they can stay blank.")
            md.append(f"Use with build_innergy_file.py:  --template \"{a.template}\"")
    Path(a.out + ".md").write_text("\n".join(md) + "\n", encoding="utf-8")
    Path(a.out + ".json").write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
