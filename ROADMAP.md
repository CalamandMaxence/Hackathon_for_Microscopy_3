# Roadmap

Subject: **TBD** (1.8 segmentation QA or 1.26 SARS2 fingerprinting; see docs/SUBJECTS.md)
Lead: **TBD**

## Area split
| area | folder | owner | scope |
|---|---|---|---|
| A | `src/hack/area_a/` (rename once chosen) | TBD | |
| B | `src/hack/area_b/` (rename once chosen) | TBD | |

Suggested splits:
- 1.26: A = fingerprint module (descriptors, transitions, dwell times with censoring), B = comparison layer (statistics, robustness, figures).
- 1.8: A = FIB-SEM (scored, 2D), B = CryoET + placenta (3D, agreement and shape metrics).

## Phases (hours from kickoff)
- [ ] H0-1 setup: repo, env on the remote machines, data downloaded, contracts, tasks T001-T010.
- [ ] H1-3 explore and baseline: overview notebook, naive baseline end to end.
- [ ] H3-mid iterate: each person in their area, sync every 2 h.
- [ ] mid to end-4h robustness: replicates, thresholds, held-out data, figures.
- [ ] last 4h freeze: figures, slides, README. Bug fixes only.

## Sync log
| time | decision |
|---|---|
