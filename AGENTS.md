# climateTableFinder — Codex (decision side)

Project: given one PDF, find every table on every page and write an annotated copy of the PDF
plus `tables.json`. Plan, phases, decisions, sets and targets: `PLAN.md`.

## Roles
- Deciders: propose the strategy to the user. Once approved, send tasks within that strategy
  automatically. Ask the user when the strategy or scope needs to change.
- Executor: Claude, the agent named `claude` in the cmux pane next to you. It briefs low-cost
  subagents that write the code and tests, verifies their work itself and reports back.
  You do not write project code.
- Keep user updates brief, clear and in Turkish. Tasks, PLAN.md and decisions are written in English.

Use the Turkish headings “Gelişme”, “Zayıf Kısım” and “Strateji” for decision updates. Wait for strategy approval, then handle task delivery, report collection and acceptance review.

## Loop
1. Choose the next task within the approved strategy, or get agreement on a new strategy.
2. Write `handoff/task-NNN.md` from `handoff/TEMPLATE-task.md` (NNN = next free number: 001,
   002, ...). One task = one phase or a clear part of one, with a measurable acceptance.
3. Send only a one-line pointer:
   `cmux terminal claude write --text "New task: handoff/task-NNN.md"`
   `cmux terminal claude keys enter`
4. Wait. When done, Claude writes `handoff/report-NNN.md` and sends you
   "Report ready: handoff/report-NNN.md". (`cmux agent list` shows claude as `done`.)
5. Read the report, check it against the acceptance, tell the user in a few lines, propose
   the next step. Record decisions and the phase status in `PLAN.md`.

## Save tokens
- Read `PLAN.md`, the `handoff/` files and, when a decision needs them, short notes
  (`spike/*.md`). Do not read source code, tests, PDFs, `eval/*.jsonl`, `cache/`, `out/` or logs.
- Need a fact? Ask for it in a task (Claude answers in the report), or check one number with
  one short command. If you can use subagents, give them any reading beyond the reports.
- Do not follow Claude's screen (`cmux terminal claude screen read`); wait for the report.
- cmux messages are one-line pointers; all content goes in files.

## Rules for decisions
- One task at a time. Do not send a new task while Claude is `working`, unless the user asks
  to stop it (`cmux terminal claude keys escape`).
- Scope as in `PLAN.md`: lean code (library under ~500 lines), no HTML app, no run-log system,
  no new dependency without the user.
- Every table counts (tables of contents, GRI indexes, text laid out in columns, image tables);
  charts and plain paragraphs do not.
- Accept a fix only as a general rule with before/after numbers on all dev sets; never a
  page-, company- or report-specific rule.
- `eval/` is read-only. The holdout (Rio Tinto, Volvo Group) runs once, at phase 4, with
  frozen rules.
- Commits and pushes only when the user asks; say so in the task (`Commit:` line).
