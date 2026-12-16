# T013 review for the morning session (2026-12-17, 09:00)

For max and sam, before any result is generated or reported. Written at the end of the evening session of
2026-12-16. Nothing here has been checked against the key.

## What T013 is, in one paragraph
Each prediction gets one score from its quality features. The weights are learned by a small model that tells our
own predictions (originals) apart from copies we damaged on purpose. The model is shallow (trees of depth 2), and a
better value on a quality feature can never lower the score. Once fitted, the model is frozen and scores one row at
a time, so it runs unchanged on the hidden FIB-SEM set. For FIB-SEM, the pick for an image is the slot with the
highest score.

## The rules max set, and how the code keeps them
| rule | how it is kept |
|---|---|
| No ground truth, no `key.csv` in any weight or choice | No T013 code reads them (checked by grep). `evaluate.py` has not been run for T013. |
| Key used once, at the end, only when max says so | Not run. Nothing is tuned after it. |
| Weights come from copies of our own predictions | `combine.fit` needs a `target` column, which comes from the copy kind, never from quality measured against GT. |
| Score of one prediction depends on that prediction only | `Combiner.score` reads one row. The frozen model does not change with the test set. |
| One model per dataset, FIB-SEM first | `--dataset` in `scripts/combine_scores.py`; one model folder per dataset. |
| No push | Two commits on `max/T013-combiner` (5b9b365, 6be7a97), plus the commit with this note. Not pushed. |

## Choices made without you (please check each one)
| # | choice | where | why | to discuss |
|---|---|---|---|---|
| 1 | Model settings: depth 2, at most 6 leaves, learning rate 0.05, 200 trees, at least 20 rows per leaf, L2 1.0, no early stopping | `combine.DEFAULTS` | Small and slow on purpose; picked, not tuned | Tuning them on copies is allowed (no GT), but it is still tuning to our own damage mix |
| 2 | Classes balanced | `fit` | There are many more damaged copies than originals | Without it the score leans towards "damaged" |
| 3 | Columns that are all NaN or constant in training are dropped | `combine._usable` | They cannot be split on | A feature may be absent in training but present on the hidden set: it is then ignored |
| 4 | A column missing at scoring time is treated as NaN | `combine._matrix` | So a missing feature does not crash the run | It is silent apart from a warning in the script |
| 5 | The frozen model is fitted on all copies; the checks use held-out folds | `cmd_fit` | Usual practice | The check numbers describe the fold models, not the frozen one |
| 6 | Equal-weight baseline is `EqualRank` (mean percentile of each feature among the originals), not sam's geometric mean | `combine.EqualRank` | FIB-SEM features are penalties at or below 0, so a log or geometric mean does not apply | Does sam agree it is the same spirit? |
| 7 | **Exact ties in the combiner score are broken by the equal-rank score** (weight 1e-6) | `combine_scores.py`, `TIE_EPS` | With depth-2 trees the scores take few values: in the scratch run the best two slots tied exactly in 60 of 169 images, and breaking ties by slot name gave A 31 and B 22 of those picks | Is the tie rate itself a sign that the model is too coarse? |
| 8 | Checks report `pair_acc`: the share of an original's damaged copies that score below it, ties counting half | `combine_checks.pair_accuracy` | Closest thing to picking that needs no GT | A `wrong_image` copy has no original of its own: it is compared with the median original of its volume (T015's suggestion) |
| 9 | `nuisance_drop`: the original's score minus that of an image-only copy; should be near 0 | `combine_checks.nuisance_drop` | Shows whether the score punishes changes that are not errors | |
| 10 | Permutation importance is measured on the training rows | `cmd_fit` | Cheap | It overstates; held-out importance would be fairer |
| 11 | Spectral cross-check: weights from the rank correlations between features (leading eigenvector, diagonal refitted), signs kept, pairs seen fewer than 20 times count as uncorrelated | `combine_checks.spectral_weights` | No copies, no target | Penalty features that are 0 for most labels correlate poorly, so their weights are small |
| 12 | Partial dependence curves are averaged over the originals, on a grid over all copies (1st-99th percentile), split by the most important context column that gives 3 bins | `_pdp_figure` | On originals alone most penalties are always 0, so the curves were empty | |
| 13 | For 3D, the predictions scored are the originals rows of the copies table | `cmd_score` | Their features are computed in exactly the same way | |
| 14 | Overnight: each dataset is fitted, frozen and scored as soon as its copies table from T015 is stable for 3 minutes, and refitted if the table changes | `scratchpad/overnight.sh`, logs in `$RESULTS_DIR/max/combiner/overnight_<dataset>.log` | You asked for the plan to go on overnight | Output only; nothing is reported or compared with the key |

## What looks odd so far (scratch table only: not results)
The scratch table has 60 images, label damages only, and each image as its own group. It has no look-alike groups,
image-only copies, misregistration or wrong-image copies. So these are warnings, not findings.
- **It learns our damages more than quality.** When a damage is held out of training, the share of its copies
  scored below their original drops: vacuum blob inside the lamella 0.99 -> 0.56, lamella grown into vacuum
  0.85 -> 0.50. This is the main risk in the draft, and the T015 copies are meant to reduce it.
- **Removed cracks are not caught even when seen** (0.50 seen, 0.39 unseen). Either no feature reacts to missing
  cracks, or removing cracks makes a label look cleaner. T011 noted that deleted cracks raise `dark_lamella`.
- **The score is close to a step on `crack_outside_share`:** any crack outside the lamella sends it near 0. That is
  the trace of one damage function (a crack blob put in vacuum).
- **Trained and spectral weights disagree** (rank correlation -0.21 over the quality features).
- **Many near-ties:** 105 of 169 images have their best two slots within 0.01 of each other.
- Possible leak in the folds: a `wrong_image` copy carries a label from another group. If that label's own
  original is in the training fold, the folds are not fully separate. It is small, but worth knowing.

## Questions for the morning
1. Do the T015 copies (with groups, image-only copies, wrong image) remove the leave-one-out gap? If not, do we
   fall back to equal ranks, or to fixed weights per size bin (the draft's fallback)?
2. Depth 2 gives coarse scores and many ties. Should we try depth 3, or more trees, judged on held-out copies only?
3. Is the damage mix right? Real model errors are mostly mild. Are T015's mild levels mild enough?
4. When do we run the key, and which numbers do we write down before we see it? Suggested: accuracy of the picks,
   with its spread over look-alike groups, against chance (25%), agreement (29-36%), equal ranks, and sam's 82% as
   a reference only.
5. sam: is `combine.py`'s interface (`fit`, `score`, `EqualRank`, `ctx_` prefix) fine for T010?
