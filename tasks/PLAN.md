# Plan: tasks and dependencies

Built from the plan agreed with sam on 2026-12-16 (https://claude.ai/artifact/FU2qa72zpyLswieqmocZNN) and
`notebooks/max/candidate_tasks.md` (old ids C1-C11 in brackets). Task files: max = odd ids, sam = even ids.
The even ids below are proposals; sam creates and claims his own files. Run `/board` for the live state.

Every task has the same shape: a feature turns one image and one prediction into a number,
`scripts/compute_features.py` puts it in `features.parquet`, `scripts/evaluate.py` checks it on the ground-truth
volumes, and the features that rank well are combined into one score and written with `scripts/write_ranking_csv.py`.

## Tasks

| id | task | owner | size | depends | status |
|---|---|---|---|---|---|
| T001 | First look at the data, one notebook per dataset | max | M | - | done |
| T003 | Design space, object-level tests, ranking CSV writer, 3D handoff | max | M | T001 | done |
| T005 | Drop subject 1.26, save the organiser answers | max | S | - | done |
| T007 | Skeleton: `load_roi`, `compute_features.py`, `evaluate.py` [C1] | max | M | T003 | done, PR #2 in review |
| T002 | Consensus baseline as a script, first valid submission [C2] | sam | S | T007 | proposed |
| T004 | Placenta image features: background and tissue texture, boundary on an edge [C6] | sam | M | T007 | proposed |
| T006 | Cryo-ET membrane contrast in a thin shell around each ring [C6] | sam | M | T007 | proposed |
| T008 | Vesicle shell model: fit per object, membrane along the shell [C4] | sam | M | T007 | proposed |
| T010 | Combine the kept 3D features into one score [C10, 3D part] | sam | M | T002, two of T004/T006/T008/T009 | proposed |
| T009 | Structure features: components, fragments, holes, foreground fraction [C7] | max | S | T007 | todo |
| T011 | FIB-SEM loader and rules: layer order, class appearance [C8] | max | M | T007 | todo |
| T013 | FIB-SEM picker with group-wise and model-held-out validation [C9] | max | M | T009, T011 | todo |
| T015 | Stress test: realistic damage of the ground truth [C3] | max | M | T007, T009 | todo |
| T017 | Missed vesicles: search the image with the shell model, for the write-up [C5] | max | L | T008 | todo |
| T019 | Exploratory: learn what a vesicle looks like from its tomogram [C11] | max | M | T002 | todo, only once a submission exists |
| T021 | Freeze: figures, video, Drive document, README (both) | max | M | T010, T013 | todo |

Size: S = up to 2 h, M = half a day, L = more.

## Dependency graph

```mermaid
flowchart LR
    T001[T001 first look] --> T003[T003 design space]
    T005[T005 drop 1.26]
    T003 --> T007[T007 skeleton]

    T007 --> T002[T002 consensus baseline<br/>first submission]
    T007 --> T004[T004 placenta texture, edges]
    T007 --> T006[T006 cryo-ET membrane contrast]
    T007 --> T008[T008 shell model]
    T007 --> T009[T009 structure features]
    T007 --> T011[T011 FIB-SEM loader, rules]

    T009 --> T013[T013 FIB-SEM picker]
    T011 --> T013
    T009 --> T015[T015 stress test]
    T008 --> T017[T017 missed vesicles]
    T002 --> T019[T019 exploratory]

    T002 --> T010[T010 combine 3D]
    T004 --> T010
    T006 --> T010
    T008 --> T010
    T009 --> T010

    T010 --> T021[T021 freeze: figures, video, doc]
    T013 --> T021

    classDef done fill:#d9d9d9,stroke:#555,color:#111
    classDef review fill:#ffffff,stroke:#111,stroke-width:3px,color:#111
    classDef max fill:#111111,stroke:#111,color:#fff
    classDef sam fill:#ff4a1c,stroke:#ff4a1c,color:#fff
    class T001,T003,T005 done
    class T007 review
    class T009,T011,T013,T015,T017,T019,T021 max
    class T002,T004,T006,T008,T010 sam
```

Grey: done. Thick outline: in review. Black: max. Orange: sam.
T010 needs T002 and at least two of its other inputs, not all of them.

## Order of work

1. **Safety net**: T007 (merged) and T002 (consensus script). Write the ranking CSVs once; from then on there is
   always something to hand in.
2. **Features**: T004, T006, T008 (sam) and T009, T011 (max). Each feature is kept only if it beats the baseline
   in `evaluate.py`; keep a short log of what was kept and why.
3. **Combine**: T010 for 3D, T013 for FIB-SEM. T015 checks whether the kept features survive realistic damage.
4. **Freeze**, last 4 hours: T021. No new methods, bug fixes only. T017 and T019 only if time is left.

## Still open

- Rename `src/hack/area_a` and `area_b` to `fibsem` and `volume3d` (ROADMAP), and set the area owners: needs both.
- Ask the organisers: how a ranking is scored, the CSV layout (per ROI or per dataset), the FIB-SEM format,
  and whether the hidden FIB-SEM set uses the same three models.
