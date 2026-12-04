# CIM Quality Control Plugin

Quality control issue tracking and analytics for **Concepts in Millwork**.

## What It Does

- **`/quality-issue`** — Log a new QC issue in ~30 seconds through two quick prompts. Issues are written to a shared database that feeds the live dashboard.
- **Live Dashboard** — A real-time dashboard with Executive Summary and Pareto Analysis pages. Tracks issues by severity, department, category, and status across all 12 CIM departments.

## How It Works

The plugin uses a shared artifact database (`db` capability) so every issue logged by any team member appears on the same dashboard in real time. No separate server or database setup is needed.

### Logging an Issue

Say `/quality-issue` or "log a quality issue" and Claude will walk you through:

1. **First prompt**: Project name, M number, category, description
2. **Second prompt**: Severity, caught-by department, created-by department, preliminary root cause (optional)

Issues are assigned a sequential ID (QI-1001, QI-1002, …) and immediately appear on the dashboard.

### Dashboard Pages

- **Executive Summary** — Total/open/resolved counts, resolution rate, issue trend chart, severity breakdown, and a recent issues table
- **Pareto Analysis** — Caught-by and created-by department Pareto charts with cumulative % lines, plus a cross-reference matrix

### Updating Issues

Say "update QI-1045" or "resolve QI-1045" to change an issue's status, add a corrective action, or update the root cause.

## CIM Departments

Estimating · Engineering · Project Management · Procurement · Programming · Case Work · Millwork · Layup · CNC · Edge Banding · Delivery · Installation

## Installation

Install this plugin in the Claude desktop app. After installation, the `/quality-issue` skill will be available in all conversations within the organization.
