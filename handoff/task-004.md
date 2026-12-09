# Task 004 — Test column continuity across proposed table splits

Phase: 3. Start after task 003 is reported.

Goal: Test whether a proposed cut through one table can be identified by repeated column positions immediately above and below the cut. Two independent tables can share a column layout, so count valid cuts the rule would suppress as well as erroneous cuts it prevents.

Acceptance: Replay the current default hybrid detector's task-002 split decisions using cached detections and native PDF text coordinates. Fix a general alignment rule before inspecting outcomes. Use the same eligible dev pages, marks, scorer and exclusions as task 002. Score the unchanged and guarded splits, holding all other settings fixed. Report per-set TP, recall, merged/split FN and visual-set FP and precision, plus per-PDF changes. For each affected cut, distinguish a corrected split, a lost valid split, or an inconclusive case (including incomplete or disputed marks). Include the counts even if zero.

Scope: Experiment only. No Docling inference, model downloads, holdout, label changes or production-default change. Reuse unaffected page predictions; where intermediate data are missing, reconstruct only the needed geometry from cached model outputs and the PDFs. Keep task-003 outputs intact. Verify baseline reproduction and report runtime.

Decision: Recommend adoption only if at least one verified erroneous split is corrected, no verified valid split is lost, and measured dev recall and visual precision do not fall. Otherwise report the tradeoff.

Commit: no
