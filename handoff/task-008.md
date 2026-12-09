# Task 008 — Publish the verified release to both GitHub repositories

Phase: Release publication after phase 4.
Goal: Publish the same release commit to https://github.com/gorkenvm/PdfTableFinder and https://github.com/climate-accountability-api/PdfTableFinder with an English README.
Acceptance: Verify the README is in English and the mode examples are present. Check the frozen release identifier, tests and ruff. Publish the complete project to the default branches and verify both remote branch SHAs against the local release SHA. Report links, SHAs and any unresolved blockers in handoff/report-008.md.
Scope: README, release preparation, git commit and pushes. Preserve remote history and use ordinary fast-forward pushes. Include project files needed by the release and its documentation, keep local-only artifacts and credentials out, preserve canonical eval content. Keep the holdout closed. Use existing authenticated tooling, and handle in-scope recoverable publishing issues.
Decisions that apply: The user accepted the current quality and explicitly requested publication to both repositories. Update the publication decision in PLAN.md as part of the release.
Commit: yes, message: "Release PDF table detection and evaluation tools". Push to both repositories named above.
