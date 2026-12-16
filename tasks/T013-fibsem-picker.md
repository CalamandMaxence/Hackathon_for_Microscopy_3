---
id: T013
title: FIB-SEM picker with group-wise and model-held-out validation
owner: max
status: todo
branch: max/T013-fibsem-picker
depends: [T009, T011]
---

## Goal
Pick the proofread label of each FIB-SEM image, and score every label, from the agreement, structure (T009) and
rule (T011) features. This is the only scored part (hidden test set). Old id C9.

## Done when
- A picked slot per image and a score per label.
- Accuracy with folds grouped by lamella (36 look-alike groups), with its spread over folds, against chance (25%)
  and the agreement baseline (29-36%).
- Accuracy with one of the three models held out, as sam did (his random forest: 82%, down to 52-75%).

## Notes
- Start from sam's random-forest notes in `notes/sam.md`.
- No matching of slots across repeat exposures of a lamella.
- A regressor predicting mIoU with the proofread label would give the "score of likely accuracy" the organisers prefer.
