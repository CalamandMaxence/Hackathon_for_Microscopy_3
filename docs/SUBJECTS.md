# The two candidate subjects: facts checked against the Zenodo files

**Decision (2026-12-15): we will most likely do 1.8.** 1.26 stays here as the fallback.

## 1.8 Segmentation quality without ground truth (~14 GB)  [chosen]
FIB-SEM tables (checked 2026-12-15): `key.csv` has `image_id,A,B,C,D` with each slot set to `proofread` or `model_1..3`.
`data.csv` has `image_id,image,label_A..label_D`. `labels.csv` is long format: `image_id,slot,image,label` (676 rows).
Paths in them are relative, e.g. `data/hackathon/batch_01/adaptive_polish/sem-A/img_0001.tif`, and the label is in `sem-A_labels/`.
169 images in 7 batches (6 of 25, batch_07 has 19), all `adaptive_polish`. Each slot points to its own image file (`sem-A/` to `sem-D/`).
The proofread slot is A 59, B 35, C 34, D 41 times (the slot-A bias noted below).

| dataset | files | GT | notes |
|---|---|---|---|
| CryoET synaptic vesicles (Zenodo 24830753) | 47 `image/CryoET###.tiff` (26–140 MB), 376 `segmentations/CryoET###_pred_#.tif` (≤8/tomo) | 5 `sample_groundtruth/*_gt.tiff` | 3D |
| Placenta sCT (24831145) | 20 `image/WL###.tif` (537 MB each), 200 `segmentations/WL###_pred_###.tif` (≤10/vol) | 2 (WL011, WL019) | 3D, heavy: one volume at a time |
| Cryo-FIB SEM lamella (24786597) | 169 images 1536×1024, 4 labels (A–D) each, `data.csv`/`labels.csv` | **`key.csv`**: which slot is `proofread` vs `model_1..3` | 2D, **the only scored part**; hidden test set = 169 more |

Rule (Zenodo page): the FIB-SEM images come from public Zenodo record 21804785; **using it to identify the proofread labels is not allowed**.
FIB-SEM classes: 0 background, 1 GIS (protective platinum layer), 2 lamella, 3 cracks and holes, 4 vacuum. Pixel size 54 nm.

Deliverables: a quality score per prediction, a ranking per volume, error maps, and a review-prioritisation strategy.
Baseline ideas: agreement between predictions (consensus Dice/IoU, STAPLE-like), image–label consistency
(edge alignment, intensity contrast inside vs outside), shape priors (vesicles are spheres of known size),
a learned "is this the proofread one" classifier on FIB-SEM, and uncertainty maps from voxel-wise disagreement.

## 1.26 SARS-CoV-2 attachment fingerprinting (~1.25 GB, tabular)
- `tables/tracks_all.parquet` (98,838 tracks) and `tables/segments_all.parquet` (231k DC-MSS segments:
  `class_final` ∈ immobile/confined/free/directed, `D`, `conf_radius`, `mss_slope`, `duration_s`, …).
- `wells/<well>_<virus>/spots/<movie_id>.parquet` holds x,y,time per localisation (26.7 M points).
  There are **no raw image movies**.
- The zip includes `code/hackathon_utils.py`, a starter notebook and a DATA_DICTIONARY.
- Conditions: Calu-3 × {Wuhan, Omicron BA.1, NL63 active, NL63 inactive}, and LLC × {Wuhan, NL63 act/inact}.
  Note: the data has **LLC, not Vero E6**, and **no Omicron on LLC** (ask the organisers).
- Traps: frame intervals of 20/24/33/50 ms (so use physical units), `qc_pass`, `analysis` All vs Land,
  and censored dwell times at track ends. Built-in controls: replicates D1/D2, and NL63 active vs inactive.
- There is no ground truth, so the work is judged on robustness and a convincing biological story.

## Natural 2-person split
- 1.26: **A** = fingerprint module (per-segment/track/well descriptors, transition rates, dwell times with censoring) ·
  **B** = comparison layer (statistics vs well-to-well spread, clustering or embedding, robustness sweeps, figures).
- 1.8: **A** = FIB-SEM (scored, fast iteration, 2D) · **B** = 3D cryoET + placenta (I/O-heavy, agreement and shape metrics).
  Share the generic `score()` contract so the methods can move between the two sides.

## First findings (00_* notebooks, 2026-12-14)
**1.8**
- FIB-SEM labels use classes 0–4 (class 3, cracks, is rare) and the slots differ only subtly (mean IoU between labels ≈ 0.97). Using "most agreement
  with the other 3" to pick the proofread label scores **27.8%, barely above the 25% chance level**, so consensus alone is not enough here.
  The proofread label sits in slot A in 59/169 images (a slot bias). Don't exploit it, since the test set will likely be shuffled.
- CryoET: 8 preds for every tomogram, all binary (semantic, not instances). Volumes are (25–135, 512, 512) float32.
  Agreement with the other predictions ranks the predictions much like Dice vs GT does (see the Spearman values below), so consensus is a strong baseline.
- Placenta: 512³ float32 volumes with binary preds. Several preds show
  **blocky patch/tiling artefacts**, a visible error signature that could become a cheap error-map feature.
- Pred ids run 1–376 with every id unique, so they do **not** identify the model.
- CryoET labels are **hollow rings (membrane shells)**, not filled spheres. Most predictions contain thousands of connected blobs
  against a few hundred vesicles (fragments), which is a quality signal that needs no ground truth.
- **Duplicate predictions:** placenta WL010 (009=152, 081=087), WL011 (035=073) and WL019 (017=030) contain identical
  predictions. Duplicates inflate each other's consensus score, so deduplicate before computing agreement. CryoET has none.
- Agreement vs Dice-to-GT Spearman over all 5 CryoET GT tomograms: 0.90, 0.69, 0.62, 0.95, 0.93. Placenta: WL011 0.84, WL019 0.59.
- Placenta GT calls 85% of WL011 tissue while every prediction says 50–77%, and the GT itself has rectangular holes, so it may be a corrected prediction.
- FIB-SEM per model vs proofread: pixel accuracy above 0.99 for all three; the hard class is cracks/holes (IoU 0.44–0.62).

**1.26**
- Failed-QC movies have `frame_interval_s = 1.0`, a placeholder, so always filter on `qc_pass`.
- Calu-3 replicates **D1 and D2 disagree strongly** on immobile fraction per well (e.g. Omicron D1 ≈ 0.3–0.47 vs D2 ≈ 0.67–0.78),
  which is a batch effect that any condition comparison has to beat. LLC is about 85–92% immobile across all conditions.
- **Movies within one well differ a lot**: immobile fraction per movie goes from 8% to 63% inside Calu3_D1_W7. Treat movie and well as
  the units of comparison, not pooled tracks.
- **Frame interval lines up with immobile fraction**: in Calu-3, the 20 ms movies sit near 0.8 immobile and the 24 ms movies spread from 0.1 to 0.8.
  Since Δt also tracks experiment day, separate a DC-MSS sampling effect from a day effect (e.g. subsample 20 ms → 40 ms).
- Consecutive segments can share a state after reclassification (non-zero diagonal in the transition matrix), so merge them
  before computing dwell times and rates.
- D of free segments on LLC has a long low tail (down to 1e-5 µm²/s), so look at how classification and D interact.
