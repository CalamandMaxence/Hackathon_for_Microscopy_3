---
id: T010
title: "Combine the kept 3D features into one score, without using the ground truth"
owner: sam
status: doing
branch: sam/T010-combine-3d
depends: [T006]
---

## Goal
One quality score per prediction from several image-based features. Cryo-ET first, as a test; placenta after.
**The weights must not come from the ground truth (GT).** GT is only used at the end, to check the ranking.

## Method
**Global score = geometric mean of the features, all with the same weight** (sam's decision, 2026-12-16). Nothing is
fitted, and the score needs one image and one prediction only, so it fits `score(image, label)` in CONTRACTS.md.
Cryo-ET features: precision, completeness, thickness (notebook 06) and vesicle recall (notebook 07).

## Done when
- `src/hack/features/cryoet_wall.py` holds the features; `scripts/cryoet_features.py` computes them for all 47 tomograms.
- `scripts/global_score.py` writes `scores.parquet` (CONTRACTS.md). Neither script reads GT.
- `scripts/evaluate.py` results on the GT volumes.
- The same for placenta.

## Notes
### How the cryo-ET score was chosen, 2026-12-16
Six ways to combine the features were compared. Only `equal_log` is kept in the code, as `geomean`. The method planned
beforehand was `damage_weights`: damage predictions on purpose, and fit the weights to the known errors.

Weights learned from our own damage (840 copies, 42 tomograms without GT): precision 0.43, completeness 0.23,
thickness 0.20, vesicle recall 0.14. They are stable over tomograms, and mostly over kinds of damage.
Mean Spearman rho over the 5 GT tomograms (min in brackets), and top-1 by Dice:

| method | rho Dice | rho object F1 | top-1 Dice |
|---|---|---|---|
| `equal_log` | 0.67 (0.48) | 0.44 (-0.07) | 1/5 |
| `wall_x_recall` | 0.62 (0.45) | 0.42 (-0.14) | 2/5 |
| `est_dice` | 0.58 (0.29) | 0.37 (-0.17) | 1/5 |
| `equal_z` | 0.53 (0.38) | 0.33 (-0.10) | 2/5 |
| `damage_weights` (planned) | 0.37 (0.07) | 0.43 (0.24) | 0/5 |
| `size` | 0.15 (-0.07) | -0.01 (-0.23) | 0/5 |

- **The planned main method failed on Dice.** Equal weights beat it in 4 of 5 tomograms. Stable weights are not
  right weights: they are only as good as the damage we invented.
- It prefers small masks (mean rho with size -0.69 over all 47 tomograms), so it punishes added voxels too much.
- Likely reason, not tested: the predictions we damage are already damaged. Adding voxels to a thinned prediction can
  repair it, but the fit counts it as an error.
- **Kept: `equal_log`**, the choice that needs no fit. It was listed before the check, but falling back to it was
  decided after seeing GT results, and its lead over `wall_x_recall` is within noise (8 predictions per tomogram).
- Not free of GT influence: the thickness rule and the ring cutoff were chosen in notebooks 06 and 07 after seeing the
  GT tomograms, and our kinds of damage resemble those described there with the GT.
