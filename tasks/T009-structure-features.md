---
id: T009
title: "Structure features: components, fragments, holes, foreground fraction"
owner: max
status: doing
branch: max/T009-structure-features
depends: [T007]
---

## Goal
Cheap structure checks that work on every dataset (3D and FIB-SEM 2D): number of components, small fragments,
holes, foreground fraction. Old id C7.

## Done when
- The features live in `src/hack/features/structure.py` and work on 2D and 3D masks; `compute_features.py` uses them.
- `evaluate.py` results for each feature on the 7 ground-truth volumes, by Dice, background Dice and object F1.
- An error map of small fragments for one prediction.
- A short note of where each feature helps, and where it only reflects how the predictions were made
  (speckled predictions, "bigger is better").

## Notes
- The first versions in `compute_features.py` (`n_components`, `small_frag_share`) are close to noise on cryo-ET
  (best mean rho 0.33): count fragments per size class and holes, and label once per mask (placenta takes 35 s per ROI).
- T013 reuses these features on FIB-SEM.
