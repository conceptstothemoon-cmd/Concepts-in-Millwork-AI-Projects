"""Group upcoming job needs into vendor orders and show what combining saves.

Usage:
  python buying_list.py needs.csv terms.csv [--combine-days 14] [--out Buying-list.xlsx]

needs.csv: job,job_name,vendor_part,description,qty,unit_price,vendor,need_by[,pack_qty]
           need_by can be 2026-12-05 or 12/05/2026; pack_qty is the box or case size, if known
terms.csv: vendor,freight_per_order,min_order,min_charge,free_freight_over,lead_days,big_order_qty,big_order_note[,freight_condition]
Empty terms are treated as unknown: no savings are claimed for them.
"""
import argparse
import csv
from collections import defaultdict
from datetime import date, datetime, timedelta

import openpyxl
from openpyxl.styles import Font


def num(v):
    try:
        return float(str(v).replace("$", "").replace(",", "").strip())
    except (TypeError, ValueError):
        return None


def parse_date(v):
    """Accept 2026-12-05, 12/05/2026, 12/5/26 or an Excel date."""
    if isinstance(v, (date, datetime)):
        return v.date() if isinstance(v, datetime) else v
    v = str(v or "").strip().split(" ")[0]
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y", "%Y/%m/%d"):
        try:
            return datetime.strptime(v, fmt).date()
        except ValueError:
            pass
    return None


def charges(t, amount, freight=True):
    c = 0.0
    fr, free = num(t.get("freight_per_order")), num(t.get("free_freight_over"))
    if freight and fr and not (free and amount >= free):
        c += fr
    mn, mc = num(t.get("min_order")), num(t.get("min_charge"))
    if mn and mc and amount < mn:
        c += mc
    return c


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("needs")
    ap.add_argument("terms")
    ap.add_argument("--combine-days", type=int, default=14)
    ap.add_argument("--out", default="Buying-list.xlsx")
    ap.add_argument("--today", help="today's date (default: the computer's date)")
    a = ap.parse_args()
    today = parse_date(a.today) if a.today else date.today()

    with open(a.needs, newline="", encoding="utf-8-sig") as f:
        needs = list(csv.DictReader(f))
    with open(a.terms, newline="", encoding="utf-8-sig") as f:
        terms = {r["vendor"].strip(): r for r in csv.DictReader(f)}

    no_price = [n for n in needs if num(n.get("unit_price")) is None or not (n.get("vendor") or "").strip()]
    no_date = [n for n in needs if n not in no_price and parse_date(n.get("need_by")) is None]
    by_vendor = defaultdict(list)
    for n in needs:
        if n in no_price or n in no_date:
            continue
        n["_qty"], n["_price"] = num(n["qty"]) or 0, num(n["unit_price"])
        n["_cost"] = n["_qty"] * n["_price"]
        n["_need"] = parse_date(n["need_by"])
        by_vendor[n["vendor"].strip()].append(n)

    orders = []
    for v, items in by_vendor.items():
        items.sort(key=lambda x: x["_need"])
        groups = []
        for n in items:
            if groups and (n["_need"] - groups[-1][0]).days <= a.combine_days:
                groups[-1][1].append(n)
            else:
                groups.append([n["_need"], [n]])
        t = terms.get(v, {})
        for first, lines in groups:
            sub = sum(l["_cost"] for l in lines)
            jobs = defaultdict(float)
            for l in lines:
                jobs[l["job"]] += l["_cost"]
            lead_days = num(t.get("lead_days"))
            order_by = first - timedelta(days=int(lead_days)) if lead_days else None
            notes = []
            late = False
            if order_by is None:
                notes.append("Lead time unknown: ask the vendor. Needed by " + first.isoformat() + ".")
            elif order_by < today:
                late = True
                notes.append(f"Lead time is {lead_days:g} days, so this should have been ordered by {order_by.isoformat()}. Order today and ask the vendor if they can still make " + first.isoformat() + ".")
                order_by = today
            crosses_big = False
            big_qty = num(t.get("big_order_qty"))
            if big_qty:
                per_item = defaultdict(float)
                for l in lines:
                    per_item[l["description"]] += l["_qty"]
                for d, q in per_item.items():
                    if q > big_qty:
                        job_max = max(sum(l["_qty"] for l in lines if l["description"] == d and l["job"] == j) for j in jobs)
                        msg = f"{q:g} of {d} is over {big_qty:g}: {t.get('big_order_note', '')}".strip().rstrip(".") + "."
                        if job_max <= big_qty:
                            crosses_big = True
                            msg += f" Each job on its own is {big_qty:g} or under, so separate POs (shipped together if possible) avoid this."
                        notes.append(msg)
            mn = num(t.get("min_order"))
            under = [j for j, c in jobs.items() if c < mn] if mn else []
            if mn and sub >= mn and under:
                who = "Each job" if len(under) == len(jobs) else "Job " + ", ".join(under)
                notes.append(f"{who} alone is under the ${mn:,.0f} minimum; together they clear it.")
            if not num(t.get("freight_per_order")) and not mn:
                notes.append("Freight terms unknown, so combining savings aren't counted.")
            packs = {}
            for l in lines:
                pk = num(l.get("pack_qty"))
                if pk:
                    packs.setdefault(l["description"], [pk, 0.0])[1] += l["_qty"]
            for d, (pk, q) in packs.items():
                if q % pk:
                    full = -(-q // pk)
                    notes.append(f"{d} comes {pk:g} to a pack; {q:g} is {q / pk:.1f} packs. {full:g} full packs = {full * pk:g}.")
            # Standard freight is only counted when it surely applies: not on a late order with a notice condition.
            freight_sure = not (late and (t.get("freight_condition") or "").strip())
            if num(t.get("freight_per_order")) and (t.get("freight_condition") or "").strip():
                notes.append("Freight: " + t["freight_condition"].strip().rstrip(".") + "." + ("" if freight_sure else " This order is short on notice, so expect actual freight."))
            separate = sum(c + charges(t, c, freight_sure) for c in jobs.values())
            total = sub + charges(t, sub, freight_sure)
            saves = 0.0 if crosses_big else max(0.0, separate - total)
            orders.append({"vendor": v, "order_by": order_by, "lines": lines, "subtotal": sub,
                           "charges": total - sub, "total": total, "saves": saves,
                           "jobs": sorted(jobs), "notes": notes})
    orders.sort(key=lambda o: (o["order_by"] is None, o["order_by"] or date.max))

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "What to order"
    ws.append(["Vendor", "Order by", "Item", "Part", "Qty", "Unit price", "Cost", "For jobs", "Order total", "Saves by combining", "Notes"])
    for o in orders:
        per = defaultdict(lambda: {"qty": 0.0, "jobs": [], "price": 0, "part": ""})
        for l in o["lines"]:
            p = per[l["description"]]
            p["qty"] += l["_qty"]; p["jobs"].append(l["job"]); p["price"] = l["_price"]; p["part"] = l.get("vendor_part", "")
        first = True
        for d, p in per.items():
            ws.append([o["vendor"], o["order_by"].isoformat() if o["order_by"] else "Ask lead time", d, p["part"], p["qty"], p["price"], round(p["qty"] * p["price"], 2),
                       ", ".join(p["jobs"]), round(o["total"], 2) if first else None, round(o["saves"], 2) if first else None,
                       " ".join(o["notes"]) if first else None])
            first = False
    js = wb.create_sheet("By job")
    js.append(["Job", "Job name", "Item", "Part", "Qty", "Vendor", "Need by", "Note"])
    for n in sorted(needs, key=lambda x: (x["job"], x.get("need_by", ""))):
        js.append([n["job"], n.get("job_name"), n.get("description"), n.get("vendor_part"), num(n.get("qty")), n.get("vendor"), n.get("need_by"),
                   "No price on file" if n in no_price else ("Need-by date unreadable" if n in no_date else "")])
    for sheet in (ws, js):
        for c in sheet[1]:
            c.font = Font(bold=True)
        for col in sheet.columns:
            sheet.column_dimensions[col[0].column_letter].width = min(max(10, max(len(str(c.value or "")) for c in col) + 2), 50)
    wb.save(a.out)

    total_save = sum(o["saves"] for o in orders)
    print(f"{len(orders)} orders for {len({n['job'] for n in needs})} jobs. Combining saves about ${total_save:,.0f}.")
    for o in orders:
        print(f"- {o['vendor']}: order by {o['order_by'] or 'unknown (ask vendor)'}, ${o['total']:,.2f} for jobs {', '.join(o['jobs'])}"
              + (f", saves ${o['saves']:,.0f}" if o["saves"] else ""))
        for nt in o["notes"]:
            print(f"    note: {nt}")
    if no_date:
        print(f"{len(no_date)} items have a need-by date I couldn't read: " + "; ".join(f"{n.get('description')} (job {n['job']}, '{n.get('need_by')}')" for n in no_date))
    if no_price:
        print(f"{len(no_price)} items have no price or vendor: " + "; ".join(f"{n.get('description')} (job {n['job']})" for n in no_price))
    print(f"Wrote {a.out}")


if __name__ == "__main__":
    main()
