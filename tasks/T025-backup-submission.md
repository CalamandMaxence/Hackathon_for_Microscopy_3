---
id: T025
title: "Backup submission: what we have now, as a proof of concept"
owner: max
status: doing
branch: max/T025-backup-submission
depends: [T010, T013]
---

## Goal
A complete hand-in made only from results that exist today, so there is always something to submit while T027-T033
try to improve it. It is presented as a proof of concept: what we got, and what a deeper model would need.

## Done when
- 3D ranking CSVs written with `scripts/write_ranking_csv.py` from sam's equal-weight scores (method `geomean`,
  placenta = `edge` alone). Source: the shared `results/sam/global_score/scores.parquet` and `results/sam/submission/geomean/`.
  Check first that they are the "edge alone" version (T004 decision), or rerun `scripts/global_score.py`.
- FIB-SEM picks for all 169 images from `$RESULTS_DIR/max/combiner/fibsem/fibsem_picks.csv` (depth-2 combiner, v1 copies).
  The picks are written as a frozen model plus script, so the same command runs on the hidden set.
- `notes/max_poc.md`, one page: the method, the numbers on held-out copies (notes/max_T013_review.md), the known blind
  spots, and what deepening needs (new features T027/T029, copies v2 T031, depth 3 T033, exam damages).
- Copied to `$RESULTS_DIR/max/submission/backup/` (never in git).

## Notes
- No key and no GT here. The key run is done once, in T033, on all variants.
- `write_ranking_csv.py` refuses to write unless every prediction file is covered exactly once.
- The CSV layout (per ROI or per dataset) is still not confirmed by the organisers: write both layouts.
