"""Backup submission (T025): one command that writes the four deliverables the organisers asked for.

1. `1_assessment/`  a quality score for every prediction, without ground truth (GT), by each method;
2. `2_ranking/`     the predictions of each tomogram or ROI ranked best first, by each method (cryo-ET and
                    placenta in the organisers' CSV layout, both layouts; FIB-SEM: the four slots of each image and
                    the pick);
3. `3_quality/`     every quality feature of every prediction, warnings, and maps of likely wrong regions with a
                    list of those regions;
4. `4_review/`      the order in which an expert should look at volumes or images, with the reason, and the regions
                    to look at first in each.
Plus `models/` (the frozen combiners used, copied once), `manifest.json`, `README.md` and `POC.md`.

Two methods per dataset are always computed, side by side (strengths and limits in notes/max_poc.md):
| dataset  | default    | other      |
|----------|------------|------------|
| cryo-ET  | geomean    | combiner   |
| placenta | geomean    | combiner   |
| FIB-SEM  | combiner   | equal_rank |
`geomean` is T010's equal-weight geometric mean (placenta: the edge score alone); `combiner` is T013's frozen depth-2
model trained on damaged copies of our own predictions; `equal_rank` is the mean percentile of the FIB-SEM features.

Every score depends on one image and one prediction only. Nothing here reads `key.csv` or a ground-truth volume.

The features are computed with the same code that made the combiners' training copies (`make_copies.py` adapters for
3D, `fibsem_features.py` for FIB-SEM). The slow stages (features, maps) are cached in the output folder and skipped
when their output covers the same volumes; `--redo` recomputes them.

Usage:
    uv run python scripts/deliverables.py --jobs 16                        # everything, ~18 min
    uv run python scripts/deliverables.py --dataset placenta --limit 2 --out SCRATCH   # quick check
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import tifffile
from joblib import Parallel, delayed
from scipy import ndimage as ndi

sys.path.insert(0, str(Path(__file__).resolve().parent))  # the sibling scripts below (proof-of-concept shortcut)
import combine_scores  # noqa: E402
import fibsem_errormaps  # noqa: E402
import fibsem_features as fibsem_feature_script  # noqa: E402
import global_score  # noqa: E402
import make_copies  # noqa: E402
import write_ranking_csv  # noqa: E402

from hack.common import combine, paths  # noqa: E402
from hack.common.roi import list_rois, load_roi  # noqa: E402
from hack.features import fibsem as F  # noqa: E402
from hack.features import placenta_image  # noqa: E402
from hack.features.structure import components, holes  # noqa: E402

DATASETS = ["cryoet", "placenta", "fibsem"]
METHODS = {"cryoet": ["geomean", "combiner"], "placenta": ["geomean", "combiner"], "fibsem": ["combiner", "equal_rank"]}
DEFAULT = {d: m[0] for d, m in METHODS.items()}
VOXEL = {"cryoet": (1.584, "nm"), "placenta": (0.81, "um")}  # organiser answers, docs/ORGANISER_ANSWERS.md
SMALL_3D = {"cryoet": 500, "placenta": 1000}  # fragment size in voxels at full resolution, as scripts/fragment_map.py
MIN_NM2 = 20_000.0  # FIB-SEM: smallest region listed, as scripts/fibsem_errormaps.py
MODEL_FILES = ["model.joblib", "model.json", "equal_rank.joblib"]
KEYS = ["dataset", "volume", "pred_id"]
REPO = Path(__file__).resolve().parents[1]


# ---------- 1. features (one row per prediction) ----------

def _features_3d(dataset: str, volume: str) -> pd.DataFrame:
    """Feature rows of every prediction of one ROI, as the "original" rows of make_copies.py."""
    df, _ = make_copies.run_unit(make_copies.ADAPTERS[dataset](), volume, 0, 0, 0, 0)
    df = df[[c for c in df.columns if c in KEYS or c not in make_copies.IDS]]
    extra = []  # byte-identical files were scored once; each still gets its row
    for grp in load_roi(dataset, volume).duplicates():
        first = df[df["pred_id"] == str(grp[0])]
        extra += [first.assign(pred_id=str(pid)) for pid in grp[1:]]
    return pd.concat([df] + extra, ignore_index=True).astype({"pred_id": int})


def _features_fibsem(image_id: str) -> pd.DataFrame:
    return pd.DataFrame(fibsem_feature_script.run(image_id))


def units_of(dataset: str) -> list[str]:
    return F.image_ids() if dataset == "fibsem" else list_rois(dataset)


def stage_features(dataset: str, units: list[str], out: Path, jobs: int, redo: bool) -> pd.DataFrame:
    target = out / "3_quality" / f"{dataset}_metrics.parquet"
    if target.exists() and not redo:
        cached = pd.read_parquet(target)
        if set(cached["volume"]) == set(units):
            print(f"{dataset}: features cached ({len(cached)} predictions)")
            return cached
    t = time.time()
    if dataset == "fibsem":
        parts = Parallel(n_jobs=jobs, verbose=2)(delayed(_features_fibsem)(u) for u in units)
    else:
        parts = Parallel(n_jobs=jobs, verbose=2)(delayed(_features_3d)(dataset, u) for u in units)
    df = pd.concat(parts, ignore_index=True)
    ctx = sorted(c for c in df.columns if c.startswith("ctx_"))
    df = df[KEYS + [c for c in df.columns if c not in KEYS and c not in ctx] + ctx]
    df = df.sort_values(["volume", "pred_id"], ignore_index=True)
    if dataset == "placenta":  # T004: tissue no more textured than its background; a warning, not in the score
        df["warn_texture"] = ~(df["ctx_texture_ratio"] > placenta_image.TEXTURE_WARNING)
    df.to_parquet(target, index=False)
    df.to_csv(target.with_suffix(".csv"), index=False, float_format="%.5g")
    print(f"{dataset}: features of {len(df)} predictions in {len(units)} units, {time.time() - t:.0f} s -> {target}")
    return df


# ---------- 2. scores (deliverable 1) ----------

def freeze_models(dataset: str, src_root: Path, out: Path) -> tuple[Path, dict[str, str]]:
    """Copy the frozen combiner of `dataset` into the output once; later runs score with that copy."""
    dst, src = out / "models" / dataset, src_root / dataset
    if not all((dst / f).exists() for f in MODEL_FILES):
        dst.mkdir(parents=True, exist_ok=True)
        for f in MODEL_FILES:
            shutil.copy2(src / f, dst / f)
        print(f"{dataset}: froze the models of {src} into {dst}")
    hashes = {f: _sha(dst / f) for f in MODEL_FILES}
    if src.exists() and any(_sha(src / f) != h for f, h in hashes.items() if (src / f).exists()):
        print(f"note: {src} has changed since it was frozen; the frozen copy in {dst} is used")
    return dst, hashes


def stage_scores(dataset: str, feats: pd.DataFrame, model_dir: Path, out: Path) -> pd.DataFrame:
    model = combine.load(model_dir / "model")
    eq = joblib.load(model_dir / "equal_rank.joblib")
    missing = [c for c in model.columns if c not in feats]
    if missing:
        print(f"warning: {dataset}: {len(missing)} model columns missing, scored as NaN: {missing[:5]}")
    s_eq = eq.score(feats)
    values = {
        "geomean": lambda: global_score.geometric_mean(feats[global_score.FEATURES[dataset]]).to_numpy(),
        # exact ties of the shallow model are broken by the equal-rank score, as in combine_scores.py
        "combiner": lambda: (model.score(feats) + combine_scores.TIE_EPS * s_eq) / (1 + combine_scores.TIE_EPS),
        "equal_rank": lambda: s_eq,
    }
    scores = pd.concat([feats[KEYS].assign(method=m, score=values[m]()) for m in METHODS[dataset]], ignore_index=True)
    scores["rank"] = combine_scores.ranks(scores).astype(int)
    target = out / "1_assessment" / f"{dataset}_scores.parquet"
    target.parent.mkdir(parents=True, exist_ok=True)
    scores.to_parquet(target, index=False)
    scores.to_csv(target.with_suffix(".csv"), index=False, float_format="%.6g")
    return scores


# ---------- 3. rankings (deliverable 2) ----------

def stage_rankings(dataset: str, scores: pd.DataFrame, units: list[str], limited: bool, out: Path) -> None:
    base = out / "2_ranking"
    if dataset == "fibsem":
        for m in METHODS[dataset]:
            s = scores[scores["method"] == m].sort_values(["volume", "rank"])
            s = s.rename(columns={"volume": "image_id", "pred_id": "slot"})
            (base / m).mkdir(parents=True, exist_ok=True)
            s[["image_id", "slot", "rank", "score"]].to_csv(base / m / "fibsem_ranking.csv", index=False,
                                                           float_format="%.6g")
            s.loc[s["rank"] == 1, ["image_id", "slot", "score"]].to_csv(base / m / "fibsem_picks.csv", index=False,
                                                                        float_format="%.6g")
        return
    files = write_ranking_csv.list_predictions(dataset)
    if limited:  # a quick run covers some ROIs only; the check stays strict inside them
        files = files[files["volume"].isin(units)]
    for m in METHODS[dataset]:
        ranked = write_ranking_csv.rank_dataset(files, scores, dataset, m)
        (base / m / dataset).mkdir(parents=True, exist_ok=True)
        ranked[["file"]].to_csv(base / m / f"{dataset}_ranking.csv", index=False)
        for vol, g in ranked.groupby("volume", sort=True):
            g[["file"]].to_csv(base / m / dataset / f"{vol}_ranking.csv", index=False)


# ---------- 4. maps and regions (deliverable 3) ----------

def _sha(path: Path) -> str:
    return hashlib.sha1(path.read_bytes()).hexdigest()[:12]


def stage_maps_fibsem(units: list[str], out: Path, jobs: int, redo: bool) -> pd.DataFrame:
    """Error maps of all labels (T011 checks counted per pixel) and their suspect regions."""
    target = out / "3_quality" / "fibsem_regions.parquet"
    maps = out / "3_quality" / "maps" / "fibsem"
    if target.exists() and not redo:
        cached = pd.read_parquet(target)
        if set(cached["image_id"]) == set(units) and len(list(maps.glob("*.tif"))) == 4 * len(units):
            print(f"fibsem: maps cached ({len(units) * 4})")
            return cached
    maps.mkdir(parents=True, exist_ok=True)
    t = time.time()
    parts = Parallel(n_jobs=jobs, verbose=2)(delayed(fibsem_errormaps.run)(i, MIN_NM2, maps) for i in units)
    df = pd.concat([p for ps in parts for p in ps], ignore_index=True)
    df = df.sort_values(["image_id", "slot", "area_nm2"], ascending=[True, True, False])
    df["region_rank"] = df.groupby(["image_id", "slot"]).cumcount() + 1
    df = df[["image_id", "slot", "region_rank", "check", "area_nm2", "row", "col", "top", "left", "bottom", "right"]]
    df.to_parquet(target, index=False)
    df.to_csv(target.with_suffix(".csv"), index=False, float_format="%.1f")
    print(f"fibsem: {4 * len(units)} maps, {len(df)} regions, {time.time() - t:.0f} s -> {maps}")
    return df


def small_fragment_map(mask: np.ndarray, small: int) -> np.ndarray:
    """`hack.features.structure.fragment_map`, but only holes smaller than `small` are flagged (1).

    A large enclosed space is more often anatomy (a placenta blood space) than an error, so it is left out; the
    fragments are scored as in `fragment_map` (`1 - size / small`)."""
    mask = np.asarray(mask, dtype=bool)
    fg = components(mask)
    value = np.where(fg.sizes < small, 1.0 - fg.sizes / small, 0.0).astype(np.float32)
    value[0] = 0.0
    out = value[fg.labels]
    del fg
    h = holes(mask)
    flag = h.sizes < small
    flag[0] = False
    out[flag[h.labels]] = 1.0
    return out


def _map_3d(dataset: str, volume: str, pid: int, maps: Path) -> pd.DataFrame:
    """Map of the small fragments and small holes of one prediction, and its regions."""
    target = maps / f"{volume}_pred_{pid}.tif"
    cache = target.with_suffix(".regions.csv")
    if target.exists() and cache.exists():
        return pd.read_csv(cache)
    emap = small_fragment_map(load_roi(dataset, volume).prediction(pid), SMALL_3D[dataset])
    tifffile.imwrite(target, emap, compression="zlib")
    lab, n = ndi.label(emap > 0)
    cols = ["volume", "pred_id", "voxels", "max_value", "z", "y", "x", "z0", "y0", "x0", "z1", "y1", "x1"]
    if n == 0:
        df = pd.DataFrame(columns=cols)
    else:
        idx = np.arange(1, n + 1)
        size = np.bincount(lab.ravel(), minlength=n + 1)[1:]
        centre = np.array(ndi.center_of_mass(np.ones(lab.shape, np.uint8), lab, idx)).reshape(n, 3)
        boxes = ndi.find_objects(lab)
        df = pd.DataFrame({"volume": volume, "pred_id": pid, "voxels": size,
                           "max_value": ndi.maximum(emap, lab, idx),
                           "z": centre[:, 0], "y": centre[:, 1], "x": centre[:, 2],
                           "z0": [b[0].start for b in boxes], "y0": [b[1].start for b in boxes],
                           "x0": [b[2].start for b in boxes], "z1": [b[0].stop for b in boxes],
                           "y1": [b[1].stop for b in boxes], "x1": [b[2].stop for b in boxes]})[cols]
        df = df.sort_values("voxels", ascending=False, ignore_index=True)
    df.to_csv(cache, index=False, float_format="%.1f")
    return df


def stage_maps_3d(dataset: str, scores: pd.DataFrame, out: Path, jobs: int, redo: bool) -> pd.DataFrame:
    """Maps for the prediction ranked first in each ROI by the default method: the one a reviewer would open."""
    maps = out / "3_quality" / "maps" / dataset
    if redo and maps.exists():
        shutil.rmtree(maps)
    maps.mkdir(parents=True, exist_ok=True)
    top = scores[(scores["method"] == DEFAULT[dataset]) & (scores["rank"] == 1)]
    keep = {f"{v}_pred_{p}" for v, p in zip(top["volume"], top["pred_id"])}
    for f in maps.iterdir():  # maps of a prediction that is no longer first
        if f.name.split(".")[0] not in keep:
            f.unlink()
    t = time.time()
    parts = Parallel(n_jobs=jobs, verbose=2)(
        delayed(_map_3d)(dataset, v, int(p), maps) for v, p in zip(top["volume"], top["pred_id"]))
    df = pd.concat(parts, ignore_index=True)
    size, unit = VOXEL[dataset]
    df[f"volume_{unit}3"] = df["voxels"] * size**3
    df["region_rank"] = df.groupby("volume").cumcount() + 1
    target = out / "3_quality" / f"{dataset}_regions.csv"
    df.to_csv(target, index=False, float_format="%.6g")
    print(f"{dataset}: {len(top)} maps, {len(df)} regions, {time.time() - t:.0f} s -> {maps}")
    return df


# ---------- 5. review order (deliverable 4) ----------

def stage_review(dataset: str, scores: pd.DataFrame, feats: pd.DataFrame, regions: pd.DataFrame | None,
                 out: Path) -> pd.DataFrame:
    """Which volume or image first, then which regions in it. See the rule in README.md."""
    m, alt = METHODS[dataset]
    s = scores[scores["method"] == m].sort_values(["volume", "rank"])
    best = s.groupby("volume")["score"].first()
    second = s[s["rank"] == 2].set_index("volume")["score"].reindex(best.index)
    pick = s[s["rank"] == 1].set_index("volume")["pred_id"]
    alt_pick = scores[(scores["method"] == alt) & (scores["rank"] == 1)].set_index("volume")["pred_id"]
    r = pd.DataFrame({"picked": pick, f"pick_by_{alt}": alt_pick.reindex(pick.index), "best_score": best,
                      "gap_to_second": best - second})
    r["low_best"] = best.rank(pct=True, ascending=False)  # 1 = the lowest best score of the dataset
    r["near_tie"] = r["gap_to_second"].rank(pct=True, ascending=False)  # 1 = the smallest gap
    r["methods_disagree"] = r["picked"] != r[f"pick_by_{alt}"]
    r["priority"] = (r["low_best"] + r["near_tie"] + r["methods_disagree"].astype(float)) / 3
    reasons = []
    for _, row in r.iterrows():
        why = (["even the best prediction scores low"] * (row["low_best"] >= 2 / 3)
               + ["best two nearly tied"] * (row["near_tie"] >= 2 / 3)
               + [f"{alt} picks another prediction"] * bool(row["methods_disagree"]))
        reasons.append("; ".join(why) or "no signal in the top third")
    r["reason"] = reasons
    if dataset == "placenta":
        warn = feats.set_index(["volume", "pred_id"])["warn_texture"]
        r["texture_warning_on_pick"] = [bool(warn.get((v, p), False)) for v, p in zip(r.index, r["picked"])]
    r = r.sort_values("priority", ascending=False).rename_axis("volume").reset_index()
    r.insert(0, "review_rank", np.arange(1, len(r) + 1))
    (out / "4_review").mkdir(parents=True, exist_ok=True)

    if regions is not None and len(regions):
        if dataset == "fibsem":
            g = regions.merge(r[["volume", "picked", "review_rank"]],
                              left_on=["image_id", "slot"], right_on=["volume", "picked"])
            # appearance often reacts to the image rather than the label (T011), so it comes after the other checks
            g = g.assign(appearance_last=g["check"] == "appearance").sort_values(
                ["review_rank", "appearance_last", "area_nm2"], ascending=[True, True, False])
            g = g.drop(columns=["volume", "picked", "appearance_last", "region_rank"])
        else:
            g = regions.merge(r[["volume", "review_rank"]], on="volume").sort_values(
                ["review_rank", "voxels"], ascending=[True, False]).drop(columns="region_rank")
        g.insert(0, "region_rank", g.groupby("review_rank").cumcount() + 1)
        g.insert(0, "review_rank", g.pop("review_rank"))
        r["n_regions"] = r["review_rank"].map(g.groupby("review_rank").size()).fillna(0).astype(int)
        g.to_csv(out / "4_review" / f"regions_{dataset}.csv", index=False, float_format="%.6g")
    if dataset == "fibsem":
        r = r.rename(columns={"volume": "image_id"})
    r.to_csv(out / "4_review" / f"review_{dataset}.csv", index=False, float_format="%.4g")
    return r


# ---------- 6. manifest, README ----------

def _git() -> dict:
    def run(*a):
        return subprocess.run(["git", *a], cwd=REPO, capture_output=True, text=True).stdout.strip()
    return {"commit": run("rev-parse", "--short", "HEAD"), "branch": run("branch", "--show-current"),
            "uncommitted_changes": bool(run("status", "--porcelain"))}


README = """# Segmentation quality without ground truth: backup submission (proof of concept)

Made by `scripts/deliverables.py` (T025) at {when}, from commit {commit} on branch `{branch}`{dirty}.
Data: `{data}`. No ground truth and no FIB-SEM key were read to make anything in this folder.
What each method does, what it is good at and where it fails: `POC.md`.

## Contents, by deliverable
| deliverable | where |
|---|---|
| 1. Automated quality assessment without GT | `1_assessment/<dataset>_scores.csv`: one score per prediction and method, higher is better, with its rank in its volume (1 = best) |
| 2. Ranking of all predictions per tomogram or ROI | `2_ranking/<method>/<dataset>_ranking.csv` (one file, ROIs one after the other, best first) and `2_ranking/<method>/<dataset>/<ROI>_ranking.csv` (one file per ROI), single column `file`. FIB-SEM: `2_ranking/<method>/fibsem_ranking.csv` (the four slots of each image) and `fibsem_picks.csv` |
| 3. Quality metrics and maps of likely wrong regions | `3_quality/<dataset>_metrics.csv`: every feature of every prediction (higher is better; `ctx_` columns describe the image, they are not quality). Maps in `3_quality/maps/<dataset>/<volume>_pred_<id>.tif` (float32, same shape as the prediction, 0 = confident), with region lists `3_quality/<dataset>_regions.csv` |
| 4. Strategy for prioritising expert review | `4_review/review_<dataset>.csv` (which volume or image first, and why) and `4_review/regions_<dataset>.csv` (where to look in it). Rule below |

## Methods (both are always written; the default is used for the review list and the 3D maps)
| dataset | predictions | default | other |
|---|---|---|---|
{methods}

## Review rule
For each volume or image, three signals, each read from scores computed one prediction at a time (no two masks are
ever compared):
1. **Even the best prediction scores low**: percentile of its best score within the dataset, lowest first.
2. **The best two nearly tie**: percentile of the gap between the first and second score, smallest first. The
   score cannot choose there.
3. **The two methods pick different predictions.**

Priority = mean of the three (each 0 to 1); `reason` names those in the top third. Inside a volume, look first at the
largest flagged regions of the picked prediction. FIB-SEM: the regions of checks 1-4 and 6 come first and those of the
appearance check (5) after, because appearance often reacts to the image rather than to the label.

## Maps
- FIB-SEM: all labels. Each pixel counts the T011 checks that flag it (layer order, cracks outside the lamella,
  stray pieces, forbidden neighbours, class appearance, edge offset).
- Cryo-ET and placenta: only the prediction ranked first in each ROI by the default method, and only **small
  fragments and small holes**, below {small}: fragment voxels get `1 - size / small`, hole voxels 1. Larger
  enclosed spaces are left out, since in placenta they are mostly blood spaces. These maps cannot show a boundary
  in the wrong place or a missed object. Full 3D maps are in progress (T035).

## Rerun
    uv run python scripts/deliverables.py --out "{out}"
Slow stages are cached here; add `--redo` to recompute them. The combiners used are the frozen copies in `models/`.
"""


def write_readme(out: Path, manifest: dict) -> None:
    names = {"cryoet": "cryo-ET", "placenta": "placenta", "fibsem": "FIB-SEM"}
    rows = [f"| {names[d]} | {v['n_predictions']} in {v['n_volumes']} {'images' if d == 'fibsem' else 'ROIs'} | "
            f"`{METHODS[d][0]}` | `{METHODS[d][1]}` |" for d, v in manifest["datasets"].items()]
    g = manifest["git"]
    (out / "README.md").write_text(README.format(
        when=manifest["finished"], commit=g["commit"], branch=g["branch"],
        dirty=" (with uncommitted changes)" if g["uncommitted_changes"] else "", data=paths.DATA_DIR,
        methods="\n".join(rows), small="small (cryo-ET 500, placenta 1000 voxels)", out=out), encoding="utf-8")


# ---------- main ----------

def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dataset", choices=DATASETS, action="append", help="default: all three")
    ap.add_argument("--out", type=Path, help="output folder (default $RESULTS_DIR/<user>/submission/backup)")
    ap.add_argument("--models", type=Path, help="where the frozen combiners are (default $RESULTS_DIR/<user>/combiner)")
    ap.add_argument("--jobs", type=int, default=12, help="volumes or images in parallel")
    ap.add_argument("--limit", type=int, help="first N volumes or images per dataset, for a quick check")
    ap.add_argument("--redo", action="store_true", help="recompute cached features and maps")
    ap.add_argument("--no-3d-maps", action="store_true", help="skip the cryo-ET and placenta maps")
    args = ap.parse_args()
    out = args.out or paths.results("submission", "backup")
    for sub in ("1_assessment", "2_ranking", "3_quality", "4_review"):
        (out / sub).mkdir(parents=True, exist_ok=True)
    models = args.models or paths.results("combiner")

    mfile = out / "manifest.json"
    manifest = json.loads(mfile.read_text()) if mfile.exists() else {"datasets": {}}
    for dataset in args.dataset or DATASETS:
        t0, times = time.time(), {}
        units = units_of(dataset)[: args.limit]
        feats = stage_features(dataset, units, out, args.jobs, args.redo)
        times["features"] = time.time() - t0
        model_dir, hashes = freeze_models(dataset, models, out)
        scores = stage_scores(dataset, feats, model_dir, out)
        stage_rankings(dataset, scores, units, args.limit is not None, out)
        t1 = time.time()
        if dataset == "fibsem":
            regions = stage_maps_fibsem(units, out, args.jobs, args.redo)
        elif not args.no_3d_maps:
            regions = stage_maps_3d(dataset, scores, out, min(args.jobs, 8), args.redo)
        else:
            regions = None
        times["maps"] = time.time() - t1
        review = stage_review(dataset, scores, feats, regions, out)
        times["total"] = time.time() - t0
        manifest["datasets"][dataset] = {
            "n_volumes": len(units), "n_predictions": len(feats), "limited": args.limit is not None,
            "methods": METHODS[dataset], "default": DEFAULT[dataset], "model_files_sha1": hashes,
            "picks_differ_between_methods": int(review["methods_disagree"].sum()),
            "seconds": {k: round(v) for k, v in times.items()}}
        print(f"{dataset}: done in {times['total']:.0f} s; the two methods pick differently in "
              f"{int(review['methods_disagree'].sum())} of {len(review)}")

    manifest |= {"finished": time.strftime("%Y-%m-%d %H:%M"), "git": _git(), "data_dir": str(paths.DATA_DIR)}
    mfile.write_text(json.dumps(manifest, indent=1))
    poc = REPO / "notes" / "max_poc.md"
    if poc.exists():
        shutil.copy2(poc, out / "POC.md")
    write_readme(out, manifest)
    print(f"-> {out}")


if __name__ == "__main__":
    main()
