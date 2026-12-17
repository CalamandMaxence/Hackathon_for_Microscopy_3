"""Which feature reacts to which change: the table and figure of T015, from `<dataset>_copies.parquet`.

For every copy, the change of each quality feature from the original it came from: the same prediction scored on the
original image (label_damage, misregistration, image_nuisance), or for `wrong_image` the median of the originals of the
volume the label was put on. Many features are 0 when there is no error, so a plain relative change would divide by
0. Each change is therefore divided by the feature's interquartile range (IQR) across all originals: 1 means a move as
large as the usual spread between predictions. Features are higher-is-better, so a drop (negative) is what a damage
should cause.

Per column (copy kind, damage, mild or strong): the median scaled change, and the share of copies where the feature
drops. Two flags per feature, thresholds fixed before the first run:
- `unstable`: under some `image_nuisance` the median moves by more than 0.25 IQR (it reacts to things that are not
  errors);
- `blind`: under every `label_damage` and `misregistration` the median moves by less than 0.25 IQR.

Writes `$RESULTS_DIR/<user>/training/<dataset>_reactions.csv` (median), `<dataset>_reactions_drop.csv` (drop share),
`<dataset>_reactions.png` (heatmap of the medians), and prints the flags.

Usage:
    uv run python scripts/copy_reactions.py --dataset placenta
"""

from __future__ import annotations

import argparse

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap

from hack.common import paths
from hack.common.damage import KINDS

IDS = ["dataset", "volume", "group", "pred_id", "copy_id", "copy_kind", "damage", "level", "target"]
MOVE = 0.25  # IQR
CLIP = 2.0
ORDER = ["image_nuisance", "label_damage", "misregistration", "wrong_image"]
DIVERGING = LinearSegmentedColormap.from_list("bgr", ["#ec4647", "#efefef", "#257de0"])  # drop red, rise blue


def strength(row, dataset: str) -> str:
    levels = KINDS[dataset].get(row.copy_kind, {}).get(row.damage)
    if levels is None:
        return ""
    return "strong" if np.isclose(row.level, levels[1]) else "mild"


def changes(df: pd.DataFrame, feats: list[str]) -> tuple[pd.DataFrame, pd.Series]:
    orig = df[df.copy_kind == "original"]
    q = orig[feats].quantile([0.25, 0.75])
    scale = (q.loc[0.75] - q.loc[0.25]).where(lambda s: s > 0, orig[feats].std()).replace(0, np.nan)
    by_pred = orig.set_index(["volume", "pred_id"])[feats]
    by_vol = orig.groupby("volume")[feats].median()
    rest = df[df.copy_kind != "original"]
    same = rest[rest.copy_kind != "wrong_image"]
    wrong = rest[rest.copy_kind == "wrong_image"]
    base_same = by_pred.loc[pd.MultiIndex.from_frame(same[["volume", "pred_id"]])].to_numpy()
    base_wrong = by_vol.loc[wrong["volume"]].to_numpy()
    d = pd.concat([pd.DataFrame(same[feats].to_numpy() - base_same, index=same.index, columns=feats),
                   pd.DataFrame(wrong[feats].to_numpy() - base_wrong, index=wrong.index, columns=feats)])
    return d.div(scale, axis=1), scale


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dataset", required=True, choices=sorted(KINDS))
    args = ap.parse_args()

    df = pd.read_parquet(paths.results("training", f"{args.dataset}_copies.parquet"))
    feats = [c for c in df.columns if c not in IDS and not c.startswith("ctx_")]
    d, scale = changes(df, feats)
    meta = df.loc[d.index, ["copy_kind", "damage", "level"]].copy()
    meta["strength"] = [strength(r, args.dataset) for r in meta.itertuples()]
    keys = [meta.copy_kind, meta.damage, meta.strength]
    med = d.groupby(keys).median().T
    drop = (d < 0).where(d.notna()).groupby(keys).mean().T
    med = med[sorted(med.columns, key=lambda c: (ORDER.index(c[0]), c[1], c[2] != "mild"))]
    drop = drop[med.columns]

    kind = med.columns.get_level_values(0)
    unstable = (med.loc[:, kind == "image_nuisance"].abs() > MOVE).any(axis=1)
    blind = ~(med.loc[:, np.isin(kind, ["label_damage", "misregistration"])].abs() >= MOVE).any(axis=1)
    flags = pd.DataFrame({"unstable": unstable, "blind": blind, "iqr": scale})

    out = paths.results("training", f"{args.dataset}_reactions.csv")
    flat = [" / ".join(x for x in c if x) for c in med.columns]
    med.set_axis(flat, axis=1).join(flags).to_csv(out)
    drop.set_axis(flat, axis=1).to_csv(out.with_name(f"{args.dataset}_reactions_drop.csv"))

    n = df.copy_kind.value_counts()
    print(f"{len(df)} copies: " + ", ".join(f"{k} {n.get(k, 0)}" for k in ["original"] + ORDER))
    print("\nMedian change in IQR units (negative = drops; features are higher-is-better)")
    with pd.option_context("display.width", 250, "display.max_columns", 200):
        print(med.set_axis(flat, axis=1).round(2).to_string())
    print(f"\nunstable (moves > {MOVE} IQR under an image change): {', '.join(flags.index[unstable]) or 'none'}")
    print(f"blind (moves < {MOVE} IQR under every label damage and misregistration): "
          f"{', '.join(flags.index[blind]) or 'none'}")

    # Heatmap: features x columns, red = drops, blue = rises, grey = no move
    rows = [f + ("  [unstable]" if unstable[f] else "") + ("  [blind]" if blind[f] else "") for f in med.index]
    h = 1.2 + 0.24 * len(rows)
    w = 3.0 + 0.32 * len(flat)
    fig, ax = plt.subplots(figsize=(w, h))
    im = ax.imshow(med.to_numpy(float).clip(-CLIP, CLIP), cmap=DIVERGING, vmin=-CLIP, vmax=CLIP, aspect="auto")
    ax.set_xticks(range(len(flat)), [f"{c[1]} {c[2]}".strip() for c in med.columns], rotation=90, fontsize=8)
    ax.set_yticks(range(len(rows)), rows, fontsize=8)
    for edge in np.flatnonzero(kind[1:] != kind[:-1]):
        ax.axvline(edge + 0.5, color="white", lw=2)
    starts = [0] + list(np.flatnonzero(kind[1:] != kind[:-1]) + 1)
    for start, end in zip(starts, starts[1:] + [len(kind)]):
        name = kind[start].replace("_", "\n" if end - start == 1 else " ")
        ax.text((start + end - 1) / 2, -0.7, name, fontsize=9, ha="center", va="bottom", color="#333333")
    ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    cb = fig.colorbar(im, ax=ax, fraction=0.03, pad=0.01)
    cb.set_label("median change / IQR of originals (clipped at 2)", fontsize=8)
    cb.ax.tick_params(labelsize=8)
    ax.set_title(f"{args.dataset}: how each feature moves under each change (red = drops, blue = rises)",
                 fontsize=10, loc="left", pad=22)
    fig.tight_layout()
    png = out.with_suffix(".png")
    fig.savefig(png, dpi=130)
    print(f"\n-> {out}\n-> {png}")


if __name__ == "__main__":
    main()
