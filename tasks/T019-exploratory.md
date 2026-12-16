---
id: T019
title: "Exploratory: learn what a vesicle looks like from its own tomogram"
owner: max
status: todo
branch: max/T019-exploratory
depends: [T002]
---

## Goal
Use the population of objects in one tomogram (25 to 214 vesicles) to learn what a vesicle looks like there, and
flag the objects unlike the others. Review flags split into "wrong" and "hard to see". Old id C11.

## Done when
- Per object, a distance to the tomogram's typical vesicle; per prediction, the share of atypical objects.
- Evaluated like any other feature with `evaluate.py`.

## Notes
- Only once a valid submission exists (T002).
