---
id: T035
title: "3D error maps: where a cryo-ET or placenta prediction is likely wrong"
owner: max
status: doing
branch: max/T035-3d-errormaps
depends: [T009, T027]
---

## Goal
One of the four expected outputs with no task until now (notes/max_T013_review.md, task A): for each cryo-ET and
placenta prediction, a map of where it is likely wrong. Same rules as everything else: no GT, no key, no agreement
between predictions.

## Done when
- `scripts/errormaps_3d.py` writes `$RESULTS_DIR/max/errormaps/<volume>_pred_<id>.tif` (CONTRACTS.md: float32, same
  shape as the prediction, 0 = confident), compressed, one volume at a time.
- Each voxel counts the checks that flag it, as `scripts/fibsem_errormaps.py` does (the units differ, so no weights):
  - cryo-ET: label off the dark wall (`precision`), unlabelled wall along fitted circles (`completeness`), oversized or
    failed-fit objects (T027), fragments (`structure.fragment_map`);
  - placenta: boundary stretches with a weak edge (`edge`, locally), fragments and holes.
- Damage test on copies: the maps light up where a copy was damaged (T015/T031 damages say where); share of damaged
  voxels flagged against the share of undamaged voxels flagged.
- A figure for the write-up; T021 lists the maps among the hand-in.

## Notes
- Volumes are 537 MB (placenta): `hack.common.io.read_tiff` memory-maps; never load two at once.
- The cryo-ET wall is clear only in averages (T006, T008): a per-voxel flag is noisier than a per-prediction score, so
  smooth or count per object.
