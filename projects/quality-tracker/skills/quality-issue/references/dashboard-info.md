# CIM Quality Control Dashboard

The shared QC dashboard artifact is published at:

**URL**: `https://claude.ai/artifact/MNCdEaYNjAzD8jUnpeRuSi`

This artifact uses the `db` capability with an `issues` collection.
Each issue document is keyed by its `issueId` (e.g., "QI-1001").

## Database Schema

**Collection**: `issues`

| Field | Type | Description |
|-------|------|-------------|
| issueId | string | Sequential ID, e.g. "QI-1001" |
| dateReported | string | ISO date string |
| projectName | string | CIM project name |
| mNumber | string | Drawing sheet number (M01, M02, etc.) |
| category | string | Issue category |
| description | string | What went wrong |
| severity | string | Critical / High / Medium / Low |
| caughtBy | string | Department that found the issue |
| createdBy | string | Department that caused the issue |
| status | string | Open / Investigating / Resolved |
| preliminaryRootCause | string | Initial root cause assessment |
| correctiveAction | string | Action taken to resolve |
| reportedBy | string | Person who reported |
| reportedByEmail | string | Reporter's email |
| createdAt | string | ISO timestamp of creation |

## Access Rules

All signed-in users can read and write issues (the QC system is 
transparent — everyone sees everything). The `db` rules use default 
access: `interact` level can read and write shared documents.
