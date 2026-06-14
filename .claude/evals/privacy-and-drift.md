# Privacy And Drift Eval

## Purpose

Verify that changes preserve local-first, private-by-default behavior and do not
drift from `CLAUDE.md`.

## Commands

Run the relevant subset:

```bash
uv run pytest tests/api/test_privacy_scan.py -q
uv run pytest tests/api/test_review_findings.py -q
```

Then run `/anti-drift` as a manual review against the changed files.

## Checklist

- Local provider mode remains the default.
- External providers still require explicit opt-in.
- Secrets are blocked or redacted before AI calls and export.
- Safe error text does not leak raw exception details.
- Export and privacy-report behavior preserve blocked vs redacted vs allowed
  decisions.
- AI outputs retain provider/model/source/context/prompt/artifact trace metadata
  when the touched path creates generated artifacts.
- No new active `open-notebook`, `open_notebook`, or `OPEN_NOTEBOOK_*` naming was
  introduced.
- No personal checkout path, private source data, or raw memory content was added
  to tracked docs.

## Stop Conditions

- Any privacy test fails.
- A provider/export/privacy change lacks targeted verification.
- Anti-drift finds a high-severity regression.
