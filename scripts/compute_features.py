"""Per-prediction features for the 3D ranking (cryo-ET and placenta), without the ground truth.

Writes one row per prediction to `results/<user>/features/features.parquet` (or `features_subset.parquet`
when only some ROIs are run). Columns: `dataset, volume, pred_id, file, dup_of`, then one column per feature.
`dup_of` is the smallest pred_id with identical content (itself if unique).

Features never look at the ground truth; `scripts/evaluate.py` judges them against it.

Two kinds of feature:
- `MASK_FEATURES`: computed from the image and one mask, `fn(image, mask, dataset) -> float`.
- `agreement`: mean Dice with the other predictions of the ROI, duplicates counted once and never compared
  with themselves. A baseline only: the organisers do not want the predictions combined.

Each feature declares `higher_is_better` (+1 or -1). The directions are stored in the parquet metadata
(key `hack_direction`) so that evaluate.py ranks each feature the right way round. To add a feature, add
one entry to `MASK_FEATURES`.

Usage:
    uv run python scripts/compute_features.py                          # every ROI of both datasets
    uv run python scripts/compute_features.py --dataset cryoet --volume CryoET008
    uv run python scripts/compute_features.py --gt-only                # the 7 ROIs with ground truth
"""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from collections.abc import Callable
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from scipy import ndimage as ndi

from hack.common import paths
from hack.common.roi import DATASETS, gt_rois, list_rois, load_roi

CONN = np.ones((3, 3, 3), bool)  # 26-connectivity
SMALL = {"cryoet": 500, "placenta": 1000}  # components below this many voxels count as fragments


def fg_fraction(image, mask, dataset):
    # Trap (HANDOFF_3D.md section 6): bigger is better on this data by construction.
    return float(mask.mean())


def _components(mask):
    lab, n = ndi.label(mask, CONN)
    return np.bincount(lab.ravel(), minlength=n + 1)[1:]


def n_components(image, mask, dataset):
    return float(len(_components(mask)))


def small_frag_share(image, mask, dataset):
    """Share of the connected components that are small fragments."""
    sizes = _components(mask)
    return float((sizes < SMALL[dataset]).mean()) if len(sizes) else 0.0


def contrast(image, mask, dataset):
    """|mean inside - mean outside| / std of the image. Sign left out: the contrast convention differs."""
    img = np.asarray(image, dtype=np.float32)
    if mask.all() or not mask.any():
        return 0.0
    return float(abs(img[mask].mean() - img[~mask].mean()) / (img.std() + 1e-12))


# name -> (function, higher_is_better)
MASK_FEATURES: dict[str, tuple[Callable, int]] = {
    "fg_fraction": (fg_fraction, +1),
    "n_components": (n_components, -1),
    "small_frag_share": (small_frag_share, -1),
    "contrast": (contrast, +1),
}
DIRECTION = {name: d for name, (_, d) in MASK_FEATURES.items()} | {"agreement": +1}


def _packed_dice(a: np.ndarray, b: np.ndarray, na: int, nb: int) -> float:
    denom = na + nb
    return 1.0 if denom == 0 else 2 * int(np.bitwise_count(a & b).sum()) / denom


def roi_features(dataset: str, volume: str) -> list[dict]:
    roi = load_roi(dataset, volume)
    image = roi.image()
    rows, packed, counts, first_of = [], {}, {}, {}
    for pid, mask in roi.predictions():
        row = {"dataset": dataset, "volume": volume, "pred_id": pid, "file": roi.pred_paths[pid].name, "dup_of": pid}
        for name, (fn, _) in MASK_FEATURES.items():
            row[name] = fn(image, mask, dataset)
        bits = np.packbits(mask)  # 8x smaller: 10 placenta masks fit in about 170 MB
        digest = hashlib.sha1(bits.tobytes()).hexdigest()
        row["dup_of"] = first_of.setdefault(digest, pid)
        packed[pid], counts[pid] = bits, int(mask.sum())
        rows.append(row)
        del mask

    unique = sorted(set(first_of.values()))
    for row in rows:
        others = [q for q in unique if q != row["dup_of"]]
        p = row["dup_of"]
        row["agreement"] = (
            float(np.mean([_packed_dice(packed[p], packed[q], counts[p], counts[q]) for q in others]))
            if others else np.nan
        )
    return rows


def write_features(df: pd.DataFrame, out: Path) -> None:
    table = pa.Table.from_pandas(df, preserve_index=False)
    meta = dict(table.schema.metadata or {}) | {b"hack_direction": json.dumps(DIRECTION).encode()}
    pq.write_table(table.replace_schema_metadata(meta), out)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dataset", choices=sorted(DATASETS), action="append", help="default: both")
    ap.add_argument("--volume", action="append", help="only these ROIs (repeatable)")
    ap.add_argument("--gt-only", action="store_true", help="only the ROIs that have a ground truth")
    ap.add_argument("--out", type=Path, help="default: results/<user>/features/features[_subset].parquet")
    args = ap.parse_args()

    subset = bool(args.volume or args.gt_only)
    out = args.out or paths.results("features", "features_subset.parquet" if subset else "features.parquet")
    rows = []
    for dataset in args.dataset or sorted(DATASETS):
        vols = gt_rois(dataset) if args.gt_only else list_rois(dataset)
        if args.volume:
            vols = [v for v in vols if v in set(args.volume)]
        for v in vols:
            t = time.perf_counter()
            r = roi_features(dataset, v)
            rows += r
            print(f"{dataset} {v}: {len(r)} predictions, {time.perf_counter() - t:.1f} s", flush=True)
    if not rows:
        raise SystemExit("no ROI matched")
    df = pd.DataFrame(rows)
    write_features(df, out)
    print(f"{len(df)} rows, {df['volume'].nunique()} ROIs -> {out}")


if __name__ == "__main__":
    main()
