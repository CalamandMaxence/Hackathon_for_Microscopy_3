---
id: T033
title: "Combiner depth 3 and the comparison of all variants, then the key once"
owner: max
status: doing
branch: max/T033-depth3
depends: [T013, T031]
---

## Goal
Find out whether a deeper combiner (depth 3) and the v2 copies help, judged only on held-out copies and exam damages,
and choose the submitted variant by a rule written down before any key or GT run. Then run the key and GT once on
every variant and report them all as proof-of-concept tryouts.

## Done when
- `scripts/combine_scores.py fit` takes `--param name=value` (any `HistGradientBoostingClassifier` setting) and writes
  to `$RESULTS_DIR/max/combiner/<dataset>_<variant>/` (variant names: `d2_v1` = today's model, `d3_v1`, `d2_v2`, `d3_v2`).
- Fit time measured per dataset and depth.
- One table per dataset: original above its broken copies on held-out groups, leave-one-damage-out (seen and unseen),
  exam damages (T031, `combine_checks.pair_accuracy`), the near-tie rate, and equal ranks as the baseline.
- **Before the key or GT:** the selection rule and the chosen variant per dataset written here and committed. Proposed
  rule: highest mean over exam damages; ties go to the simpler model (equal ranks < d2 < d3).
- Then, once: `key.csv` for FIB-SEM (pick accuracy with its spread over look-alike groups, against chance 25%,
  agreement 28-36%, equal ranks, and sam's 82% as a reference only) and `scripts/evaluate.py` for 3D, on all variants.
  Nothing is tuned after it.

## Notes
- Depth 2 on v1 copies is the backup (T025). Depth 3 on v1 can start now; v2 waits for T031.
- More depth means more capacity to learn our damage functions: watch the gap between seen and unseen damages.
- `combine.py` keeps its interface (sam uses it in T010); only `combine_scores.py` gets the new option.
