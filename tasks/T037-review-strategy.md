---
id: T037
title: "Review strategy: what an expert should look at first"
owner: max
status: doing
branch: max/T037-review-strategy
depends: [T011, T013, T035]
---

## Goal
The fourth expected output with no task until now (notes/max_T013_review.md, task B): one ranked list per dataset of
what an expert should check first, and a short rule in plain English that says why.

## Done when
- `review_<dataset>.csv` for the three datasets in `$RESULTS_DIR/max/review/`: rank, volume, prediction, reason, region
  and its size.
- Two levels, without agreement between predictions:
  1. Which image or volume first: those whose best score is low (even the best prediction looks poor), then those
     whose best two scores are nearly tied (89 of 169 FIB-SEM images within 0.01). This compares scores, not labels.
  2. Which region inside it: regions from the error maps on the picked prediction (FIB-SEM: T011
     `fibsem/review.parquet`, ranked by area per check; 3D: T035).
- A check on copies: damaged regions come out near the top of the list (share of damaged copies in the first 10%).
- The rule written in plain English for the write-up.

## Notes
- FIB-SEM can start now (scores and the review list exist); 3D waits for T035.
- Appearance gives 72% of FIB-SEM review regions, many caused by the image rather than the label (T011): read the list
  per check, or with appearance last.
- Agree with sam that "best two nearly tied" is not agreement (it reads scores computed one label at a time).
