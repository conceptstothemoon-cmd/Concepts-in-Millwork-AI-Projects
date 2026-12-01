# Claude skills

Skills for CIM's Claude organization. A skill is a set of instructions (and, here, helper code) that Claude follows inside a normal Claude conversation. Unlike the web tools in `projects/`, a skill has no website, no SharePoint list and no sign-in of its own: each person uses it in their own Claude chats or in a shared Claude Project.

| Skill | For | What it does | Guide |
|---|---|---|---|
| [cim-bid-screener](cim-bid-screener/SKILL.md) | Sales and Estimating | Sorts bid invites by GC tier, drafts replies, turns bid specs into an Innergy opportunity file plus a spec requirements and RFIs workbook, and answers bid questions | [Sales guide](cim-bid-screener-guide.md) |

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
2. In Claude, open **Settings** and the **Skills** section under Capabilities, then upload the zip. A Claude organization owner can add it for everyone in CIM's organization; otherwise each person adds it for themselves.
3. Turn on **code execution and file creation** in the same settings. The skills here read PDFs and make Excel files, which needs it.

Claude's settings pages move from time to time; if these names don't match, search Claude's help center for "skills".

## Changing a skill

Change the `SKILL.md` here first, through a pull request, so GitHub stays the master copy. Then upload the new zip in Claude (step 2 above). A skill's helper code lives inside its `SKILL.md`; test it before uploading (see the guide for each skill).
