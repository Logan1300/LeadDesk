# LeadDesk — notes for Claude

Owner: Manuraj Verma (not a developer — explain changes in plain words). Hing (asafoetida) B2B lead generation app
that runs locally on his Windows laptop (Python/Flask + SQLite + Playwright, no paid APIs).

## Branches
- `main` — the version he uses every day (4.x, with the phone companion app). Runs from
  `C:\Users\Ishan\Downloads\LeadDesk_v4.2\LeadDesk` on his laptop until it is moved to `E:\Claude\LeadDesk`.
- `v3` — desktop-only version 3.x in `E:\Claude\LeadDesk` (state-wise cities, Maps-only scoring added in 3.1).

## Rules
- Every update he asks for is also committed and pushed here, with a plain-English commit message.
- Never commit `data/` (leads database, backups, browser login, phone keys, logs), `.venv/`, or any password/token.
- His C: drive is nearly full: put nothing new on C:. His projects live in `E:\Claude`.
- Run the tests in `tests/` (each file runs with `python tests/<file>.py`) before pushing.
