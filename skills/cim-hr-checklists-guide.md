# CIM HR checklists skill: guide for HR

The HR checklists skill runs CIM's hiring, promotion/transfer and departure checklists inside Claude for Meheerah in Human Resources. Give Claude a few facts about one person and it returns three files: a checklist workbook, the email drafts, and Outlook calendar reminders. **Nothing is stored in Claude.** The person's SharePoint folder and the Employee Master workbook stay the record.

The skill is [cim-hr-checklists/SKILL.md](cim-hr-checklists/SKILL.md) with its script [scripts/build_checklist.py](cim-hr-checklists/scripts/build_checklist.py). Its rules and message templates (`data/`) are **not in GitHub**; see "Where the rules live" below.

## What you get for each person

| File | What's in it | What to do with it |
|---|---|---|
| **Checklist workbook** (`Checklist - Last, First - Event - date.xlsx`) | Summary (the facts and answers, and the I-9 keep-until date for departures), Checklist (every step with owner, due date and a Done column), DocuSign (the documents for one envelope), Messages (every draft and owner email) | Save it in the person's SharePoint folder and tick steps off there |
| **Messages** (`.md`) | The drafts filled in and ready to paste into Outlook, plus one email per step owner listing their steps | Copy each into Outlook on its send date |
| **Reminders** (`.ics`) | One calendar event per HR step and email, on the right day, with a 9:00 a.m. alert and the draft's full text | Open it in Outlook to add them to your calendar |

How dates work: each step's due date is the person's date plus that step's offset. Steps before the date that land on a weekend move back to Friday; steps after it move forward to Monday. Anything already past moves to today, and the workbook says so.

## Privacy

The skill collects only names, titles, department, manager, location, dates and yes/no answers. It never asks for, keeps or repeats Social Security numbers, birthdates, home addresses, personal phone numbers or emails, pay rates, or medical, benefit-plan or self-ID information. The script stops if the facts contain anything shaped like a Social Security number. Use `Sample:` in front of a name for tests; it never appears in the messages.

When a checklist is finished, the skill reminds you to file what CIM must keep in SharePoint (I-9, signed forms, background report), then delete working copies: uploads to Claude, downloaded files outside SharePoint, leftover drafts, and the Claude conversations about that person.

## One-time setup

1. **Check the skill is on.** In Claude's settings, open **Skills** (under Capabilities) and look for `cim-hr-checklists`. If it isn't there, upload the full skill zip (with its `data/` folder) from HR's SharePoint, as in [the skills README](README.md).
2. **Turn on code execution and file creation** in the same settings. The skill runs a script and makes the workbook and calendar file.
3. **Keep the full skill zip in an HR-only SharePoint folder** (for example *HR → Documents → HR checklists skill*). That copy, with `data/`, is the master for the rules and wording.

The skill is for HR only. Don't share it, or a Claude Project that has it, outside HR: the rules name the people who own each step.

## Everyday use

Start a new Claude chat and say what's happening, for example:

- "New hire: Jordan Lee starts December 14 as an installer."
- "Dana Brooks in the Shop is leaving. Last day December 12, voluntary."
- "Promotion: Sam Ortiz moves from Project Coordinator to APM effective January 4."

Claude asks for the rest in one short fill-in list (names, title, department, manager, location, the date, and the yes/no questions for that event, such as drives on the clock, badged role or company phone). Answer Yes or No; blanks mean No. For a departure it also asks the original hire date, for the I-9 keep-until date. It may ask once for the all-staff, TeamLogic and COBRA addresses; they're optional. It never asks for a departing employee's personal email; add that in Outlook.

Claude then hands back the three files, shows the drafts due first, and ends with how many steps were made for which owners and the next date you need to act.

**When something changes** (a date, the departure type, an answer): tell Claude in the same chat, or start a new one with the old workbook attached. It rebuilds the checklist, says which steps were added, removed or moved, and the new reminders file moves your calendar events instead of duplicating them.

**When a checklist is finished:** say so, and attach the workbook if you want Claude to list any steps not marked Done.

## Where the rules live

The rules are the five files in `data/`:
- the 129 checklist steps, with owners, offsets and when each applies
- the email wording
- the intake questions
- the departments (including which ones need the confidentiality agreement)
- the work locations

| Copy | Where | Includes `data/`? |
|---|---|---|
| Master | HR-only SharePoint folder | Yes |
| In Claude | The uploaded skill | Yes |
| GitHub | `skills/cim-hr-checklists/` | No: `data/` is gitignored because it names staff and the repository is public |

`skills/cim-hr-checklists/data/README.md` in GitHub describes what each file holds, without the contents.

## Changing a rule or an email for good

For example: a new step, a new owner, or different wording on the departure notice.

1. Edit the matching entry in `data/rules.json` or `data/messages.json` in the HR SharePoint copy. (Claude can make the edit for you and give you the updated folder.)
2. Run one sample build to check it (below).
3. Zip the skill folder and upload it in Claude's Skills settings. A skill can't change itself mid-conversation.
4. If you changed `SKILL.md` or the script, also update them in GitHub through a pull request; GitHub is the master copy for those two.

## Testing the skill

From the skill folder, with Python 3 and `openpyxl` installed:

```bash
python3 scripts/build_checklist.py --questions Departure
python3 scripts/build_checklist.py intake.json out
```

A sample `intake.json`:

```json
{"event": "Hire", "legal_name": "Sample: Jordan Lee", "preferred_name": "Jordan", "title": "Installer",
 "department": "Field (installers)", "manager": "Field Supervisor", "location": "Field", "date": "2026-12-14",
 "answers": {"drives": "Yes", "badged": "Yes", "state": "CO", "benefits_eligible": "Yes"}}
```

It prints a summary (steps, DocuSign documents, owners emailed, next HR action, any warnings) and writes the three files to `out/`. With CIM's current rules, that sample makes 23 steps, 15 DocuSign documents and 19 calendar reminders.

## Skill and HR Hub side by side

The [HR Hub web tool](../projects/hr-hub/) runs the same checklists with shared SharePoint lists, and gives each step owner their own task list. The two don't share data.

| | Skill | HR Hub |
|---|---|---|
| Who uses it | HR, with a Claude seat | HR plus every step owner, with a CIM Microsoft 365 login |
| The record | The workbook saved in the person's SharePoint folder | SharePoint lists |
| Step owners | Get an email listing their steps | See and tick off their steps in My tasks |
| Reminders | Outlook calendar file | Overdue list on the dashboard |
| Rules | `data/` files in the skill | The HR Hub Settings list |

If HR keeps using both, change a rule in both places.
