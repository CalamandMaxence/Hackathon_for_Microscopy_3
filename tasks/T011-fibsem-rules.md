---
id: T011
title: "FIB-SEM loader and rules: layer order, class appearance, boundaries on edges"
owner: max
status: doing
branch: max/T011-fibsem-rules
depends: [T007]
---

## Goal
Score each FIB-SEM label on its own, from the image and that label only, with checks that follow from what a lamella
image must look like. Each check gives a count (a feature for T013) and a map (an error map for the review).
No agreement: a label is never compared with the other three labels of its image. Old id C8.

## Done when
- A loader in `src/hack/features/fibsem.py`: `load_fibsem(image_id)` returns the image (float, normalised per image,
  since 8-bit and 16-bit images are mixed), its pixel size in nm (TIFF JSON), and the 4 labels by slot. The key
  (`key.csv`) is read by a separate function and never enters a feature.
- The checks below as functions `check(label, image, pixel_nm) -> (count, map)`, sizes in nm, not pixels.
- `scripts/fibsem_features.py` writes `results/<user>/fibsem/features.parquet`: one row per (image_id, slot), the
  check counts plus the T009 per-class structure features (`class_structure_features`). No key column in it.
- `notebooks/max/06_fibsem_rules`: each check shown on images by eye, then the damage test, then the key check last.

## The checks
Label only (what the layout must be):
1. Forbidden neighbours: boundary length between each pair of classes. Decide the forbidden pairs from the physics
   (cracks lie inside the lamella, vacuum where material was milled away, GIS on the front edge of the lamella) and
   confirm by eye on about 10 images. Do not derive them from the proofread labels.
2. Cracks inside the lamella: crack pixels not enclosed by lamella. The FIB-SEM paper reclassifies cracks outside the
   lamella-GIS-crack object as vacuum (notes/sam.md, section 5).
3. One lamella-GIS-crack object: pieces of (GIS or lamella or crack) outside the largest one.
4. Layer order across the band: the lamella is a horizontal band across a vertical trench, vacuum above and below
   (first-look notebook, 26 nm images). Check the order of classes along each column. Confirm the orientation by
   eye first; the 54 nm images are zoomed-out overviews and may not follow it.

With the image (does the label follow the image):
5. Class appearance: per image, the intensity and local texture of each class under this label. Score = how well
   the label separates the classes (between-class over within-class spread); map = pixels whose value fits another
   class better.
6. Boundaries on edges: sam's edge score (`notebooks/sam/05_placenta_texture_contrast`, section 8), in 2D and per
   class pair: gradient on the boundary over gradient on the boundary moved a few pixels. sam's earlier raw edge
   strength was at chance on FIB-SEM; the moved-boundary version is untested here.

## How to check, in this order
1. By eye: each map over the image, on images from every pixel size and bit depth.
2. Damage test, no key needed: take any label, apply a known damage (move the GIS-lamella boundary by 2-5 px, add a
   crack blob in vacuum, delete a small crack, add speckles) and check that the matching check fires and grows with
   the damage.
3. Key last: how often each check fires on proofread vs on each model, per model and not pooled, with images
   grouped by look-alike group. A check that only fires on one model recognises that model, not a bad label.

## Notes
- The four labels differ on about 0.5% of pixels, mostly 1-2 px lines on class boundaries and crack blobs. Checks
  must be local and precise to the pixel; means over the whole image will drown the difference.
- Files sit one folder deeper than `data.csv` says; `paths.fibsem_path()` handles it.
- Do not use Zenodo record 21804785. Do not match slots across repeat exposures of a lamella. Do not use the slot-A
  bias (proofread in A 59 times of 169).
- T013 then combines these with the structure features. Its plan still names an agreement baseline, which is now
  dropped: update T013 when it starts.
