# The two candidate subjects: facts checked against the Zenodo files

**Decision (2026-12-15): we will most likely do 1.8.** 1.26 stays here as the fallback.

## 1.8 Segmentation quality without ground truth (~14 GB)  [chosen]
FIB-SEM tables (checked 2026-12-15): `key.csv` has `image_id,A,B,C,D` with each slot set to `proofread` or `model_1..3`.
`data.csv` has `image_id,image,label_A..label_D`. `labels.csv` is long format: `image_id,slot,image,label` (676 rows).
Paths in them are relative, e.g. `data/hackathon/batch_01/adaptive_polish/sem-A/img_0001.tif`, and the label is in `sem-A_labels/`.
The zip adds a folder level (files sit in `s1_fibsem/data/data/hackathon/`), so resolve CSV paths with `paths.fibsem_path(rel)`.
169 images in 7 batches (6 of 25, batch_07 has 19), all `adaptive_polish`. Each slot points to its own image file (`sem-A/` to `sem-D/`),
but the four copies are byte-identical for all 169 images: only the labels differ.
The proofread slot is A 59, B 35, C 34, D 41 times (the slot-A bias noted below).

| dataset | files | GT | notes |
|---|---|---|---|
| CryoET synaptic vesicles (Zenodo 24830753) | 47 `image/CryoET###.tiff` (26–140 MB), 376 `segmentations/CryoET###_pred_#.tif` (≤8/tomo) | 5 `sample_groundtruth/*_gt.tiff` | 3D |
| Placenta sCT (24831145) | 20 `image/WL###.tif` (537 MB each), 200 `segmentations/WL###_pred_###.tif` (≤10/vol) | 2 (WL011, WL019) | 3D, heavy: one volume at a time |
| Cryo-FIB SEM lamella (24786597) | 169 images 1536×1024, 4 labels (A–D) each, `data.csv`/`labels.csv` | **`key.csv`**: which slot is `proofread` vs `model_1..3` | 2D, **the only scored part**; hidden test set = 169 more |

Rule (Zenodo page): the FIB-SEM images come from public Zenodo record 21804785; **using it to identify the proofread labels is not allowed**.
FIB-SEM classes: 0 background, 1 GIS (protective platinum layer), 2 lamella, 3 cracks and holes, 4 vacuum.
Pixel size varies (JSON in the TIFF ImageDescription): 26 nm for 129 images, 27 nm for 20, 32.6 nm for 8, 54 nm for 11, 19.5 nm for 1.
28 images are 16-bit and 141 are 8-bit; 16-bit images occur in every batch (1 to 7 per batch). All 26 nm images are 8-bit.

Deliverables: a quality score per prediction, a ranking per volume, error maps, and a review-prioritisation strategy.
Baseline ideas: agreement between predictions (consensus Dice/IoU, STAPLE-like), image–label consistency
(edge alignment, intensity contrast inside vs outside), shape priors (vesicle labels are open rings about 29 px wide, see below),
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

## First-look notebooks (notebooks/max/0*_first_look, 2026-12-15)
These supersede the 1.8 findings above where they disagree. Numbers differ from the 2026-12-14 ones mainly because of
definitions (agreement measure, deduplication, subsampling); each notebook states the one it uses.

**All three datasets**
- No TIFF stores a voxel size for the 3D data (resolution 1/1, no unit). Everything is in voxels; ask the organisers.
- The 3D predictions look like synthetic corruptions of the GT, not independent model outputs: many are strict subsets
  or supersets of the GT, with recognisable damage types. This is a guess, but it holds in every GT volume we checked.

**FIB-SEM**
- The four labels disagree on 0.50% of pixels in the median image (max 10.2%), mostly 1-2 px lines on class boundaries and crack blobs.
- Consensus depends on the definition: "slot closest to the pixel-wise majority" finds proofread 36.1% of the time
  (chance 25%); the 27.8% above used another agreement measure. Proofread is not the most central label: mean % of pixels
  differing from the other three is model_1 0.539, proofread 0.548, model_2 0.654, model_3 0.892.
- Cracks/holes IoU vs proofread: model_1 0.81, model_2 0.73, model_3 0.78 (not 0.44-0.62). Crack labels barely overlap
  between slots (median 7% of the union is called crack by all four).
- Small fragments (< 50 px) per label: model_1 1.9, proofread 2.0, model_2 3.8, model_3 5.9. Rules out model_2/3, not model_1.
- 131 of 169 images fall into 36 look-alike groups (repeat exposures of the same lamellae), 33 of them spanning several batches.
  Hold-out by batch does not hold out a lamella: cross-validate by group.
- Slots of look-alike frames can be matched to the same source without the key (10 of 10 pairs). If the hidden test set has
  new exposures of the same lamellae, this is close to a shortcut: **ask the organisers before relying on it**.

**CryoET**
- Labels are open rings without caps (missing wedge), not hollow spheres: about 29 px wide, 16 slices tall, 4-5 voxels thick.
- Every GT tomogram has the same recipe: 4 strict subsets of the GT, 2 strict supersets, 2 speckled (> 1000 components, mostly < 10 voxels).
- In all 5 GT tomograms, the 4 most-agreeing predictions are exactly the 4 with Dice > 0.85. Within each group (Dice spread 0.02-0.05)
  agreement does not rank reliably.
- CryoET024: the majority vote of the 8 reaches Dice 0.952 vs 0.878 for the best single prediction. Foreground fraction vs Dice
  is weak (Spearman -0.07 to 0.33).
- Some vesicle-like rings may be unlabelled in the GT (unsure).

**Placenta**
- In WL011 and WL019, 6 of 10 predictions add no tissue outside the GT. The duplicate pairs are the noisy-blob masks.
- Tissue fraction ranks predictions well: Spearman vs Dice 0.95 (WL011), 0.75 (WL019). Mean agreement gives 0.67 in both
  (deduplicated, every 4th slice), not 0.84 / 0.59.
- A low-threshold vote (tissue if at least 2 of the 9 unique predictions say so) gives Dice 0.989 / 0.996 vs GT; the majority vote 0.927 / 0.942.
- Tissue Dice is a weak target (a noise-blob prediction gets 0.89); background-class Dice separates good from bad better.
- Texture inside a prediction's background tracks quality without GT (Spearman -0.83 / -0.55); tissue is about 2.7x more textured.
- The GT has errors (smooth regions labelled tissue, tile-like bars in WL011). WL011 is blurry and atypical; WL006/WL007 look
  very different, WL016 is mostly empty, so methods checked on the 2 GT volumes may not transfer.
- Reading label 1 as villous tissue and 0 as intervillous blood space fits the images but is unconfirmed.
