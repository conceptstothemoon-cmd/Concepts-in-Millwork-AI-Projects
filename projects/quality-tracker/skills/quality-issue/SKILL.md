---
name: quality-issue
description: >
  This skill should be used when the user asks to "log a quality issue",
  "report a QC problem", "submit a defect", "file a quality report",
  "new quality issue", or needs to record a manufacturing defect, 
  material problem, or workmanship error at Concepts in Millwork.
metadata:
  version: "0.1.0"
  author: "Concepts in Millwork"
---

# Quality Issue Entry

Log a quality control issue to the CIM shared database in under 60 seconds. 
Collect the minimum required fields through quick conversational prompts, 
then write the issue to the artifact database.

## Required Fields (collect these first)

Ask for these in a single AskUserQuestion call with up to 4 questions.
Pre-fill what you can from context (e.g., the user's name as reportedBy).

**First prompt — the essentials:**

1. **Project Name** — which CIM project? (free text, e.g., "Metro Tower Lobby")
2. **M Number** — the drawing sheet number locating the error (e.g., "M01", "M14"). This identifies the page, floor, and room.
3. **Category** — pick one:
   - Dimension Error
   - Material Defect
   - Drawing Mismatch
   - Wrong Hardware
   - Surface Damage
   - Missing Component
   - Alignment Issue
   - Finish Defect
4. **Description** — brief description of what went wrong (free text)

**Second prompt — severity and departments:**

5. **Severity** — Critical / High / Medium / Low
6. **Caught By** — which department found it? One of the 12 CIM departments:
   Estimating, Engineering, Project Management, Procurement, Programming, 
   Case Work, Millwork, Layup, CNC, Edge Banding, Delivery, Installation
7. **Created By** — which department originated the error? Same list.
8. **Preliminary Root Cause** (optional) — initial assessment. Label it 
   "Preliminary" because real root cause analysis requires a multidisciplinary team.
   Common causes: Spec Misread, Drawing Revision Missed, Vendor Error, 
   Machine Calibration, Training Gap, Communication Breakdown, Process Skip, 
   Material Substitution

## Writing the Issue

After collecting the fields, construct the issue document:

```
{
  "issueId": "QI-<next sequential number>",
  "dateReported": "<today's date as ISO string>",
  "projectName": "<from user>",
  "mNumber": "<from user>",
  "category": "<from user>",
  "description": "<from user>",
  "severity": "<from user>",
  "caughtBy": "<from user>",
  "createdBy": "<from user>",
  "status": "Open",
  "preliminaryRootCause": "<from user or empty string>",
  "correctiveAction": "",
  "reportedBy": "<user's name from context>",
  "reportedByEmail": "<user's email if known>",
  "createdAt": "<ISO timestamp>"
}
```

Use the ArtifactData tool to write this document to the shared dashboard's 
`issues` collection. The dashboard artifact URL is stored in 
`references/dashboard-info.md` — read it to get the artifact URL.

Steps to write:
1. Read `references/dashboard-info.md` to get the dashboard artifact URL
2. Use ArtifactData with action "query" on collection "issues", ordered by 
   "issueId" descending, limit 1, to find the last issue number
3. Use ArtifactData with action "set" to write the new issue document 
   with doc_id matching the issueId (e.g., "QI-1088")
4. Confirm to the user: show the issue ID, severity badge, and a one-line 
   summary. Mention they can view it on the live dashboard.

## Speed Target

The entire interaction should take 30–45 seconds. Two AskUserQuestion 
prompts max. Do not ask for fields that can be auto-filled (date, status, 
reportedBy). If the user provides multiple fields in their initial message, 
skip asking for those.

## Updating an Issue

If the user asks to "update issue QI-1045" or "resolve QI-1045" or 
"change status of QI-1045":

1. Read the dashboard URL from `references/dashboard-info.md`
2. Use ArtifactData with action "get" to fetch the existing document
3. Ask what to change (status, corrective action, root cause)
4. Use ArtifactData with action "update" to merge the changes
5. Confirm the update
