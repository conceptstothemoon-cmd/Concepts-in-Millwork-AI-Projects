# data/ (not in GitHub)

The skill reads five files from this folder. They are kept out of GitHub on purpose: they name CIM staff as step owners and spell out HR's internal steps, and this repository is public. The master copy lives in HR's SharePoint (see `skills/cim-hr-checklists-guide.md`). Copy the five files in here before zipping the skill.

| File | Holds | Fields |
|---|---|---|
| `rules.json` | Every checklist step (Hiring, Transfer, Termination) | `checklist`, `step`, `owner`, `applies_when` (e.g. `drives = Yes AND state = AZ`), `offset_days` (days from the person's date), `kind` (`hr`, `owner`, `draft`, `details`, `filing`, `docusign`, `covered`), `order`, and optional `message`, `folder`, `notes`, `due_label` |
| `messages.json` | Email drafts and announcement wording | `label`, `to`, `toAddress`, `subject`, `body`, `group`, `order`; placeholders such as `{name}`, `{preferred_name}`, `{title}`, `{date}`, `{manager}`; text inside `[[...]]` is dropped when a placeholder in it is blank |
| `questions.json` | The yes/no and choice questions asked at intake | `label`, `type` (`yesno`, `choice`, `derived`), `options`, `events`, `order`, `active` |
| `departments.json` | Departments | `order`, `confidential` (true adds the confidentiality agreement), `apparel`, `badged` |
| `settings.json` | Work locations and first-review timing | `locations`, `reviewDays` |

After changing a file, run a sample build (see the guide) before zipping and uploading the skill.
