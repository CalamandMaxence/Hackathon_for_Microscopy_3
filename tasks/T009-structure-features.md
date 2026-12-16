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

## Results (2026-12-16)
Code: `src/hack/features/structure.py` (`structure_features`, `class_structure_features` for multi-class 2D labels,
`fragment_map`), used by `scripts/compute_features.py`; `scripts/fragment_map.py` writes the error map
(`results/max/errormaps/fragments/<volume>_pred_<id>.tif` and a PNG). Each mask is labelled once for the
foreground and once for the background: about 0.5 s per cryo-ET prediction and 3 s per placenta prediction.
Fragment threshold: 500 voxels (cryo-ET), 1000 (placenta), 50 pixels (FIB-SEM test below).

Mean Spearman rho over the ground-truth volumes (`scripts/evaluate.py`), agreement for reference:

| feature | cryo-ET Dice | cryo-ET obj F1 | placenta Dice | placenta bg Dice |
|---|---|---|---|---|
| agreement (baseline) | 0.82 | 0.62 | 0.63 | 0.77 |
| n_objects | 0.39 | 0.26 | 0.20 | 0.01 |
| n_holes | 0.34 | 0.12 | -0.36 | 0.15 |
| frag_share | 0.33 | 0.01 | -0.02 | 0.11 |
| hole_voxel_share | 0.32 | 0.11 | 0.19 | 0.35 |
| fg_fraction | 0.15 | -0.01 | 0.74 | 0.13 |
| largest_share | -0.27 | -0.20 | 0.05 | 0.04 |

No structure feature comes near agreement; none picks the best prediction in more than 1 of 5 volumes.

Where they help, and where they only show how the predictions were made:
- The fragment and hole counts mostly tell the model families apart. In every cryo-ET volume two predictions
  (e.g. 008: 376 and 106; 030: 325 and 24) have 400-1100 fragments and 700-1500 holes (pores in the vesicle
  walls), the others about 120 and 0. They are not the worst: 030/325 is the best by object F1. Within a
  family the counts carry little. Useful as a flag ("speckled output, check it"), not as a ranker.
- Cryo-ET vesicles are hollow rings, and a small whole vesicle falls under 500 voxels, so `n_fragments`
  also counts real small vesicles (visible in the error map of 008/293). Do not read every fragment as an error.
- `n_objects` (more vesicles found) is the best structure feature on cryo-ET Dice (0.71 on 020, 0.62 on 030),
  but it is "more is better" again, and merged or spurious objects count too.
- Placenta: the tissue is one piece in every prediction (`largest_share` above 0.997), so fragments are noise.
  The duplicate pairs 35=73 (WL011) and 17=30 (WL019) carry about 410 000 holes, a porous family with low
  background Dice. `fg_fraction` (0.74 on Dice) is the bigger-is-better trap; it drops to 0.13 on background Dice.
- FIB-SEM (676 labels, 38 s, classes 1-4): labels are clean (median one component per class, no holes) and the
  counts pick the proofread slot at 30-31%, near the 25% chance. The best single rule is "least vacuum"
  (`c4_fg_fraction` lowest: 47%), then "least GIS" (40%): the models seem to over-predict those classes. That is
  a property of these three models, not of a good label; T013 must test it with one model held out.
