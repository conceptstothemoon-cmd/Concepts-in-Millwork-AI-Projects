# Sage to Innergy

Posts job costs from Sage into Innergy for Accounting. Drop in Sage AP journal PDFs (Enter Invoices, Import Invoices, Record Payments Credit Cards). The page keeps only the lines charged to a job, matches each to the job's Innergy work order and a budget group, and, once someone has checked them, posts them to Innergy as added expenses. It replaces the old Excel workbook with Power Query and macros.

Everything is in one file: [`Sage to Innergy.html`](Sage%20to%20Innergy.html).

## How it works

1. **Connect to Innergy.** Paste an Innergy API key and click Connect. The page loads the open work orders and budget groups, and the expenses already in Innergy (to catch repeats).
2. **Choose the shared posting folder** (first time only). The page keeps two files there that open in Excel:
   - `Posted to Innergy.csv`: every line sent and Innergy's answer, so nothing is posted twice.
   - `Sage to Innergy rules.csv`: work orders and budget groups the team picked by hand, reused next time.
3. **Drop the Sage journal PDFs.** For each PDF, the page checks the job lines it pulled add up to the journal's own **Job Cost Recap** (Match / Differs).
4. **Check the lines.** Each line shows its work order, budget group, cost, date, vendor and invoice. Fix anything marked in yellow, untick lines to leave out, then click **Post**. Lines already posted (in the log or found in Innergy) are held back.
5. **Clear for the next batch.** The rules and the log stay.

**How lines are matched:**
- Sage job 261151 becomes Innergy project P-26-1151.
- Each line goes to that project's open "Accounting" work order.
- The budget group is "Other", unless a saved rule says otherwise.
- When someone picks a different work order or budget group and the line posts, the page remembers it for that Sage job or cost code.

## Open it

Download `Sage to Innergy.html` and open it in **Chrome or Edge**. Keep it in a folder on the Accounting computer, or in a synced SharePoint/OneDrive folder. Opened that way, the posting folder can be shared through SharePoint. Other browsers keep the log and rules on that computer only.

It has been used opened from a local folder. Hosting it on a website (such as GitHub Pages) also needs Innergy to accept calls from that site; that hasn't been tried.

## Security

| | |
|---|---|
| API key | Typed in each time, held in the open page only, never saved; forgotten after 60 idle minutes or when the page closes |
| What it can contact | Only Innergy. A security rule in the page (Content Security Policy) blocks every other address, and only the page's own scripts can run |
| The Sage PDFs | Read on the computer; they are never uploaded. Only the lines you post go to Innergy |
| What it sends | One added expense per line: project, budget group, work order, amount, dates, Sage vendor code (as the External ID), invoice number and the line's description |
| Shared folder | The log and rules hold vendor names, invoice numbers, amounts and job numbers. Put the posting folder somewhere only Accounting can open |
| Libraries | Mozilla's pdf.js 3.11.174 is built into the file (Apache 2.0 license), checked to match the official release byte for byte. Nothing loads from the internet |

## Settings

The business rules are at the top of the file, in a block marked `SETTINGS`, with a note on each:

| Setting | Now | Meaning |
|---|---|---|
| `innergySite` | `https://app.innergy.com` | The Innergy address (if it changes, change the security rule's `connect-src` to match) |
| `projectFromJob` | prefix `P-`, 2 first digits, 4 last digits | Sage job 261151 becomes Innergy project P-26-1151 |
| `workOrderName` | `Accounting` | The work order each expense goes to, matched to the end of its name |
| `budgetGroup` | `Other` | Budget group for every line, unless a saved rule says otherwise |
| `status` | `Open` | Status sent with every line |
| `externalId` | `vendorCode` | `vendorCode` (MCMAST) or `vendorCodeAndInvoice` (MCMAST-72468036) |
| `forgetKeyAfterMinutes` | 60 | Idle minutes before the API key is forgotten |
| `secondsBetweenPosts` | 0.5 | Pause between lines when posting |
| `postedLogFile`, `rulesFile` | `Posted to Innergy.csv`, `Sage to Innergy rules.csv` | The two files in the posting folder |

Change a value between the quotes, save, and reload the page. The settings block isn't a script, so changing it doesn't affect the security rule.

## Changing the code (read before editing)

The security rule at the top lists a fingerprint (`sha256-…`) of each script in the file. **If any script changes, even by one character, the browser refuses to run it and the page stops working** until its fingerprint is updated. After editing a script, recompute the fingerprints and put them in the `script-src` list:

```bash
python3 - "Sage to Innergy.html" <<'EOF'
import re, sys, hashlib, base64
s = open(sys.argv[1], encoding="utf-8").read()
for m in re.finditer(r"<script[^>]*>", s):
    if "application/json" in m.group(0):
        continue
    body = s[m.end():s.find("</script>", m.end())]
    print("'sha256-" + base64.b64encode(hashlib.sha256(body.encode()).digest()).decode() + "'")
EOF
```

The file's scripts, in order:
1. reads the settings
2. pdf.js
3. the pdf.js worker
4. reading the Sage journals
5. building the Innergy lines
6. the Innergy API calls
7. the shared posting folder
8. the page itself

The page calls these Innergy endpoints: `GET /api/projectWorkOrders`, `GET /api/dictionary?dictionaryType=BudgetGroups`, `GET /api/addedExpenses`, and `POST /api/addedExpenses/create`, one expense per call.

## Related

The [Job Cost Pilot](../job-cost/) imports Sage job costs into its WIP schedule; this tool puts them into Innergy itself.
