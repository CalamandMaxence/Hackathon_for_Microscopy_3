---
id: T031
title: "Copies v2: new features, placenta frag_share as context, no blur tell, exam damages (stress test)"
owner: max
status: doing
branch: max/T031-copies-v2
depends: [T015, T027, T029]
---

## Goal
Regenerate the training copies (T015) with what T013 showed was missing, and add a stress test of "exam" damages that
are never used in training. A damage put in training is learned as that damage, and depth 3 (T033) makes this more
likely, so only damages the model never saw can tell whether it learned quality.

## Done when
- `scripts/make_copies.py`:
  - new features from T027 (cryo-ET) and T029 (FIB-SEM) in the adapters' `features()`;
  - `STRUCT_CTX` per dataset: placenta `frag_share` becomes context (it rises when a mask grows, T013 review);
  - the 7 FIB-SEM image context columns (`ctx_snr` ... `ctx_saturated`) present (they come from the current code);
  - part of the damaged copies also get an image nuisance, so a blurred image no longer means "original" (the blur
    tell: blurred copies scored 0.23 above their originals).
- `src/hack/common/damage.py`: `EXAM_KINDS[dataset]`, used only by a separate `--exam` run that writes
  `$RESULTS_DIR/max/training/<dataset>_exam.parquet` (same layout, `copy_kind = exam`). Planned exam damages:
  - `class_dropped` (lead): FIB-SEM one whole class merged into its neighbour (all cracks to lamella, the GIS to
    lamella, vacuum windows to background); 3D all objects in a region removed;
  - boundary jitter (a rough, noisy boundary with the same area);
  - cryo-ET filled ring (a vesicle labelled as a solid disk);
  The list is written here before any fit, and not changed after seeing a result.
- Tables rebuilt for all three datasets, and `scripts/copy_reactions.py` rerun. It shows the new features react to
  `merge_vesicles`, `remove_vesicle` and `cracks_deleted`.

## Notes
- Placenta needs neither T027 nor T029: run it first.
- This PC has 40 threads and sam shares it: at most 24 for max's runs in total. Expected times: placenta about 15 min
  (12 jobs), FIB-SEM about 40 min (16 jobs), cryo-ET about 1.5 h (12 jobs).
- A resume must use the same counts (shard `config.json`); new features mean new shards, so write v2 shards to
  `training/<dataset>_shards_v2/` and keep v1 tables for T033's comparison.
- `damage.py` is in common/: tell sam before changing it.
