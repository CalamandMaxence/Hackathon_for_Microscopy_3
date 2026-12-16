# common (shared)

Shared by both people. Changes here are small, in their own commit, and announced to the other person before pushing.
- `paths.py`: DATA_DIR, dataset folders, `*_root()` finders that cope with an extra zip folder level,
  `fibsem_path()` (resolves the relative paths in the FIB-SEM CSVs), `results()`.
- `io.py`: `read_tiff` (memmap if possible), `tiff_info`, `group_predictions` (`<vol>_pred_<id>.tif`),
  `find_duplicates`, `dice`, `iou`.
- `roi.py`: `load_roi(dataset, volume)` -> lazy `ROI` (image memmap, predictions one at a time, GT or None),
  `list_rois`, `gt_rois`, `ROI.duplicates()`.
Do not add subject-specific logic here; put it in an area folder.
