---
id: T027
title: "Cryo-ET object features: merged and removed vesicles"
owner: max
status: doing
branch: max/T027-cryoet-object-features
depends: [T008, T015]
---

## Goal
Close the two cryo-ET blind spots found in T013: merged vesicles and removed vesicles score like originals (0.52 on
held-out copies, even when seen in training). Each feature needs a reason in the image or a physical prior, and must
pass the damage test before it goes into the copies (T031).

## Done when
- `src/hack/features/cryoet_objects.py`, all higher-is-better, NaN where they do not apply:
  - `oversized_share` (negated): share of label voxels in objects wider than the vesicle prior (about 29 voxels,
    46 nm; Glynn 2025: 45.4 +/- 2.2 nm). A merge makes one object twice as wide.
  - `fit_fail_share` (negated): share of object-slices that fail `cryoet_wall.fit_rings` (radius or residual out of range).
  - `missed_ring_strength` (negated): strength of the strongest ring candidate (`find_candidates`) with no label on it,
    so one clearly missed vesicle counts, not only the share.
- Damage test, pass rule fixed before the run: each feature drops in at least 80% of `merge_vesicles` (for the first
  two) or `remove_vesicle` (for the third) copies, on predictions of tomograms without GT. Results written here.
- Wired into `scripts/cryoet_features.py`; T031 wires them into `make_copies.py`.

## Notes
- Reuse `cryoet_wall.normalise`, `objects`, `fit_rings`, `find_candidates`, and the ring cache in
  `$RESULTS_DIR/max/global_score/rings/` (no new ring search).
- The GT itself drops non-spherical vesicles (organiser answer), so a real but odd-shaped vesicle can look "oversized":
  check by eye on a few objects before trusting the feature.
- `n_objects` and `largest_share` stay context: they measure size, not quality.
