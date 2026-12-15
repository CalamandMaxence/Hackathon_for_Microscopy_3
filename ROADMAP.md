# Roadmap

Subject: **1.8 segmentation quality without ground truth** (likely; confirm at kickoff). Fallback: 1.26 SARS2. See docs/SUBJECTS.md.
Lead: **TBD**

## Area split
| area | folder | owner | scope |
|---|---|---|---|
| A | `src/hack/area_a/` (to rename `fibsem/`) | TBD | FIB-SEM 2D: pick the proofread label among 4 slots; the only scored part (hidden test set of 169 images) |
| B | `src/hack/area_b/` (to rename `volume3d/`) | TBD | CryoET + placenta 3D: quality score per prediction, ranking per volume, error maps |

Both areas implement the same `score()` contract (CONTRACTS.md) so methods can move between them.
Deliverables: a quality score per prediction, a ranking per volume, error maps, and a review-prioritisation strategy.

## Phases (hours from kickoff)
- [ ] H0-1 setup: repo, env on the remote machines, data downloaded, contracts, tasks T001-T010.
- [ ] H1-3 explore and baseline: overview notebook, naive baseline end to end.
- [ ] H3-mid iterate: each person in their area, sync every 2 h.
- [ ] mid to end-4h robustness: replicates, thresholds, held-out data, figures.
- [ ] last 4h freeze: figures, slides, README. Bug fixes only.

## Sync log
| time | decision |
|---|---|
