# Contracts between area A and area B

Changed only after both people agree. Each entry: name, producer, consumer, exact schema or signature.

## Subject 1.8 (chosen)
- `score(image, label) -> float`: quality of one prediction, higher is better. Same signature in 2D and 3D.
- `scores.parquet`: one row per prediction. Columns: `dataset` (fibsem|cryoet|placenta), `volume`, `pred_id`,
  `method`, `score` (float), `rank` (int, 1 = best within the volume).
- Error maps: `results/<user>/errormaps/<volume>_pred_<id>.tif`, float32, same shape as the prediction, 0 = confident.

## Subject 1.26 (fallback only)
- `features.parquet`: one row per `track_id`. Columns: `track_id`, `movie_id`, `well`, `cell_line`, `virus`, `replicate`,
  `frame_interval_s`, then descriptors in physical units (um, s, um^2/s). Only `qc_pass` movies.
- `well_fingerprint.parquet`: one row per well, same id columns, aggregated descriptors.
- Segments are merged with `hackathon_utils.merge_same_state` before dwell times and transitions.
