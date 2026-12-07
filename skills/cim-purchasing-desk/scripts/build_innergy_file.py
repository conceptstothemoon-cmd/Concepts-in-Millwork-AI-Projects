"""Build the Innergy cost-update file from approved prices.

Usage:
  python build_innergy_file.py approved.csv --out Innergy-cost-update.xlsx
         [--innergy EXPORT --id-col COL --part-col COL [--desc-col COL]]
         [--template INNERGY_IMPORT_TEMPLATE.xlsx]
         [--effective YYYY-MM-DD]

approved.csv has the same columns as prices.csv, plus an optional innergy_id column
(apply_increases.py fills it). Also writes the Import sheet as a CSV
next to the Excel file, for systems that only take CSV. With an Innergy materials export,
rows are matched on vendor part number to get the Innergy ID. Unmatched rows go to
a "Needs a match" sheet so nothing is lost. With --template, the "Import" sheet uses
the template's header row: columns it recognizes are filled, others left blank.
"""
import argparse
import csv
from pathlib import Path

import openpyxl
from openpyxl.styles import Font


def num(v):
    try:
        return float(str(v).replace("$", "").replace(",", "").strip())
    except (TypeError, ValueError):
        return None


def read_table(path, sheet=None):
    p = Path(path)
    if p.suffix.lower() in (".xlsx", ".xlsm"):
        wb = openpyxl.load_workbook(p, read_only=True, data_only=True)
        rows = list((wb[sheet] if sheet else wb.worksheets[0]).iter_rows(values_only=True))
        head_i = next(i for i, r in enumerate(rows) if sum(1 for c in r if c not in (None, "")) >= 2)
        head = [str(c).strip() if c is not None else "" for c in rows[head_i]]
        return head, [dict(zip(head, r)) for r in rows[head_i + 1:]]
    with open(p, newline="", encoding="utf-8-sig") as f:
        rd = csv.DictReader(f)
        return rd.fieldnames, list(rd)


DEFAULT_COLS = ["Innergy ID", "Description", "Unit", "Old cost", "New cost", "Effective date", "Vendor", "Vendor part", "Source document"]
ALIASES = {
    "Innergy ID": ["innergy id", "id", "material id", "item id", "materialid", "item number", "product id"],
    "Description": ["description", "name", "material", "item"],
    "Unit": ["unit", "uom", "u/m"],
    "Old cost": ["old cost", "previous cost", "oldcost"],
    "New cost": ["new cost", "cost", "unit cost", "price", "newcost"],
    "Effective date": ["effective date", "effective", "date", "effectivedate"],
    "Vendor": ["vendor", "supplier"],
    "Vendor part": ["vendor part", "vendor part number", "part", "sku", "vendorpart"],
    "Source document": ["source", "source document", "note", "notes"],
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("approved")
    ap.add_argument("--out", default="Innergy-cost-update.xlsx")
    ap.add_argument("--innergy")
    ap.add_argument("--id-col")
    ap.add_argument("--part-col")
    ap.add_argument("--desc-col")
    ap.add_argument("--cost-col", help="column in the Innergy export with the current cost (fills Old cost)")
    ap.add_argument("--innergy-sheet", help="sheet name in the Innergy export (default: first sheet)")
    ap.add_argument("--template")
    ap.add_argument("--fill", action="append", default=[], metavar="COLUMN=VALUE",
                    help="value for a template column the skill doesn't fill, e.g. --fill \"Category=Hardware\" (repeatable)")
    ap.add_argument("--effective")
    ap.add_argument("--held", help="CSV of prices Jim held back; listed on a Held sheet as a reminder")
    a = ap.parse_args()

    _, approved = read_table(a.approved)
    lookup = {}
    if a.innergy:
        if not (a.id_col and a.part_col):
            raise SystemExit("--innergy needs --id-col and --part-col")
        head, inn = read_table(a.innergy, a.innergy_sheet)
        for col in (a.id_col, a.part_col):
            if col not in head:
                raise SystemExit(f"Column '{col}' not in the Innergy export. Columns are: {[h for h in head if h]}")
        for r in inn:
            part = str(r.get(a.part_col) or "").strip()
            if part:
                lookup[part.upper()] = (r.get(a.id_col), r.get(a.desc_col) if a.desc_col else None, r)

    cols = DEFAULT_COLS
    if a.template:
        cols, _ = read_table(a.template)
        cols = [c for c in cols if c]

    fills = {}
    for f in a.fill:
        if "=" in f:
            k, v = f.split("=", 1)
            fills[k.strip().lower()] = v.strip()

    def value_for(col, rec, export_row):
        key = col.strip().lower()
        for canon, names in ALIASES.items():
            if key == canon.lower() or key in names:
                return rec.get(canon)
        # A template column the skill doesn't know: copy it from the matching Innergy export
        # row when the export has a column with the same name, else use a --fill value.
        if export_row:
            for k, v in export_row.items():
                if k and str(k).strip().lower() == key:
                    return v
        return fills.get(key)

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Import"
    ws.append(cols)
    review = wb.create_sheet("Check before upload")
    review.append(["Innergy ID", "Description", "Unit", "Old cost", "New cost", "Change %", "Vendor", "Vendor part", "Source document"])
    miss = wb.create_sheet("Needs a match")
    miss.append(["Vendor", "Vendor part", "Description", "Unit", "New cost", "Effective date", "Source document"])
    matched = unmatched = skipped = 0
    for r in approved:
        price = num(r.get("price"))
        if price is None:
            skipped += 1
            continue
        part = str(r.get("vendor_part") or "").strip()
        eff = a.effective or r.get("effective_date") or ""
        hit = lookup.get(part.upper()) if lookup else None
        if not hit and (r.get("innergy_id") or "").strip():
            hit = (r["innergy_id"].strip(), None, None)
        rec = {"Innergy ID": hit[0] if hit else None, "Description": (hit[1] if hit and hit[1] else r.get("description")),
               "Unit": r.get("unit"),
               "Old cost": num(r.get("old_price")) if num(r.get("old_price")) is not None else (num(hit[2].get(a.cost_col)) if hit and hit[2] and a.cost_col else None), "New cost": round(price, 4), "Effective date": eff, "Vendor": r.get("vendor"),
               "Vendor part": part, "Source document": r.get("source_doc")}
        if lookup and not hit:
            miss.append([r.get("vendor"), part, r.get("description"), r.get("unit"), round(price, 4), eff, r.get("source_doc")])
            unmatched += 1
        else:
            ws.append([value_for(c, rec, hit[2] if hit else None) for c in cols])
            review.append([rec["Innergy ID"], rec["Description"], rec["Unit"], rec["Old cost"], rec["New cost"],
                           (round((rec["New cost"] - rec["Old cost"]) / rec["Old cost"] * 100, 1) if rec["Old cost"] else None),
                           rec["Vendor"], part, rec["Source document"]])
            matched += 1
    for sheet in (ws, review, miss):
        for c in sheet[1]:
            c.font = Font(bold=True)
        for col in sheet.columns:
            width = max(len(str(c.value or "")) for c in col)
            sheet.column_dimensions[col[0].column_letter].width = min(max(10, width + 2), 60)
    if not lookup:
        wb.remove(miss)
    if a.held:
        _, held = read_table(a.held)
        hs = wb.create_sheet("Held")
        hs.append(["Vendor", "Vendor part", "Description", "Unit", "Price on document", "Old price", "Source document"])
        for r in held:
            hs.append([r.get("vendor"), r.get("vendor_part"), r.get("description"), r.get("unit"), num(r.get("price")), num(r.get("old_price")), r.get("source_doc")])
        for c in hs[1]:
            c.font = Font(bold=True)
    wb.save(a.out)
    csv_out = Path(a.out).with_suffix(".csv")
    inputs = {Path(x).resolve() for x in (a.approved, a.held, a.innergy, a.template) if x}
    if csv_out.resolve() in inputs:  # never overwrite an input file
        csv_out = csv_out.with_name(csv_out.stem + "-import.csv")
    with open(csv_out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        for row in ws.iter_rows(values_only=True):
            w.writerow(row)
    with_id = sum(1 for row in review.iter_rows(min_row=2, values_only=True) if row[0])
    print(f"{matched} prices in the Import sheet ({with_id} with an Innergy ID)" + (f", {unmatched} need a match" if lookup else "") + ("" if with_id or lookup else ". Add the Innergy export to fill in Innergy IDs"))
    if skipped:
        print(f"{skipped} rows had no price and were left out")
    print(f"Wrote {a.out} and {csv_out.name}")


if __name__ == "__main__":
    main()
