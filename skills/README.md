# Claude skills

Skills for CIM's Claude organization. A skill is a set of instructions (and, here, helper code) that Claude follows inside a normal Claude conversation. Unlike the web tools in `projects/`, a skill has no website, no SharePoint list and no sign-in of its own: each person uses it in their own Claude chats or in a shared Claude Project.

| Skill | For | What it does | Guide |
|---|---|---|---|
| [cim-bid-screener](cim-bid-screener/SKILL.md) | Sales and Estimating | Sorts bid invites by GC tier, drafts replies, turns bid specs into an Innergy opportunity file plus a spec requirements and RFIs workbook, and answers bid questions | [Sales guide](cim-bid-screener-guide.md) |
| [cim-hr-checklists](cim-hr-checklists/SKILL.md) | HR | Builds one person's hiring, promotion/transfer or departure checklist workbook, owner emails, email drafts and Outlook reminders from CIM's rules. Its rules (`data/`) are kept out of GitHub | [HR guide](cim-hr-checklists-guide.md) |
| [cim-purchasing-desk](cim-purchasing-desk/SKILL.md) | Purchasing | Weekly supplier price review: reads price documents, checks them, asks one decision per document, builds an Innergy cost-update file and supplier questions; also price lookups and a buying list. Two reference files (vendor terms, document notes with account numbers) are kept out of GitHub | [Purchasing guide](cim-purchasing-desk-guide.md) |

## Skill or web tool?

| | Skill (in Claude) | Web tool (`projects/`) |
|---|---|---|
| Who can use it | People with a CIM Claude seat | Anyone with a CIM Microsoft 365 login |
| Where the work happens | One person's Claude conversation or Project | A shared web page |
| Shared records | None: the GC list and bid log are files kept in the Claude Project | SharePoint lists everyone sees, with history |
| Where documents go | Into Claude (Anthropic), under CIM's Claude plan | The browser, SharePoint, and CIM's own Claude service |
| Changing it | Edit `SKILL.md`, then update the skill in Claude | Edit the code, merge to `main` |

Use a skill for one person's document-heavy work. Use a web tool when a team shares one list, needs roles, or needs an audit trail.

## Installing or updating a skill

Each skill is one folder with a `SKILL.md` at the top.

1. Make a zip of the skill's folder (the zip holds the `cim-bid-screener` folder, with `SKILL.md` inside):
   ```bash
   cd skills && zip -r cim-bid-screener.zip cim-bid-screener
   ```
   **HR checklists:** its `data/` folder isn't in GitHub. Copy the five data files from HR's SharePoint into `cim-hr-checklists/data/` first, or upload the full zip kept in HR's SharePoint instead.
   **Purchasing Desk:** `references/vendor-terms.md` and `references/document-types.md` aren't in GitHub. Copy them from Purchasing's SharePoint into `cim-purchasing-desk/references/` first, or upload the full zip kept there.
2. In Claude, open **Settings** and the **Skills** section under Capabilities, then upload the zip. A Claude organization owner can add it for everyone in CIM's organization; otherwise each person adds it for themselves.
3. Turn on **code execution and file creation** in the same settings. The skills here read PDFs and make Excel files, which needs it.

Claude's settings pages move from time to time; if these names don't match, search Claude's help center for "skills".

## Changing a skill

Change the `SKILL.md` here first, through a pull request, so GitHub stays the master copy. Then upload the new zip in Claude (step 2 above). A skill's helper code lives inside its `SKILL.md` or in a `scripts/` folder; test it before uploading (see the guide for each skill).
