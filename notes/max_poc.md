# Proof of concept: segmentation quality without ground truth (backup submission, T025)

Made with `scripts/deliverables.py`. One command writes all four deliverables for the three datasets (see the
README of the output folder). Every score is computed from **one image and one prediction**. The other
predictions, the ground truth (GT) and the FIB-SEM key are never read. Two methods are given for each dataset,
side by side. This page says what each one does, what it is good at, and where it fails. All the numbers below come
from copies of our own predictions that we damaged on purpose. None comes from the GT or the key.

## The methods
**Features.** These are measurements of a prediction against its image, each oriented so that higher is better:
- Cryo-ET: dark membrane on the vesicle wall (precision), wall completeness and thickness, and recall of the
  rings found in the image.
- Placenta: the image edge under the mask boundary.
- FIB-SEM: 66 checks on layer order, cracks outside the lamella, stray pieces, the look of each class, and the
  offset between label edges and image edges.
- Both 3D datasets also get counts of fragments and holes.

**`geomean`** (cryo-ET, placenta; default there). Geometric mean of the image features, all weighted equally.
For placenta it is the edge score alone.
- Good: nothing is fitted, so it cannot learn our damage functions. Any feature that is very low pulls the score
  down. Placenta `edge` passed all six damage tests (it fell in 86-100% of the damaged copies), and each cryo-ET
  damage lowered the feature meant to catch it.
- Limits: two cryo-ET settings (the thickness rule and the ring cutoff) were chosen after looking at the GT
  tomograms (T010), so it is not entirely free of GT. Equal weights do not give equal influence. The edge score is
  close to 1 even for good masks in blurry volumes such as WL011. It misses a boundary moved out by 2 voxels.
  WL006 and WL007 still need to be checked by eye.

**`combiner`** (all three datasets; default for FIB-SEM). A small gradient-boosted model (trees of depth 2) that
learns to tell our predictions apart from copies we damaged on purpose. The damages are on the label (holes, blobs,
grown or shrunk classes, deleted cracks), on alignment (shift, rotation), or a label taken from another image.
Copies where only the image changed count as good. A better feature value can never lower the score (monotone
constraint).
- Good: it ranks an original above its own damaged copies far more often than equal weighting does, when the image
  group is held out: FIB-SEM 0.98 vs 0.86, cryo-ET 0.96 vs 0.66, placenta 0.94 vs 0.67. One frozen model per
  dataset scores one prediction at a time.
- Limits: it partly **learns our damages rather than quality**. A kind of damage left out of training is caught
  much less often:
  - all label damages left out: FIB-SEM 0.90 -> 0.63, cryo-ET 0.82 -> 0.67;
  - FIB-SEM background in the lamella: 0.91 -> 0.50 (chance).

  Errors nothing catches, even when trained on: deleted FIB-SEM cracks (0.51), merged or removed cryo-ET vesicles
  (0.52). Other faults:
  - blurred FIB-SEM copies score higher than their originals (a trace of how the copies were made);
  - a placenta mask that is too large is caught only 0.53 of the time when unseen, because fragment share rises
    when tissue is added;
  - the scores take few distinct values: in 89 of 169 FIB-SEM images the best two slots are within 0.01.

**`equal_rank`** (FIB-SEM). The mean percentile of each feature among our predictions, with no learning. It is
the baseline for the combiner (0.86 on the same test). The FIB-SEM features are mostly penalties that are 0, so it
ties often. It does not fit any damage, so it is the safer choice if the hidden images differ from ours.

**The two methods often disagree.** They pick the same prediction in 12 of 47 cryo-ET ROIs, 13 of 20 placenta
ROIs and 126 of 169 FIB-SEM images. Without GT we cannot say which one is right. Disagreement is one of the
signals in the review order.

## Deliverables and their limits
- **Ranking**: both methods, in both CSV layouts. The organisers have not confirmed which layout they want.
- **Maps**: FIB-SEM maps cover every label: each pixel counts the checks that flag it. 72% of the flagged regions
  come from the appearance check (T011), often because of the image, so they are listed last. The 3D maps show
  only small fragments and small holes, and only for the top prediction of each ROI; they cannot show a misplaced
  boundary or a missed vesicle.
- **Review order**: volumes or images come first when even their best prediction scores low, when the best two
  nearly tie, or when the two methods pick different predictions. Within one, the largest flagged regions come
  first. It is a simple rule, not tested on damaged copies yet.

## What a deeper version needs (tasks in progress)
| need | task |
|---|---|
| features that see merged or removed vesicles | T027 |
| features that see missing FIB-SEM cracks | T029 |
| copies v2: these features, no blur trace, fragment share as context for placenta, plus a separate set of "exam" damages never used in training | T031 |
| depth-3 combiner, and every variant compared on the exam damages; the choice rule is written down before the key or GT is used, once | T033 |
| 3D maps of boundary and object errors | T035 |
| a review strategy tested on damaged copies | T037 |
