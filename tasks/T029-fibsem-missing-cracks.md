---
id: T029
title: "FIB-SEM missing cracks: thin dark lines in the lamella with no crack label"
owner: max
status: doing
branch: max/T029-fibsem-missing-cracks
depends: [T011]
---

## Goal
Close the FIB-SEM blind spot found in T013: deleted cracks are never caught (0.51 on held-out copies, even when seen).
No current check notices a missing crack. A crack is a thin dark line inside the lamella, so it can be found in the
image alone and compared with the label.

## Done when
- An image-only crack detector inside the main lamella-GIS-crack object (`fibsem_checks._main_object`): black top-hat
  or ridge filter at the crack width in nm (pixel size from the TIFF), thresholded per image.
- Feature `unlabelled_crack_share` (negated: higher is better) in `fibsem_features.py`: detected crack pixels that the
  label calls lamella, over the lamella area. Optionally `labelled_crack_support`: share of labelled crack pixels the
  detector also finds.
- A per-pixel map in the CheckResult style, so `scripts/fibsem_errormaps.py` and the review list pick it up.
- Damage test, pass rule fixed before the run: the feature drops in at least 80% of `cracks_deleted` and
  `crack_as_vacuum` copies, and stays put (median move under 0.25 IQR) under the image nuisances. Results written here.

## Notes
- The FIB-SEM paper reports small cracks as the weakest class (IoU just over 0.6) and lipid droplets labelled as holes:
  look at detections by eye on images from every pixel size (19.5 to 54 nm) and bit depth.
- T011 noted that deleted cracks raise `dark_lamella` in 60% of labels: start from that signal.
- Never read `key.csv`.
