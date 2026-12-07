# CIM Bid Screener skill: guide for Sales

The Bid Screener skill does the Bid Screener's work inside Claude. Paste or attach bid invites, spec books and estimates in a Claude chat, and Claude sorts the invites, drafts replies, fills in the Innergy opportunity, and answers questions. Nothing is saved to SharePoint or GitHub; the files you need are kept in a Claude Project.

The skill itself is [cim-bid-screener/SKILL.md](cim-bid-screener/SKILL.md).

## What it does

| Job | Give Claude | You get |
|---|---|---|
| **Sort invites** | Pasted invite emails, saved emails (.eml, .msg), invite PDFs, or, with the Outlook connector, "check the bid inbox" | Each invite grouped as *We suggest declining*, *We suggest bid review*, *You decide*, or *Not new invites*, with the GC's tier, the reason and warnings (due soon, out of area, busy week, hard bid, no plans link and more) |
| **Draft replies** | "Draft the replies" after sorting | Decline, "we're reviewing it", request for plans, capacity check to Estimating, and RFI emails, ready to copy |
| **Bid specs to Innergy** | The spec book, invitation to bid, bid form and addenda as PDFs | An Innergy opportunity import file, and a *Spec requirements and RFIs* workbook to attach to the opportunity. Every fact carries its file, page and an exact quote; a quote not found in the PDF is marked **Check** |
| **Answer questions** | A question, plus any invites, bid documents or Innergy estimate exports | A direct answer and what it's based on, with units stated |

## It will never

- send an email without your clear yes
- decline an invite for you (you click the decline on BuildingConnected, SmartBid or Procore)
- price a job, estimate quantities from drawings, or guess margins
- guess a fact the documents don't state ("Not stated", and a blank cell in import files)
- put the GC list, tiers or estimate figures in an email to someone outside CIM

## One-time setup

Do this once for the Sales team. Someone with a CIM Claude seat can do it.

1. **Check the skill is on.** In Claude's settings, open **Skills** (under Capabilities). `cim-bid-screener` should be listed for CIM's organization. If it isn't, upload it as described in [the skills README](README.md).
2. **Turn on code execution and file creation** (same settings page). Without it Claude can't read PDFs or make the Excel and CSV files.
3. **Make a Claude Project** named "Bid Screener" and share it with the Sales and Estimating team.
4. **Add to the Project's files:**
   - **The GC list (optional).** The skill has CIM's GC list built in (64 GCs with tiers and email domains, as of December 1, 2026), so it works without one. Add a newer list here when tiers change: a spreadsheet with columns *GC name*, *Tier* (Top, Mid, Low, Watch, Do Not Bid) and, if you have them, *Other names* (separated by semicolons), *Email domains*, *Notes*. [`gc-list-template.csv`](../projects/bid-screener/gc-list-template.csv) has these columns. A list in the Project always wins over the built-in one, and Claude says which it used.
   - **Innergy's opportunity import template** (recommended): a blank copy of the opportunity import file from Innergy. With it, the import file uses Innergy's exact column names; without it, Claude uses general names that may need matching.
5. **Optional: connect Outlook.** With Claude's Microsoft 365 connector, Claude can search the bid inbox instead of you pasting emails. Ask IT before connecting a shared mailbox.

Everyone in the Project sees the GC list and its tiers, so share the Project only inside CIM.

## Everyday use

Open a chat in the Bid Screener Project and ask in plain words. For example:

- "Here are this morning's invites. Sort them." (then paste or attach them)
- "Check the bid inbox for the last two days." (with the Outlook connector)
- "Draft the replies." / "Draft a capacity check to Estimating for the Aspen Clinic."
- "Here's the spec book and addendum 2 for Aspen Clinic. Fill in the Innergy opportunity."
- "Which bids are due next week from Top or Mid GCs?"
- "From these two estimates, what's our average price per square foot for plastic laminate base cabinets?"

**Keeping a running list:** ask for a bid log and Claude makes an Excel file (Project, GC, Tier, Bid due, Suggestion, Decision, Bid review step, Notes). Save it and attach it next time; Claude doesn't remember between chats.

**Changing a rule** (for example "give new GCs a look instead of suggesting decline"): tell Claude in the chat and it follows your version for that chat. To make it stick, add the rule to the Project's instructions.

**Putting it in Innergy:** in Innergy, import the opportunity file in Sales → Opportunities, then attach the requirements workbook to the new opportunity.

## Good to know

- **Look-alike GC names.** If the invite says "Ridgeline Construction" and the GC list has both "Ridgeline Construction Inc." and "Ridgeline Constructors", Claude won't guess: it names both, with their tiers, and makes it "You decide". Adding the short names a GC uses to *Other names*, and its email domain to *Email domains*, avoids this.
- **Scanned PDFs** have no text to read. Claude says so and asks for a text PDF.
- **Big spec books** (900+ pages) are read section by section; Claude lists the millwork sections it found (06 20, 06 40, 06 60, 06 80, 12 30) before reading them.
- **Invites from bid platforms.** Most invites come from BuildingConnected, SmartBid, Procore or a shared inbox, not the GC's own address. Claude takes the GC from the invite text, not the sender. If the email never names the GC, the invite is "You decide" with "The invite doesn't say which GC sent it"; Claude never suggests declining it.
- **Changing a GC's tier.** Tell Claude ("Move Ridgeline to Top"). It uses the new tier for that chat and hands back an updated GC list spreadsheet; put it in the Project in place of the old one to keep the change. The built-in list only changes when the skill is updated.
- **Claude doesn't remember between chats.** The GC list and Innergy template live in the Project; anything else (a bid log, last week's invites) you attach again.

## Skill and web tool side by side

The [Bid Screener web tool](../projects/bid-screener/) does the same jobs with a shared SharePoint list. They don't share data.

| | Skill | Web tool |
|---|---|---|
| Needs | A Claude seat per user | A CIM Microsoft 365 login per user |
| GC list | A spreadsheet in the Claude Project | A shared list with tiers anyone with access can update |
| Decisions and bid review steps | In the chat, or a bid log file you keep | Saved for the whole team, with who decided |
| Reading invites from the inbox | With the Outlook connector | Save emails and drop them in |
| Spec books to Innergy | Yes | Yes |
| Audit trail for IT | Claude's own records under CIM's plan | SharePoint history plus Azure logs |

If Sales moves to the skill, decide whether to keep the web tool for the shared GC list and bid review, or retire it.

## Updating the skill

The master copy is `skills/cim-bid-screener/SKILL.md` in this repository.

1. Change it through a pull request (Claude Code can make the change from a plain-words request).
2. If you changed the helper code (the `bidtools` block at the end), test it: copy that block into `bidtools.py` and try it on a real invite, a spec book with a millwork section, a GC list and an Innergy estimate export.
3. Upload the new zip in Claude ([skills README](README.md), "Installing or updating a skill").
