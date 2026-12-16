---
id: T011
title: "FIB-SEM loader and rules: layer order, class appearance"
owner: max
status: todo
branch: max/T011-fibsem-rules
depends: [T007]
---

## Goal
Load one FIB-SEM image with its 4 candidate labels, and check each label against what a lamella image must look like:
allowed neighbours between classes (GIS at the front of the lamella, cracks inside it, vacuum outside) and a
consistent appearance for each class. Old id C8.

## Done when
- A loader for one FIB-SEM image and its 4 labels, with the proofread slot from `key.csv` kept apart from the features.
- Per label: rule violations (count and map) and per-class appearance scores, as features.
- How often each rule is broken by proofread vs model labels, on the 169 images.

## Notes
- Files sit one folder deeper than `data.csv` says; `paths.fibsem_path()` handles it.
- Do not use Zenodo record 21804785.
