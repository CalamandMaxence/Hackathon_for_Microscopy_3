# Plan: tasks and dependencies

Built from the plan agreed with sam on 2026-12-16 (https://claude.ai/artifact/FU2qa72zpyLswieqmocZNN) and
`notebooks/max/candidate_tasks.md` (old ids C1-C11 in brackets). Task files: max = odd ids, sam = even ids.
The even ids below are proposals; sam creates and claims his own files. Run `/board` for the live state.

Every task has the same shape: a feature turns one image and one prediction into a number, without the ground truth
(GT) and without the other predictions (the organisers do not want the predictions combined, so no agreement or
consensus). The features are combined into one score per dataset and written with `scripts/write_ranking_csv.py`.

**How a feature is judged (changed 2026-12-16).** Not by beating a baseline in `scripts/evaluate.py`: tuning on the
7 GT volumes fits the method to how their predictions were damaged. A feature is kept when
1. there is a reason for it in the image (what a correct label must look like),
2. it passes the damage test: its score drops when a known damage is added to a prediction (any ROI, no GT needed),
3. it behaves sensibly on the ROIs without GT: it is not just a measure of size, and it is stable across ROIs.

`evaluate.py` is a last check, run once before the freeze, to catch a score that runs backwards. Nothing is tuned
after it. Weights for combining features never come from the GT.

## Tasks

| id | task | owner | size | depends | status |
|---|---|---|---|---|---|
| T001 | First look at the data, one notebook per dataset | max | M | - | done |
| T003 | Design space, object-level tests, ranking CSV writer, 3D handoff | max | M | T001 | done |
| T005 | Drop subject 1.26, save the organiser answers | max | S | - | done |
| T007 | Skeleton: `load_roi`, `compute_features.py`, `evaluate.py` [C1] | max | M | T003 | done |
| T002 | Consensus baseline as a script, first valid submission [C2] | sam | S | T007 | dropped: no agreement (organisers) |
| T004 | Placenta image features: background and tissue texture, boundary on an edge [C6] | sam | M | T007 | done: edge is the placenta score, texture a warning |
| T006 | Cryo-ET membrane contrast in a thin shell around each ring [C6] | sam | M | T007 | done: `precision` |
| T008 | Vesicle shell model: fit per object, membrane along the shell [C4] | sam | M | T007 | dropped after the first version, reasons in its task file; `completeness`, `thickness`, `vesicle_recall` are merged and stay in T010 |
| T010 | Combine the kept 3D features into one score [C10, 3D part] | sam | M | T004, T006, T008 (T009 optional) | doing: equal-weight geometric mean merged for cryo-ET and placenta, see below |
| T009 | Structure features: components, fragments, holes, foreground fraction [C7] | max | S | T007 | done: flags, not a ranking |
| T011 | FIB-SEM loader and rules: layer order, class appearance [C8] | max | M | T007 | doing |
| T013 | FIB-SEM picker with group-wise and model-held-out validation [C9] | max | M | T009, T011 | todo |
| T015 | Stress test: realistic damage of the ground truth [C3] | max | M | T007, T009 | todo |
| T017 | Missed vesicles: search the image with the shell model, for the write-up [C5] | max | L | T008 | dropped: outside the main scope; the ring search in `notebooks/sam/07` stays in use as `vesicle_recall` |
| T019 | Exploratory: learn what a vesicle looks like from its tomogram [C11] | max | M | T010 | todo, only once a submission exists |
| T021 | Freeze: figures, video, Drive document, README (both) | max | M | T010, T013 | todo |

Size: S = up to 2 h, M = half a day, L = more.

**T010, where it stands (2026-12-16).** `scripts/global_score.py` scores all 576 predictions (47 cryo-ET, 20 placenta
volumes), method `geomean`.
- Cryo-ET: precision, completeness, thickness, vesicle recall. Damage test passed: lost vesicles, cut arcs, thinning
  and added voxels each lower the feature meant to catch them.
- Placenta: the edge score alone. It passes all six damages of the damage test. Texture goes up when a mask is too large,
  so it is only a warning now, outside the score.
- Left: decide on a common scale for the four cryo-ET features (step 3 below; it would make the score depend on the other
  predictions); look at WL006 and WL007 by eye; write the ranking CSVs.

## Dependency graph

```mermaid
flowchart LR
    T001[T001 first look] --> T003[T003 design space]
    T005[T005 drop 1.26]
    T003 --> T007[T007 skeleton]

    T007 --> T004[T004 placenta edge score]
    T007 --> T006[T006 cryo-ET membrane contrast]
    T007 --> T008[T008 vesicle shell model, first version only]
    T007 --> T009[T009 structure flags]
    T007 --> T011[T011 FIB-SEM loader, rules]

    T009 --> T013[T013 FIB-SEM picker]
    T011 --> T013
    T009 --> T015[T015 stress test]
    T008 --> T017[T017 missed vesicles]
    T010 --> T019[T019 exploratory]

    T004 --> T010[T010 combine 3D]
    T006 --> T010
    T008 --> T010
    T009 -.->|flags, not in the score yet| T010
    T008 -.->|fitted circles| T006

    T010 --> T021[T021 freeze: figures, video, doc]
    T013 --> T021

    classDef done fill:#d9d9d9,stroke:#555,color:#111
    classDef review fill:#ffffff,stroke:#111,stroke-width:3px,color:#111
    classDef dropped fill:#ffffff,stroke:#999,stroke-dasharray:5 5,color:#777
    classDef max fill:#111111,stroke:#111,color:#fff
    classDef sam fill:#ff4a1c,stroke:#ff4a1c,color:#fff
    class T001,T003,T005,T007,T004,T006,T009 done
    class T011 review
    class T013,T015,T019,T021 max
    class T010 sam
    class T008,T017 dropped
```

Grey: done. Thick outline: max, in progress. Black: max, to do. Orange: sam, not finished.
Dashed outline: dropped.
Solid arrow: needed. Dotted arrow: partial link, not a blocker.
- T008 is dropped, but its first version is merged and T010 uses it, so T010 is not blocked.
- T017 is dropped: outside the main scope.
- T009 gives T010 flags (a possible penalty or tie-break), not a term of the score.
- T006 reads its contrast scale along the circles fitted in T008.

T002 (consensus) is dropped: the organisers do not want the predictions combined.

## Order of work

1. **Safety net**: T010's `geomean` scores, written once with `write_ranking_csv.py`; from then on there is always
   something to hand in.
2. **Features**: T011 (max) for FIB-SEM; for 3D, the image features in T010 and the T009 structure flags. Each
   feature is judged as described at the top (image reason, damage test, ROIs without GT), not by `evaluate.py`;
   keep a short log of what was kept and why.
3. **Combine**: T010 for 3D, T013 for FIB-SEM. Weights never come from the GT. Equal weights are not equal influence:
   put the features on the same scale within a volume first (for example ranks). The T009 flags (speckled or
   porous) act as a penalty or tie-break, not as a weighted term. T015 checks whether the scores survive realistic
   damage.
4. **Freeze**, last 4 hours: T021. One run of `evaluate.py` as the last check, then no new methods, bug fixes only.
   T019 only if time is left.

## Still open

- Rename `src/hack/area_a` and `area_b` to `fibsem` and `volume3d` (ROADMAP), and set the area owners: needs both.
- Ask the organisers: how a ranking is scored, the CSV layout (per ROI or per dataset), the FIB-SEM format,
  and whether the hidden FIB-SEM set uses the same three models.
