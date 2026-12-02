# LeadDesk — notes for Claude

Owner: Manuraj Verma (not a developer — explain changes in plain words). Hing (asafoetida) B2B lead generation app
that runs locally on his Windows laptop (Python/Flask + SQLite + Playwright, no paid APIs).

## Branches
- `main` — the one version he uses (4.2.1 = 4.2 phone app + 3.1 state-wise cities and Maps-only scoring).
  Runs from `E:\Claude\LeadDesk` on his laptop. The old 4.2 copy in `C:\Users\Ishan\Downloads\LeadDesk_v4.2`
  is only a fallback until he confirms the E: copy works, then it can be deleted.
- `v3` — old desktop-only 3.x history, kept for reference. Do not develop on it.
- To update his laptop copy, write changed files into `E:\Claude\LeadDesk` with the device bridge (never touch `data\`).

## Rules
- Every update he asks for is also committed and pushed here, with a plain-English commit message.
- Never commit `data/` (leads database, backups, browser login, phone keys, logs), `.venv/`, or any password/token.
- His C: drive is nearly full: put nothing new on C:. His projects live in `E:\Claude`.
- Run the tests before pushing: `python -m pytest -q tests` (needs pytest and pyjwt[crypto]).
