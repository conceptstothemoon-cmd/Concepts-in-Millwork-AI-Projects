#!/usr/bin/env python3
"""Build one person's CIM HR checklist from intake facts.

Usage:  python3 build_checklist.py intake.json OUTPUT_DIR
Prints a JSON summary. Writes into OUTPUT_DIR:
  Checklist - <Last, First> - <Event> - <date>.xlsx   (Checklist, DocuSign, Messages, Summary sheets)
  Messages - <Last, First> - <Event>.md                (owner emails, drafts, details, filing paths)
  Reminders - <Last, First> - <Event>.ics              (Outlook calendar reminders)

intake.json keys (only names, titles, dates and yes/no answers; never sensitive data):
  event            "Hire" | "Transfer" | "Departure"
  legal_name, preferred_name, title, previous_title, department, manager,
  location, emp_no, work_email, note
  date             start date / effective date / expected last day (YYYY-MM-DD)
  hire_date        original hire date, departures (YYYY-MM-DD, optional)
  answers          {question_key: true/false or choice text}
  addresses        {"all_staff": "...", "teamlogic": "...", "cobra": "..."} optional
  sequence         0 on the first run; +1 on each update for the same person
  cancel_steps     step IDs from an earlier run that no longer apply (updates only)
  today            optional override (YYYY-MM-DD), for testing
Needs openpyxl.
"""
import json, os, re, sys, datetime as dt
from collections import OrderedDict

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data")
CHECKLIST = {"Hire": "Hiring", "Transfer": "Transfer", "Departure": "Termination"}
NO_EMAIL_OWNERS = {"HR", "Automatic", "New hire", "Employee"}
SENSITIVE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")  # SSN pattern


def load(name):
    with open(os.path.join(DATA, name), encoding="utf-8") as f:
        return json.load(f)


def iso(s, field):
    try:
        return dt.date.fromisoformat(str(s).strip()[:10])
    except Exception:
        sys.exit(f"ERROR: {field} must be a date like 2026-12-08 (got {s!r})")


def nice(d):
    return f"{d:%a}, {d:%b} {d.day}" if d else ""


def eval_rule(rule, ans):
    rule = (rule or "Always").strip()
    if rule.lower() == "always":
        return True
    for part in re.split(r"\s+AND\s+", rule, flags=re.I):
        m = re.match(r"^\s*(\w+)\s*=\s*(.+?)\s*$", part)
        if not m:
            raise ValueError(f"Can't read the condition {rule!r}. Write it like: drives = Yes AND state = AZ")
        v, want = ans.get(m.group(1)), m.group(2).lower()
        if want == "yes":
            ok = v is True
        elif want == "no":
            ok = v is not True
        else:
            ok = str(v if v is not None else "").lower() == want
        if not ok:
            return False
    return True


def keys_in(rule):
    return re.findall(r"(\w+)\s*=", rule or "")


def to_bool(v):
    if isinstance(v, bool):
        return v
    s = str(v).strip().lower()
    if s in ("yes", "y", "true", "1", "x"):
        return True
    if s in ("no", "n", "false", "0", ""):
        return False
    return None


def questions_for(event):
    """Print the intake questions for an event, including keys its rules use that aren't normally asked."""
    rules, questions = load("rules.json"), load("questions.json")
    event = {"Promotion": "Transfer", "Termination": "Departure"}.get(event.title(), event.title())
    ck = CHECKLIST.get(event) or sys.exit("event must be Hire, Transfer or Departure")
    needed = {k for r in rules.values() if r["checklist"] == ck and r.get("active", True) for k in keys_in(r["applies_when"])}
    keys = [k for k, q in sorted(questions.items(), key=lambda x: x[1]["order"]) if q["type"] != "derived" and q.get("active", True) and (event in q.get("events", []) or k in needed)]
    for k in keys:
        q = questions[k]
        print(f"{k}: {q['label']} [{'/'.join(q['options']) if q['type'] == 'choice' else 'Yes/No'}]")


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--questions":
        return questions_for(sys.argv[2])
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    with open(sys.argv[1], encoding="utf-8") as f:
        intake = json.load(f)
    out_dir = sys.argv[2]
    os.makedirs(out_dir, exist_ok=True)
    rules, questions, depts, messages, settings = (load(n) for n in ("rules.json", "questions.json", "departments.json", "messages.json", "settings.json"))

    if SENSITIVE.search(json.dumps(intake)):
        sys.exit("STOP: the intake contains what looks like a Social Security number. Remove it; it is never needed.")

    event = str(intake.get("event", "")).strip().title()
    event = {"Promotion": "Transfer", "Termination": "Departure", "New Hire": "Hire"}.get(event, event)
    if event not in CHECKLIST:
        sys.exit("ERROR: event must be Hire, Transfer or Departure")
    ck = CHECKLIST[event]
    today = iso(intake["today"], "today") if intake.get("today") else dt.date.today()
    date = iso(intake.get("date"), "date")
    hire_date = iso(intake["hire_date"], "hire_date") if intake.get("hire_date") else None
    warnings = []

    legal = str(intake.get("legal_name", "")).strip()
    if not legal:
        sys.exit("ERROR: legal_name is required")
    if not str(intake.get("title", "")).strip():
        warnings.append("Job title is missing.")
    dept_name = str(intake.get("department", "")).strip()
    dept = next((v | {"name": k} for k, v in depts.items() if k.lower() == dept_name.lower()), None) \
        or next((v | {"name": k} for k, v in depts.items() if dept_name and k.lower().startswith(dept_name.lower())), None)
    if not dept:
        warnings.append(f'Department "{dept_name}" is not in the department list; confidentiality agreement treated as not required.')

    # ---- answers: defaults, then normalise ----
    raw = {re.sub(r"[^a-z0-9]+", "_", str(k).strip().lower()).strip("_"): v for k, v in (intake.get("answers") or {}).items()}
    unknown = sorted(k for k in raw if k not in questions)
    if unknown:
        warnings.append("Answers not used by any question: " + ", ".join(unknown))
    ans = {}
    ck_rules = {k: r for k, r in rules.items() if r["checklist"] == ck and r.get("active", True)}
    needed = {k for r in ck_rules.values() for k in keys_in(r["applies_when"])}
    asked = {k for k, q in questions.items() if event in q.get("events", []) and q.get("active", True) and q["type"] != "derived"}
    for k in sorted(needed | asked | set(raw)):
        q = questions.get(k, {"type": "yesno"})
        if q["type"] == "derived":
            continue
        v = raw.get(k)
        if q["type"] == "choice":
            opts = q.get("options", [])
            match = next((o for o in opts if v is not None and o.lower() == str(v).strip().lower()), None)
            if v not in (None, "") and not match:
                warnings.append(f'{k} = "{v}" is not one of {", ".join(opts)}; used {opts[0] if opts else ""}.')
            ans[k] = match or (opts[0] if opts else "")
            if k not in raw and opts and k != "state":
                warnings.append(f"{k} not answered; assumed {opts[0]}.")
        else:
            b = to_bool(v) if v is not None else False
            if b is None:
                warnings.append(f'{k} = "{v}" is not Yes/No; treated as No.')
                b = False
            ans[k] = b
    ans["confidential_dept"] = bool(dept and dept.get("confidential"))
    unasked_used = sorted(k for k in needed - asked - set(raw) if k != "confidential_dept")

    # ---- facts and placeholders ----
    pref = str(intake.get("preferred_name") or "").strip()
    shown = re.sub(r"^Sample:\s*", "", legal)  # test prefix never appears in messages
    parts = legal.replace("Sample:", "").split()
    first = pref or (parts[0] if parts else legal)
    last = parts[-1] if len(parts) > 1 else legal
    first_legal = " ".join(parts[:-1]) if len(parts) > 1 else ""
    emp_no = str(intake.get("emp_no") or "").strip()
    folder_name = f"{last}, {first_legal}".strip(", ") + (f" ({emp_no})" if emp_no else "")
    i9 = ""
    if event == "Departure":
        a = date.replace(year=date.year + 1) if not (date.month == 2 and date.day == 29) else date + dt.timedelta(days=365)
        if hire_date:
            b = hire_date.replace(year=hire_date.year + 3) if not (hire_date.month == 2 and hire_date.day == 29) else hire_date + dt.timedelta(days=365 * 3 + 1)
            i9 = nice(max(a, b)) + f" ({max(a, b).isoformat()})"
        else:
            i9 = f"{a.isoformat()} at the earliest (add the original hire date to confirm)"
            warnings.append("No original hire date: the I-9 keep-until date can't be confirmed.")
    vals = {
        "name": shown, "preferred_name": pref or shown, "first_name": first, "title": intake.get("title", ""),
        "previous_title": intake.get("previous_title", ""), "department": dept["name"] if dept else dept_name,
        "location": intake.get("location", ""), "date": nice(date), "manager": intake.get("manager") or "their manager",
        "note": (intake.get("note") or "").strip(), "hire_date": nice(hire_date), "folder_name": folder_name,
        "year": str(date.year), "last_year": str(date.year), "i9_retention": i9,
    }

    def fill(text):
        def opt(m):
            inner = m.group(1)
            return re.sub(r"\{(\w+)\}", lambda x: str(vals.get(x.group(1), "")), inner) \
                if all(str(vals.get(k, "")).strip() for k in re.findall(r"\{(\w+)\}", inner)) else ""
        t = re.sub(r"\[\[([\s\S]*?)\]\]", opt, str(text or ""))
        t = re.sub(r"\{(\w+)\}", lambda x: str(vals.get(x.group(1), "")), t)
        t = re.sub(r"[ \t]+\n", "\n", t)
        t = re.sub(r"\n{3,}", "\n\n", t)
        t = re.sub(r"  +", " ", t)
        return t.strip()

    addr = intake.get("addresses") or {}
    fm = messages.get("announce_format", {})

    def compose(key):
        m = messages[key]
        if m.get("group") == "announce":
            body = "\n\n".join(x for x in (fm.get("opening"), m.get("body"), fm.get("signoff")) if str(x or "").strip())
            return {"to": fm.get("to", "All staff"), "address": addr.get("all_staff", ""), "subject": fill(m.get("subject")), "body": fill(body), "label": m.get("label", key)}
        a = {"teamlogic_lockout": addr.get("teamlogic", ""), "cobra_notice": addr.get("cobra", "")}.get(key, m.get("toAddress", ""))
        if key == "separation_form":
            a = ""  # personal address: Meheerah adds it in Outlook; never collected here
        return {"to": m.get("to", ""), "address": a, "subject": fill(m.get("subject")), "body": fill(m.get("body")), "label": m.get("label", key)}

    # ---- steps ----
    on, skipped = [], 0
    for rid, r in sorted(ck_rules.items(), key=lambda x: float(x[1]["order"])):
        if not eval_rule(r["applies_when"], ans):
            skipped += 1
            continue
        off = int(r.get("offset_days") or 0)
        due0 = date + dt.timedelta(days=off)
        wk = due0
        while wk.weekday() >= 5:  # weekend: earlier steps move back to Friday, later steps forward to Monday
            wk += dt.timedelta(days=-1 if off <= 0 else 1)
        due = max(wk, today)
        on.append(dict(r, id=rid, due=due, due_original=due0, clamped=wk < today, weekend=wk != due0))
    covered = [s for s in on if s["kind"] == "covered"]
    tasks = [s for s in on if s["kind"] not in ("covered", "docusign")]
    docusign = [s for s in on if s["kind"] == "docusign"]
    if covered:
        md = date
        while md.weekday() >= 5:
            md -= dt.timedelta(days=1)
        tasks.append({"id": "MASTER", "step": f"Update {shown}'s Employee Master row (then refresh the lists)", "owner": "HR",
                      "kind": "hr", "due": max(md, today), "due_original": date, "clamped": md < today, "weekend": md != date, "due_label": "On the date",
                      "applies_when": "Always", "notes": "Covers: " + "; ".join(f'{s["id"]} {s["step"]}' for s in covered)})
    for s in tasks:
        if s.get("folder"):
            s["path"] = fill(s["folder"])
        if s.get("message"):
            s["msg"] = compose(s["message"]) if s["message"] in messages else None
            if s["msg"] is None:
                warnings.append(f'{s["id"]}: template {s["message"]} is missing.')
    tasks.sort(key=lambda s: (s["due"], float(s.get("order", 999))))
    missing_addr = sorted({s["msg"]["to"] for s in tasks if s.get("msg") and s["kind"] == "draft" and not s["msg"]["address"] and s["message"] != "separation_form"})

    # owner emails
    owners = OrderedDict()
    for s in tasks:
        if s["owner"] in NO_EMAIL_OWNERS:
            continue
        owners.setdefault(s["owner"], []).append(s)
    display = lambda o: re.sub(r"(?<!Safety )\bSupervisor\b", f'Supervisor ({intake.get("manager")})', o) if intake.get("manager") else o
    who = pref or shown
    owner_emails = []
    for o, ss in owners.items():
        lines = [f"Hi,", "", f"{who} ({vals['title']}, {vals['department']}) has a {event.lower()} {'starting' if event == 'Hire' else 'effective' if event == 'Transfer' else 'with a last day of'} {nice(date)}. Here are your steps:", ""]
        lines += [f"- {nice(s['due'])}: {s['step']}" for s in ss]
        lines += ["", "Please reply when each one is done.", "", "Thank you,", "Meheerah"]
        owner_emails.append({"owner": display(o), "subject": f"{event}: {who}, {nice(date)}: your steps", "body": "\n".join(lines)})

    # ---- files ----
    stem = f"{folder_name.split(' (')[0]} - {event}"
    safe = lambda s: re.sub(r'[\\/:*?"<>|]+', "-", s)
    xlsx = os.path.join(out_dir, safe(f"Checklist - {stem} - {date.isoformat()}.xlsx"))
    md = os.path.join(out_dir, safe(f"Messages - {stem}.md"))
    ics = os.path.join(out_dir, safe(f"Reminders - {stem}.ics"))

    write_xlsx(xlsx, tasks, docusign, owner_emails, intake, vals, event, date, ans, skipped, covered, warnings, today)
    write_md(md, tasks, owner_emails, event, who, date)
    n_events = write_ics(ics, tasks, docusign, intake, legal, who, today, emp_no)

    nxt = next((s for s in tasks if s["owner"] == "HR"), None)
    print(json.dumps({
        "event": event, "person": legal, "date": date.isoformat(), "steps": len(tasks), "docusign_documents": len(docusign),
        "covered_by_master": len(covered), "skipped": skipped, "owners_emailed": [e["owner"] for e in owner_emails],
        "drafts": [s["msg"]["label"] for s in tasks if s.get("msg") and s["kind"] == "draft"],
        "calendar_events": n_events, "next_hr_action": f'{nice(nxt["due"])}: {nxt["step"]}' if nxt else "",
        "missing_addresses": missing_addr, "questions_assumed_no_not_asked": unasked_used,
        "steps_moved_to_today": [s["id"] for s in tasks if s.get("clamped")], "warnings": warnings,
        "files": [xlsx, md, ics]}, indent=1))


def write_xlsx(path, tasks, docusign, owner_emails, intake, vals, event, date, ans, skipped, covered, warnings, today):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.worksheet.datavalidation import DataValidation
    NAVY, BLUE = "0F2A4A", "1F6FB2"
    wb = Workbook()
    hdr = lambda ws, cols, widths: [(
        setattr(ws.cell(1, i, c), "font", Font(bold=True, color="FFFFFF")),
        setattr(ws.cell(1, i), "fill", PatternFill("solid", fgColor=NAVY)),
        setattr(ws.column_dimensions[ws.cell(1, i).column_letter], "width", w)) for i, (c, w) in enumerate(zip(cols, widths), 1)]
    KL = {"hr": "HR", "owner": "Owner task", "draft": "Draft", "details": "Details", "filing": "Filing", "docusign": "DocuSign"}
    ws = wb.active; ws.title = "Checklist"
    hdr(ws, ["Step ID", "Step", "Owner", "Due", "Kind", "How / where to file", "Done", "Done on", "Notes"], [9, 60, 22, 12, 11, 60, 8, 11, 30])
    for i, s in enumerate(tasks, 2):
        how = s.get("path") or s.get("notes", "")
        if s.get("msg"):
            how = (f'Draft to {s["msg"]["to"]}: see Messages sheet' if s["kind"] == "draft" else "Details: see Messages sheet")
        row = [s["id"], s["step"], s["owner"], s["due"], KL.get(s["kind"], s["kind"]), how, "", None, "Due date moved to today (original date has passed)" if s.get("clamped") else "Moved off a weekend" if s.get("weekend") else ""]
        for j, v in enumerate(row, 1):
            c = ws.cell(i, j, v); c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.cell(i, 4).number_format = "m/d/yyyy"; ws.cell(i, 8).number_format = "m/d/yyyy"
    dv = DataValidation(type="list", formula1='"Yes,N/A"', allow_blank=True); ws.add_data_validation(dv); dv.add(f"G2:G{len(tasks) + 1}")
    ws.freeze_panes = "C2"; ws.auto_filter.ref = f"A1:I{len(tasks) + 1}"
    d = wb.create_sheet("DocuSign")
    hdr(d, ["Step ID", "Document", "Signer", "Due", "Notes", "Signed"], [9, 60, 14, 12, 50, 8])
    for i, s in enumerate(docusign, 2):
        for j, v in enumerate([s["id"], s["step"], s["owner"], s["due"], s.get("notes", ""), ""], 1):
            d.cell(i, j, v).alignment = Alignment(wrap_text=True, vertical="top")
        d.cell(i, 4).number_format = "m/d/yyyy"
    if not docusign:
        d.cell(2, 2, "No DocuSign documents for this checklist.")
    m = wb.create_sheet("Messages")
    hdr(m, ["Type", "To", "Address", "Send on", "Subject", "Body"], [16, 22, 26, 12, 40, 90])
    r = 2
    for s in tasks:
        if s.get("msg"):
            x = s["msg"]
            for j, v in enumerate(["Details (not an email)" if s["kind"] == "details" else x["label"], x["to"], "" if s["kind"] == "details" else (x["address"] or "(add address)"), s["due"], x["subject"], x["body"]], 1):
                m.cell(r, j, v).alignment = Alignment(wrap_text=True, vertical="top")
            m.cell(r, 4).number_format = "m/d/yyyy"; r += 1
    for e in owner_emails:
        for j, v in enumerate(["Owner steps", e["owner"], "", None, e["subject"], e["body"]], 1):
            m.cell(r, j, v).alignment = Alignment(wrap_text=True, vertical="top")
        r += 1
    sm = wb.create_sheet("Summary")
    sm.column_dimensions["A"].width = 30; sm.column_dimensions["B"].width = 70
    facts = [("Event", event), ("Legal name", vals["name"]), ("Preferred name", intake.get("preferred_name", "")), ("Employee number", intake.get("emp_no", "")),
             ("Job title", vals["title"]), ("Previous job title", vals["previous_title"]), ("Department", vals["department"]), ("Manager", intake.get("manager", "")),
             ("Work location", vals["location"]), ("Date", date), ("Original hire date", intake.get("hire_date", "")), ("Keep I-9 until", vals["i9_retention"]),
             ("", ""), ("Steps on the checklist", len(tasks)), ("DocuSign documents", len(docusign)), ("Steps covered by the Employee Master update", len(covered)),
             ("Steps skipped (don't apply)", skipped), ("Built on", today), ("", ""), ("Answers", "")]
    facts += [(k, "Yes" if v is True else "No" if v is False else v) for k, v in sorted(ans.items())]
    if warnings:
        facts += [("", ""), ("Check these", "")] + [("", w) for w in warnings]
    for i, (a, b) in enumerate(facts, 1):
        sm.cell(i, 1, a).font = Font(bold=bool(a) and b == "" or a in ("Answers", "Check these"), color=NAVY)
        c = sm.cell(i, 2, b); c.alignment = Alignment(wrap_text=True)
        if isinstance(b, dt.date):
            c.number_format = "m/d/yyyy"
    wb.move_sheet("Summary", offset=-3)
    wb.active = 1
    wb.save(path)


def write_md(path, tasks, owner_emails, event, who, date):
    L = [f"# {event}: {who}, {nice(date)}", ""]
    drafts = [s for s in tasks if s.get("msg")]
    if drafts:
        L += ["## Drafts", ""]
        for s in drafts:
            x = s["msg"]
            if s["kind"] == "details":
                L += [f"### {x['label']} (not an email; copy into {x['to']}) · {nice(s['due'])}", "", "```", x["body"], "```", ""]
            else:
                L += [f"### {x['label']} · send {nice(s['due'])}", "", f"**To:** {x['to']}" + (f" <{x['address']}>" if x["address"] else " (add the address in Outlook)" if s["message"] == "separation_form" else " (add the address)"), f"**Subject:** {x['subject']}", "", x["body"], ""]
    if owner_emails:
        L += ["## Owner emails", ""]
        for e in owner_emails:
            L += [f"### To: {e['owner']}", f"**Subject:** {e['subject']}", "", e["body"], ""]
    files = [s for s in tasks if s.get("path")]
    if files:
        L += ["## Filing paths", ""] + [f"- {nice(s['due'])}: {s['step']}  \n  `{s['path']}`" for s in files] + [""]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(L))


def write_ics(path, tasks, docusign, intake, legal, who, today, emp_no):
    seq = int(intake.get("sequence") or 0)
    key = re.sub(r"[^a-z0-9]+", "-", (emp_no or legal.replace("Sample:", "")).lower()).strip("-")
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    esc = lambda t: str(t).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\r\n", "\n").replace("\n", "\\n")

    def fold(line):
        b = line.encode("utf-8"); out = []
        while len(b) > (75 if not out else 74):
            cut = 75 if not out else 74
            while cut > 0 and (b[cut] & 0xC0) == 0x80:
                cut -= 1
            out.append(b[:cut].decode("utf-8")); b = b[cut:]
        out.append(b.decode("utf-8"))
        return "\r\n ".join(out)

    ev = []
    def add(uid_step, day, title, desc, status=None):
        e = ["BEGIN:VEVENT", f"UID:cim-hr-{key}-{uid_step}@conceptsmw", f"DTSTAMP:{stamp}", f"SEQUENCE:{seq}",
             f"DTSTART;VALUE=DATE:{day:%Y%m%d}", f"DTEND;VALUE=DATE:{day + dt.timedelta(days=1):%Y%m%d}",
             f"SUMMARY:{esc(title)}", f"DESCRIPTION:{esc(desc)}", "TRANSP:TRANSPARENT"]
        if status:
            e.append(f"STATUS:{status}")
        else:
            e += ["BEGIN:VALARM", "ACTION:DISPLAY", f"DESCRIPTION:{esc(title)}", "TRIGGER;RELATED=START:PT9H", "END:VALARM"]
        ev.append(e + ["END:VEVENT"])

    for s in tasks:
        if s["owner"] != "HR":
            continue
        if s["kind"] in ("draft", "details") or s["due"] > today:
            desc = s["step"]
            if s.get("msg"):
                x = s["msg"]
                desc = (f"To: {x['to']}" + (f" <{x['address']}>" if x["address"] else "") + f"\nSubject: {x['subject']}\n\n{x['body']}") if s["kind"] == "draft" else x["body"]
            elif s.get("path"):
                desc += f"\nFile in: {s['path']}"
            elif s.get("notes"):
                desc += "\n" + s["notes"]
            add(s["id"], s["due"], f"HR: {s['step']} ({who})", desc)
    if docusign:
        first = min(s["due"] for s in docusign)
        if first > today:
            add("DOCUSIGN", first, f"HR: Send the DocuSign envelope ({who})", "Documents:\n" + "\n".join(f"- {s['step']}" for s in docusign))
    for sid in intake.get("cancel_steps") or []:
        add(sid, today, f"Cancelled: {sid} ({who})", "This step no longer applies.", status="CANCELLED")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Concepts in Millwork//HR checklists//EN", "CALSCALE:GREGORIAN", "METHOD:PUBLISH"]
    for e in ev:
        lines += e
    lines.append("END:VCALENDAR")
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write("\r\n".join(fold(l) for l in lines) + "\r\n")
    return len(ev)


if __name__ == "__main__":
    main()
