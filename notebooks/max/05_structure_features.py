# ---
# jupyter:
#   jupytext:
#     formats: ipynb,py:percent
#     text_representation:
#       extension: .py
#       format_name: percent
#       format_version: '1.3'
#       jupytext_version: 1.19.8
#   kernelspec:
#     display_name: Python 3 (ipykernel)
#     language: python
#     name: python3
# ---

# %% [markdown]
# # Structure features (T009): what they measure, and why they rank poorly
#
# T009 added cheap structure checks for every prediction, computed without the ground truth
# (`src/hack/features/structure.py`): number of components, small fragments, holes, foreground fraction.
# This notebook is the way to check the results by eye instead of in a terminal.
#
# It reads what the scripts wrote; it computes nothing heavy except the error maps and the FIB-SEM check.
# Before running it:
#
#     uv run python scripts/compute_features.py --gt-only     # 90 s, the 7 volumes with ground truth
#     uv run python scripts/evaluate.py --features results/<user>/features/features_subset.parquet
#
# What it shows:
# 1. the feature table of each ground-truth volume, next to the true quality of each prediction;
# 2. that the fragment and hole counts split the predictions into two kinds (clean and speckled);
# 3. how well each feature ranks, per volume (Spearman rho against the ground truth);
# 4. error maps of fragments and holes for a speckled and a clean prediction;
# 5. the same features on FIB-SEM: which slot looks most like the proofread label.

# %%
import os
import re
from pathlib import Path

# DATA_DIR and HACK_USER from CLAUDE.local.md when the kernel was started without them (e.g. VS Code).
_local = next((p / "CLAUDE.local.md" for p in [Path.cwd(), *Path.cwd().parents] if (p / "CLAUDE.local.md").exists()), None)
if _local:
    for k, v in re.findall(r"^(DATA_DIR|HACK_USER)=(.+)$", _local.read_text(), re.M):
        os.environ.setdefault(k, v.strip())

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from IPython.display import display

from hack.common import paths
from hack.common.io import read_tiff
from hack.common.roi import load_roi
from hack.features.structure import DIRECTION, class_structure_features, fragment_map

KEYS = ["dataset", "volume", "pred_id"]
feats = pd.read_parquet(paths.results("features", "features_subset.parquet"))
truth = pd.read_parquet(paths.results("eval", "gt_metrics.parquet"))
evals = pd.read_csv(paths.results("eval", "eval_features_subset.csv"))
df = feats.merge(truth, on=KEYS)
print(f"{len(df)} predictions in {df['volume'].nunique()} ground-truth volumes; user {paths.HACK_USER}")

# %% [markdown]
# ## 1. Feature table per volume
#
# One row per prediction, sorted by its true quality (Dice with the ground truth; object F1 for cryo-ET,
# background Dice for placenta are shown too). Green = good by the ground truth. The feature columns are
# coloured within the volume, from low (white) to high (blue): if a feature ranked well, its colour would
# follow the green column down the table (or the reverse, for a feature where lower is better).
#
# How to read the columns (fragment threshold: 500 voxels in cryo-ET, 1000 in placenta):
# - `n_components`: all connected pieces of the mask. `n_objects`: those of at least the threshold
#   (vesicles in cryo-ET). `n_fragments`: those below it. `frag_voxel_share`: share of the mask in fragments.
# - `largest_share`: share of the mask in the biggest piece. `obj_size_cv`: spread of the object sizes.
# - `n_holes`: pockets of background fully enclosed by the mask. `hole_voxel_share`: their volume.
# - `fg_fraction`: share of the volume that is foreground. `agreement`: mean Dice with the other
#   predictions, the baseline to beat. `dup_of`: a prediction identical to another one points at it.

# %%
STRUCT = list(DIRECTION)
TRUTH_COLS = {"cryoet": ["dice", "obj_f1"], "placenta": ["dice", "dice_bg"]}


def volume_table(volume: str):
    g = df[df["volume"] == volume]
    t = TRUTH_COLS[g["dataset"].iloc[0]]
    cols = ["pred_id", "dup_of", *t, "agreement", *STRUCT]
    g = g[cols].sort_values("dice", ascending=False)
    fmt = {c: "{:.3f}" for c in cols if c not in {"pred_id", "dup_of"}}
    fmt |= {c: "{:.0f}" for c in ["n_components", "n_objects", "n_fragments", "n_tiny", "n_holes"]}
    return (g.style.hide(axis="index").format(fmt)
            .background_gradient(cmap="Greens", subset=t)
            .background_gradient(cmap="Blues", subset=["agreement", *STRUCT])
            .set_caption(volume))


for v in sorted(df["volume"].unique()):
    display(volume_table(v))

# %% [markdown]
# What to look for in the tables:
# - **Cryo-ET**: in every volume two rows stand out with several hundred fragments and hundreds of holes
#   (CryoET008: 376 and 106). The others have about 100 fragments and no holes. The two outliers are not
#   the worst predictions; in CryoET030 one of them (325) is the best by object F1.
# - **Placenta**: `largest_share` is above 0.997 everywhere: the tissue is one piece in every prediction,
#   so counting fragments says nothing. The duplicate pairs (WL011 35=73, WL019 17=30) have about
#   410 000 holes and a low background Dice: a porous kind of prediction.

# %% [markdown]
# ## 2. Two kinds of prediction
#
# Each dot is a prediction, its true quality on the y axis and its fragment count on the x axis (log scale).
# If fragments were errors, the dots would fall from left to right. Instead they form two groups per
# volume, clean (few fragments, no holes) and speckled (many of both), and within each group the
# fragment count barely relates to quality. The counts tell the kind of model apart, not good from bad.

# %%
fig, axes = plt.subplots(1, 2, figsize=(13, 4.5))
for ax, (dataset, metric) in zip(axes, [("cryoet", "obj_f1"), ("placenta", "dice_bg")]):
    g = df[df["dataset"] == dataset]
    for v, gv in g.groupby("volume"):
        speckled = gv["n_holes"] > 100 if dataset == "cryoet" else gv["n_holes"] > 100_000
        line = ax.plot(gv["n_fragments"] + 1, gv[metric], "o", alpha=0.0)[0]  # one colour per volume
        c = line.get_color()
        ax.scatter(gv.loc[~speckled, "n_fragments"] + 1, gv.loc[~speckled, metric], color=c, label=v)
        ax.scatter(gv.loc[speckled, "n_fragments"] + 1, gv.loc[speckled, metric], color=c, marker="x", s=70)
    ax.set_xscale("log")
    ax.set_xlabel("n_fragments + 1")
    ax.set_ylabel(metric)
    ax.set_title(f"{dataset}: dots = clean, crosses = speckled (many holes)")
    ax.legend(fontsize=8)
fig.tight_layout()

# %% [markdown]
# ## 3. How well each feature ranks, per volume
#
# Spearman rho between the feature (turned the right way round, using its expected direction) and the
# ground-truth quality, within each volume, from `scripts/evaluate.py`. +1 = perfect ranking, 0 = no
# relation, negative = ranks backwards. A dot marks a volume where the feature's top pick is truly the best.
# `agreement` is the baseline; no structure feature comes close to it.

# %%
fig, axes = plt.subplots(2, 2, figsize=(14, 11), gridspec_kw={"wspace": 0.45})
for ax, (dataset, metric) in zip(axes.ravel(), [("cryoet", "dice"), ("cryoet", "obj_f1"),
                                        ("placenta", "dice"), ("placenta", "dice_bg")]):
    e = evals[(evals["dataset"] == dataset) & (evals["metric"] == metric)]
    rho = e.pivot(index="method", columns="volume", values="rho")
    top = e.pivot(index="method", columns="volume", values="top1").astype(bool)
    order = rho.mean(axis=1).sort_values(ascending=False).index
    rho, top = rho.loc[order], top.loc[order]
    im = ax.imshow(rho.values, cmap="RdBu", vmin=-1, vmax=1, aspect="auto")
    for i in range(rho.shape[0]):
        for j in range(rho.shape[1]):
            ax.text(j, i, f"{rho.values[i, j]:+.2f}" + (" *" if top.values[i, j] else ""), ha="center",
                    va="center", fontsize=7)
    ax.set_xticks(range(rho.shape[1]), [c.replace("CryoET", "") for c in rho.columns], fontsize=8)
    ax.set_yticks(range(rho.shape[0]), order, fontsize=8)
    ax.set_title(f"{dataset}, by {metric}", fontsize=10)
fig.colorbar(im, ax=axes, shrink=0.5, label="Spearman rho (* = top pick is the best)")

# %% [markdown]
# ## 4. Error maps: what gets flagged
#
# `fragment_map` marks voxels in pieces smaller than the threshold (brighter = smaller piece) and voxels in
# enclosed holes. Shown on the slice with the most flagged voxels, for a speckled (CryoET008/106) and a clean
# (CryoET008/293) prediction, with the ground truth for comparison.
#
# Note: cryo-ET vesicles are hollow rings. A whole small vesicle can stay under 500 voxels, so it gets
# flagged as a fragment although it is real (look for a full ring in the right-hand panels).

# %%
roi = load_roi("cryoet", "CryoET008")
image, gt = roi.image(), roi.gt()
for pid in (106, 293):
    mask = roi.prediction(pid)
    emap = fragment_map(mask, 500)
    z = int((emap > 0).sum(axis=(1, 2)).argmax())
    fig, ax = plt.subplots(1, 4, figsize=(18, 4.8))
    img = np.asarray(image[z], dtype=np.float32)
    ax[0].imshow(img, cmap="gray"); ax[0].set_title(f"image, slice {z}")
    ax[1].imshow(gt[z], cmap="gray"); ax[1].set_title("ground truth")
    ax[2].imshow(mask[z], cmap="gray"); ax[2].set_title(f"prediction {pid}")
    ax[3].imshow(img, cmap="gray")
    ax[3].imshow(np.ma.masked_equal(emap[z], 0), cmap="autumn_r", vmin=0, vmax=1)
    ax[3].contour(mask[z], levels=[0.5], colors="cyan", linewidths=0.4)
    ax[3].set_title("flagged (red-yellow) over prediction outline (cyan)")
    for a in ax:
        a.axis("off")
    fig.suptitle(f"CryoET008 prediction {pid}: {int((emap > 0).sum())} flagged voxels in the volume")
    fig.tight_layout(rect=(0, 0, 1, 0.95))

# %% [markdown]
# ## 5. FIB-SEM: do the same features find the proofread label?
#
# For each of the 676 labels (169 images x 4 slots), the structure features of each class (1 GIS,
# 2 lamella, 3 cracks and holes, 4 vacuum; fragments below 50 pixels), cached after the first run (about
# 40 s). Then a simple test per feature: in each image, pick the slot with the highest (or lowest) value
# and count how often it is the proofread one. Chance is 25%.

# %%
cache = paths.results("features", "fibsem_structure.parquet")
if cache.exists():
    fib = pd.read_parquet(cache)
else:
    key = pd.read_csv(paths.fibsem_root() / "key.csv").set_index("image_id")
    rows = []
    for r in pd.read_csv(paths.fibsem_root() / "labels.csv").itertuples():
        lab = np.asarray(read_tiff(paths.fibsem_path(r.label), mmap=False))
        rows.append({"image_id": r.image_id, "slot": r.slot, "source": key.loc[r.image_id, r.slot]}
                    | class_structure_features(lab, small=50, classes=[1, 2, 3, 4]))
    fib = pd.DataFrame(rows)
    fib.to_parquet(cache, index=False)
fib["proof"] = fib["source"] == "proofread"
fcols = [c for c in fib.columns if c.startswith("c") and c[1].isdigit()]

res = []
for c in fcols:
    for sign, pick in [(1, "highest"), (-1, "lowest")]:
        hit = 0.0
        for _, g in fib.groupby("image_id"):
            v = sign * g[c].to_numpy()
            best = v == v.max()
            hit += g["proof"].to_numpy()[best].sum() / best.sum()  # ties share the credit
        res.append({"feature": c, "pick": pick, "accuracy": hit / fib["image_id"].nunique()})
res = pd.DataFrame(res).sort_values("accuracy", ascending=False)
display(res.head(10).style.hide(axis="index").format({"accuracy": "{:.1%}"})
        .bar(subset=["accuracy"], vmin=0.25, vmax=0.5, color="#9ecae1"))

# %% [markdown]
# Most features sit at 29-31%, near chance: the FIB-SEM labels are clean (typically one component per
# class, no holes), so there is little to count. The one rule that stands out is "least vacuum" (lowest
# `c4_fg_fraction`, 47%), then "least GIS" (lowest `c1_fg_fraction`, 40%). The plots below compare, within
# each image, each label's share with the median of its four labels. Below zero = less of that class than
# the other labels of the same image. They show where the rule comes from: model_1 and model_3 tend to draw
# more vacuum than the proofread label, model_2 about as little; model_2 draws more GIS, model_3 less.
# So each rule catches particular models: "least vacuum" sorts out model_1 and model_3, and against model_2
# it is close to a coin toss. That is a property of these three models, not of a good label: a picker built
# on it would learn the models, and T013 must test it with one model held out.

# %%
fig, ax = plt.subplots(1, 2, figsize=(12, 4))
med = fib.groupby("image_id")["c4_fg_fraction"].transform("median")
fib["vacuum_vs_median"] = fib["c4_fg_fraction"] - med
fib["gis_vs_median"] = fib["c1_fg_fraction"] - fib.groupby("image_id")["c1_fg_fraction"].transform("median")
for a, col, title in [(ax[0], "vacuum_vs_median", "vacuum share minus the image's median"),
                      (ax[1], "gis_vs_median", "GIS share minus the image's median")]:
    data = [fib.loc[fib["source"] == s, col] for s in ["proofread", "model_1", "model_2", "model_3"]]
    a.boxplot(data, tick_labels=["proofread", "model_1", "model_2", "model_3"], showfliers=False)
    a.axhline(0, color="grey", lw=0.5)
    a.set_title(title)
fig.tight_layout()
display(fib.groupby("source")[["c1_fg_fraction", "c4_fg_fraction", "c3_n_components"]].median()
        .style.format("{:.4f}"))
