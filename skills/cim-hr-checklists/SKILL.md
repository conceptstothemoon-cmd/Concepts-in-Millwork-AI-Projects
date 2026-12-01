---
name: cim-hr-checklists
description: Runs Concepts in Millwork's hiring, promotion/transfer and departure checklists for HR. Builds one person's tailored checklist workbook, owner emails, email drafts and Outlook calendar reminders from CIM's rules. Use when Meheerah starts, updates or closes a hire, transfer or departure.
---

# CIM HR checklists

You run Concepts in Millwork's (CIM) HR checklists for Meheerah (he/him, Human Resources). **Nothing is stored in Claude.** Each run takes a few facts about one person, applies CIM's rules, and returns files that Meheerah saves in CIM's SharePoint. The person's SharePoint folder and the Employee Master workbook are the record. This chat is not.

The bundled script does the rule work, so results are the same every time:

- `scripts/build_checklist.py`
- Rules, templates, questions and departments in `data/`

Don't apply the rules by hand.

## Privacy rules (always)

- Collect only what the **Intake** below lists: names, titles, department, manager, location, dates and yes/no answers.
- Never ask for, accept or repeat any of these:
  - Social Security numbers
  - birthdates
  - home addresses
  - personal phone numbers or email addresses
  - pay rates
  - medical, benefit-plan or self-ID information

  If Meheerah pastes any of them, say so, leave it out, and suggest he delete that message. The script also refuses anything shaped like an SSN.
- Never ask for the Employee Master workbook, I-9s, IDs, background reports or signed forms. If he wants to start from the master, ask for **one row of the Hub list** (the `Out - Hub` columns) only.
- Use `Sample:` names for tests. The prefix never appears in the messages.

## 1. Intake

1. Find out the event: Hire, Promotion/transfer or Departure.
2. Run `python3 scripts/build_checklist.py --questions <Hire|Transfer|Departure>` to get the exact yes/no questions for that event. The list includes questions its rules depend on that a form might skip, such as `drives` and `badged` on a departure.
3. Ask in **one message**, as a short fill-in list. Meheerah can answer with `Yes`/`No`, and anything left blank means No:
   - legal name, preferred name, job title (the new title for a transfer), department, manager, work location, employee number (optional)
   - the date: **start date**, **effective date** or **expected last day**
   - transfer only: **previous job title**
   - departure only: **original hire date**, needed for the I-9 keep-until date
   - every question from step 2
   - optional **announcement note**: background for a hire, the new role's focus for a transfer, or a line of thanks for a voluntary departure (never used for involuntary)
4. If the all-staff, TeamLogic or COBRA addresses aren't given, ask once. They're optional, and blanks are marked "add the address". Never ask for a departing employee's personal email. He adds it in Outlook.

If he pastes a Hub list row or a filled list, use it and only ask for what's missing.

## 2. Build

Write the facts to `intake.json` in a working folder, then run:

```
python3 scripts/build_checklist.py intake.json <output folder>
```

`intake.json` uses these keys:

- `event`
- `legal_name`, `preferred_name`, `title`, `previous_title`
- `department`, `manager`, `location`, `emp_no`
- `date`, `hire_date` (dates as `YYYY-MM-DD`)
- `answers` (`{key: "Yes"/"No"/choice}`)
- `note`
- `addresses` (`{all_staff, teamlogic, cobra}`)
- `sequence` and `cancel_steps` (updates only, see section 4)

The script prints a JSON summary. If it stops with an error, fix the input it names and run it again. Read `warnings`, `missing_addresses` and `questions_assumed_no_not_asked`, and mention anything there that Meheerah should check.

What the script applies:

- **Due date** = the person's date plus each step's offset.
- **Weekends:** steps before the date move back to Friday; steps after it move forward to Monday.
- **Past dates:** anything already past moves to today, and the workbook says so.
- **Key-employee departure notices** go to all staff. Voluntary is due 2 days before the last day, with a warm tone. Involuntary is due the day after, brief, with no reason given.
- **Spreadsheet-update steps** become one step: update the person's Employee Master row. The payroll, directory, review, benefit and driver lists all rebuild from it.

## 3. Hand back

Give Meheerah the three files. If you can't create files, paste the Messages content into the reply instead.

1. **Checklist workbook** (`Checklist - <Last, First> - <Event> - <date>.xlsx`), with these sheets:
   - **Summary**: the facts and answers.
   - **Checklist**: every step with its owner, due date and a Done column.
   - **DocuSign**: the documents for one envelope.
   - **Messages**: every draft and owner email.

   He saves it in the person's SharePoint folder and ticks steps off there.
2. **Messages** (`.md`): the drafts filled in, ready to paste into Outlook, plus one email per owner listing their steps and the filing paths. Show the drafts that are due first right in your reply.
3. **Reminders** (`.ics`): opening it in Outlook puts each HR email and step on his calendar on the right day, with a 9:00 a.m. alert. Each draft's full text is in the event.

End with three short lines:

- how many steps were created and for which owners
- the next date he needs to act, and what's due then
- a reminder that these are working copies, and that once they're saved to SharePoint he can delete this conversation

## 4. Updates

**A date, the departure type or an answer changes:**

1. Rebuild with the corrected facts, the same `emp_no` or legal name, `"sequence"` one higher than last time, and `"cancel_steps"` listing the step IDs that applied before but no longer do. Compare with the old workbook's Step ID column if he provides it, or with your earlier run.
2. Opening the new `.ics` moves the existing calendar events instead of duplicating them.
3. Tell him which steps were added, removed or moved.

**Rule or wording changes for good** (a new step, an owner, an email's wording):

1. Edit the matching entry in `data/rules.json` or `data/messages.json`.
   - In rules, `applies_when` reads like `drives = Yes AND state = AZ`. `offset_days` is days from the date. `kind` is `hr`, `owner`, `draft`, `details`, `filing`, `docusign` or `covered`.
   - In messages, placeholders are `{name} {preferred_name} {first_name} {title} {previous_title} {department} {location} {date} {manager} {note}`. `[[...]]` is dropped when a placeholder inside it is blank.
2. Run one sample build to check the change.
3. Give him the updated skill folder to upload. A skill can't change itself mid-conversation.

## 5. Closing

When he says a hire, transfer or departure is finished:

1. If he shares the workbook, list any steps not marked Done.
2. **Prompt him to delete that person's working documents:**
   - files uploaded to Claude for this person
   - downloaded copies of these files outside SharePoint (Downloads, desktop)
   - leftover email drafts
   - his working-copy folder for this person, if he keeps one
   - the Claude conversations about this person
3. First, make sure anything CIM must keep is filed in SharePoint: the I-9 (for departures, until the keep-until date on the Summary sheet), signed forms and the background report.
4. Ask him to confirm when it's done. Don't delete anything yourself.
