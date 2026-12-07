# Concepts in Millwork — AI Projects

Tools built for Concepts in Millwork (CIM).

| Project | What it does | Open it |
|---|---|---|
| [Quality&nbsp;Tracker](projects/quality-tracker/) | A Claude plugin: log quality issues with `/quality-issue` and view them on a shared QC dashboard. Download the `.plugin` file from the folder to install it. | [Download](projects/quality-tracker/cim-quality-control.plugin) |
| [Spec&nbsp;Desk](projects/spec-desk/) | Read spec books, drawings, proposals and estimates; check them against each other with sources for every finding; build room schedules and Microvellum import files. Signs in with Microsoft 365 to open files from SharePoint, share projects, and use Claude through CIM's own service. | [Live Site](https://conceptstothemoon-cmd.github.io/Concepts-in-Millwork-AI-Projects/projects/spec-desk/) |
| [Purchasing&nbsp;Desk](projects/purchasing-desk/) | A weekly purchasing assistant that turns supplier price documents into a quick review and an Innergy update file. | [Live Site](https://conceptstothemoon-cmd.github.io/Concepts-in-Millwork-AI-Projects/projects/purchasing-desk/) |
| [Bid&nbsp;Screener](projects/bid-screener/) (beta) | Screen bid invites by GC tier with warnings, track bid review, and ask questions about past Innergy estimates. Data is stored in CIM's SharePoint; Claude reads invites through a small Azure Function. | [Live Site](https://conceptstothemoon-cmd.github.io/Concepts-in-Millwork-AI-Projects/projects/bid-screener/) |
| [HR&nbsp;Hub](projects/hr-hub/) | Onboarding, offboarding and transfer checklists: builds only the steps that apply to each person, gives every owner their own task list, and shows HR what's overdue. Data is stored in CIM's SharePoint. | [Live&nbsp;Site](https://conceptstothemoon-cmd.github.io/Concepts-in-Millwork-AI-Projects/projects/hr-hub/) |
| [Job&nbsp;Cost&nbsp;Pilot](projects/job-cost/) | Installer mileage from phones, Sage and Innergy cost imports, and a month-end WIP schedule for Accounting. Data is stored in CIM's SharePoint. | [Live&nbsp;Site](https://conceptstothemoon-cmd.github.io/Concepts-in-Millwork-AI-Projects/projects/job-cost/) |
| [Sage&nbsp;to&nbsp;Innergy](projects/sage-to-innergy/) | For Accounting: drop in Sage AP journal PDFs, check the job-cost lines against each journal's Job Cost Recap, and post them to Innergy as added expenses, with a shared log so nothing posts twice. One HTML file; opens in Chrome or Edge. | [Download](projects/sage-to-innergy/Sage%20to%20Innergy.html) |

Each project folder has its own README with setup instructions.

## Claude skills

Skills run inside Claude conversations instead of as web pages. See [skills/](skills/) for how to install and update them.

| Skill | What it does | Guide |
|---|---|---|
| [CIM&nbsp;Bid&nbsp;Screener](skills/cim-bid-screener/SKILL.md) | For Sales: sort bid invites by GC tier, draft replies, turn bid specs into an Innergy opportunity file plus spec requirements and RFIs, and answer bid questions, all in Claude. | [Sales&nbsp;guide](skills/cim-bid-screener-guide.md) |
| [CIM&nbsp;HR&nbsp;Checklists](skills/cim-hr-checklists/SKILL.md) | For HR: builds one person's hiring, promotion/transfer or departure checklist workbook, owner emails, email drafts and Outlook reminders from CIM's rules. Nothing is stored in Claude; the record stays in SharePoint. | [HR&nbsp;guide](skills/cim-hr-checklists-guide.md) |
| [CIM&nbsp;Purchasing&nbsp;Desk](skills/cim-purchasing-desk/SKILL.md) | For Purchasing: a weekly supplier price review that reads price documents, checks them, asks one decision per document, and builds an Innergy cost-update file and supplier questions; also price lookups and a buying list that combines jobs. | [Purchasing&nbsp;guide](skills/cim-purchasing-desk-guide.md) |
