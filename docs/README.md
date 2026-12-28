# Docs

[← Back to the README](../README.md)

## Start here

- [**Setup**](setup.md) — install, first scan, optional PostgreSQL, tests, config files
- [**Gate & rules**](gate.md) — exit codes, thresholds, the 25 finding codes, triage lanes
- [**Interfaces**](cli-api.md) — CLI flags, the HTTP surface, the MCP tools, the Copilot

## Product and specification

- [`PROJECT_REQUIREMENTS.md`](../PROJECT_REQUIREMENTS.md) — `FR-00`…`FR-11` spec, NFRs, pilot plan
- [`PRODUCT.md`](../PRODUCT.md) — users, jobs to be done, scope
- [`DESIGN.md`](../DESIGN.md) — UI design system and screen inventory
- [`PROJECT_CONTEXT.md`](../PROJECT_CONTEXT.md) — origin of the topic, source research, vocabulary
- [`TEST_CASES_T022_V2.md`](../TEST_CASES_T022_V2.md) — acceptance cases

## Demo and pilot

- [DEMO_GUIDE.md](DEMO_GUIDE.md) — how to drive the app in front of an audience
- [DEMO_SCRIPT_4MIN.md](DEMO_SCRIPT_4MIN.md) — the four-minute script
- [DEMO_STORY_ESCALATION.md](DEMO_STORY_ESCALATION.md) — escalation narrative
- [BDD100K_PILOT_RUNBOOK.md](BDD100K_PILOT_RUNBOOK.md) — 300-image pilot and report generation
- [BDD100K_PILOT_CHECKLIST.md](BDD100K_PILOT_CHECKLIST.md) — pre-flight checks

## Operations

- [`DEPLOYMENT_ZCLOUD.md`](../DEPLOYMENT_ZCLOUD.md) — systemd, nginx, secrets on the VPS
- [`DEPLOYMENT.md`](../DEPLOYMENT.md) — cutover, rollback, legacy state import
- [POSTGRESQL_PERFORMANCE.md](POSTGRESQL_PERFORMANCE.md) — pooling, indexes, sizing
- [HERMES_AGENT_GUIDE.md](HERMES_AGENT_GUIDE.md) — MCP server and the `t022-autoqc` skill

## Quality

- [BASELINE_VS_T022_REPORT.md](BASELINE_VS_T022_REPORT.md) — 31-frame manual comparison
- [lead_annotator_workspace_spec_vi.md](lead_annotator_workspace_spec_vi.md) — Lead workspace spec (VI)
- [UI_CHANGELOG.md](UI_CHANGELOG.md) · [PROJECT_REQUIREMENTS_CHANGELOG.md](PROJECT_REQUIREMENTS_CHANGELOG.md)

## Guideline templates

- [GUIDELINE_TEMPLATE.md](GUIDELINE_TEMPLATE.md) — blank form to hand to a client
- [GUIDELINE_UPLOAD_SAMPLE.md](GUIDELINE_UPLOAD_SAMPLE.md) — filled worked example
- [GUIDELINE_UPLOAD_SAMPLE.docx](GUIDELINE_UPLOAD_SAMPLE.docx) — the form served at `/api/guideline/template`
