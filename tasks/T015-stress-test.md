---
id: T015
title: "Stress test: realistic damage of the ground truth"
owner: max
status: todo
branch: max/T015-stress-test
depends: [T007, T009]
---

## Goal
Check whether the features catch errors that agreement cannot: errors shared by every prediction, as real models
make them. Old id C3.

## Done when
- Damaged copies of the ground truth: one region removed from every copy, boundary shifted by 1-2 voxels everywhere,
  two vesicles merged.
- A table "which feature detects which damage", for agreement and at least one image-based feature.
