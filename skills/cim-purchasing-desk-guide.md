# CIM Purchasing Desk skill: guide for Purchasing

The Purchasing Desk skill is a weekly purchasing assistant for Jim Szabo, inside Claude. Jim drops in the week's supplier price documents. Claude reads them, checks them, asks **one decision per document**, then builds an **Innergy cost-update file** and draft questions for suppliers. It also looks up prices and builds a buying list that combines jobs. The goal is a weekly price review that takes about 10 minutes.

The skill is [cim-purchasing-desk/SKILL.md](cim-purchasing-desk/SKILL.md), with five scripts in [scripts/](cim-purchasing-desk/scripts/). Two of its reference files are **not in GitHub**; see "Where the confidential parts live" below.

## What it does

| Job | Give Claude | You get |
|---|---|---|
| **Weekly price review** | The week's supplier documents: contract price lists, price books, Excel price sheets, increase notices, rep emails, quotes, invoices | A two-line summary; documents from trusted vendors approved by your rules; one short question with numbered choices for each other document; then the Innergy file, supplier question emails, and this week's approved prices to keep |
| **Price lookup** | "What's Wurth charging for the Cliptop 110 hinge?" | The price, unit, vendor, document and date, newest first, compared with Innergy's cost when an Innergy export is available |
| **Buying list** | Upcoming jobs' needs (a pasted list or an Innergy job materials export) | What to order from each vendor and by when, what combining jobs saves in freight and minimum-order charges, and notes on late orders, partial boxes and large-order rules |

**Checks it runs on every price list:**
- a size priced below its neighbors (for example a 20" slide cheaper than the 18" and 22")
- a wrong unit (a 5-gallon part priced per quart)
- a bigger container that costs less per gallon
- changes against the last price: under your auto limit, between the limits, over the hold limit, or decreases
- big drops, missing units, and part numbers listed twice

**Increase notices** (Formica, Sugatsune and similar) are applied to current Innergy costs when an Innergy export is available. A per-square-foot adder is turned into a per-sheet amount (4×8 = 32 sq ft).

## It will never

- send an email, place an order or change Innergy (Claude drafts; Jim sends and uploads)
- invent a price, discount, freight charge or part number
- show a price without saying which document and date it came from
- guess when a document is unclear; it asks

## One-time setup

1. **Check the skill is on.** In Claude's settings, open **Skills** (under Capabilities) and look for `cim-purchasing-desk`. If it isn't there, upload the full skill zip from Purchasing's SharePoint (see [the skills README](README.md)).
2. **Turn on code execution and file creation** in the same settings. The skill reads PDFs and spreadsheets and makes the Excel files.
3. **Make a Claude Project named "Purchasing"** for Jim, and add to its files:
   - **`my-rules.md`**: his limits, trusted vendors, preferred vendors and never-buy list. Start from [`my-rules-template.md`](cim-purchasing-desk/references/my-rules-template.md) (auto-approve under 5%, hold over 50%, Wurth and Hallmark trusted, quotes expire after 30 days, combine jobs within 14 days) and change any number.
   - **`vendor-terms.md`**: freight, minimums, free-freight thresholds and lead times (a copy from the skill's master in SharePoint, corrected as terms change).
   - **An Innergy materials export** (Excel or CSV): Innergy's current costs and IDs, the baseline for comparing prices and matching the Innergy file. Without it, Claude compares against older supplier documents and leaves Innergy IDs blank.
   - **Innergy's cost import template**, once Innergy provides it, so the file's columns match exactly. Until then, the column names may need adjusting the first time.
4. **Set up the Innergy files once.** In the project, attach Jim's materials export and the import template and say **"Set up my Innergy files."** Claude runs `inspect_innergy.py`, reports which columns hold the Innergy ID, vendor part number, name, unit and cost, how many items have a part number, and which template columns it can't fill. Answer its questions (for example what goes in a template column it doesn't know), then save the `innergy-setup.md` it hands back in the project so later reviews use the same columns.
5. **Keep the Project to Purchasing.** It holds CIM's negotiated prices and terms.

## Weekly use

1. Open a chat in the Purchasing project, attach the week's supplier documents, and say **"Run the review."**
2. Read the summary and answer the questions, for example **"1, 2, 1"**.
3. Claude hands back:
   - **Innergy-cost-update.xlsx** (and the same as .csv): the approved prices with Innergy IDs in the template's columns, a **"Check before upload"** sheet showing each item's old and new cost and the change, a "Needs a match" sheet for parts it couldn't find in Innergy, and a "Held" sheet listing what you held back.
   - **Supplier question emails**, one per supplier, for flagged and held prices. Send them yourself.
   - **approved.csv**, "this week's approved prices". Add it to the Purchasing project so next week has a baseline.
4. Look over the "Check before upload" sheet, then upload the Innergy file (the .csv, or the Import sheet) in Innergy.

Other requests that work in the same project:

- "What did Soudal charge for the 230HM cartridge, and has it gone up?"
- "Here are next month's jobs. What should I order and when?"
- "Trust Soudal from now on." (Claude applies it for that chat and gives you an updated `my-rules.md` to save in the project.)

**Watch units:** if Innergy holds a part per box and the supplier prices it each (or the other way round), the change % on the Check sheet looks far too big. Fix the unit before uploading.

**Watch for:** an increase notice whose date has long passed. Claude warns when Innergy may already include the increase; check the old cost before uploading so it isn't applied twice.

## Where the confidential parts live

| Part | GitHub | Purchasing's SharePoint (master) | Claude |
|---|---|---|---|
| `SKILL.md`, the five scripts, `my-rules-template.md` | Yes | Yes | In the uploaded skill |
| `references/document-types.md` (how to read each document type, with CIM's account numbers, reps' names and vendor layouts) | **No** | Yes | In the uploaded skill |
| `references/vendor-terms.md` (each vendor's freight, minimums and lead times) | **No** | Yes | In the uploaded skill |
| Jim's `my-rules.md`, vendor terms, Innergy export, weekly approved prices | No | Optional backup | In the Purchasing project |

The repository is public, and the Purchasing Desk's rule is that prices, account numbers and vendor terms are never committed; both reference files are gitignored. Keep the full skill zip in a Purchasing-only SharePoint folder (for example the "Purchasing Desk" folder that holds the web tool's price file).

## Changing the skill

1. Change `SKILL.md` or a script through a pull request in GitHub. Change the two confidential reference files in the SharePoint copy.
2. Test the scripts (below).
3. Put the full skill together (GitHub files plus the two reference files from SharePoint), zip it, and upload it in Claude's Skills settings.

## Testing the scripts

With Python 3 and `openpyxl`, from the skill folder:

```bash
python scripts/check_prices.py prices.csv --auto 5 --hold 50
python scripts/inspect_innergy.py --export innergy_export.xlsx --template innergy_template.xlsx
python scripts/build_innergy_file.py approved.csv --out Innergy-cost-update.xlsx --innergy innergy_export.xlsx --id-col "<ID column>" --part-col "<part column>" --cost-col "<cost column>" --template innergy_template.xlsx
python scripts/apply_increases.py matches.csv --out approved_increases.csv
python scripts/buying_list.py needs.csv terms.csv --combine-days 14 --out Buying-list.xlsx
```

Each script's first lines list the columns it expects. `inspect_innergy.py` prints the exact `build_innergy_file.py` options for Jim's files. One limit: `build_innergy_file.py` expects a **CSV** export's headings in the first row (an Excel export may have title rows above them). If a CSV export starts with a title, delete those rows or use the Excel export. Try them on a small made-up price list that includes a size out of line, a 5-gallon part priced per quart and a gallon/pail pair, and check each is flagged.

## Skill and web tool side by side

The [Purchasing Desk web tool](../projects/purchasing-desk/) shows the same weekly review on a web page, with prices loaded from SharePoint after Microsoft 365 sign-in, plus a material tracker. The skill reads new supplier documents itself each week; the web tool shows the price file that is built offline. They don't share data.
