"""All the images of the video script "Segmentation review without ground truth", scene by scene.

Images, masks and scores are real data. Nothing is drawn by hand except the icons. Every still is 1920 x 1080 and is
written twice: on the dark background, and in `transparent/` to lay over the footage.

Output, in `results/sam/video/images/`:
- `assets/`: one clean image, mask and overlay per dataset (square), and the damaged masks to put in the hands,
- `scene1_*` to `scene5_*`: the stills, numbered in the order they appear,
- `scene2_ranking.mp4`: the masks sliding into order.

Reads `results/sam/{global_score,eval,cryoet_global}`, written by scripts/cryoet_features.py, placenta_damage_test.py,
global_score.py and evaluate.py. The ground truth is only used in scene 4, to show and check the result.

Usage:
    uv run python notebooks/sam/08_video_images.py             # everything, a few minutes
    uv run python notebooks/sam/08_video_images.py --scene 3   # one scene (0 = assets)
"""

from __future__ import annotations

import argparse
import functools
import json

import imageio.v2 as imageio
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import tifffile
from matplotlib.colors import to_rgb
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch, Rectangle
from scipy import ndimage as ndi

from hack.common import paths
from hack.common.damage import damage
from hack.common.roi import load_roi
from hack.features import fibsem, fibsem_checks, placenta_image

# ---------- what to show ----------

TITLE = "Segmentation review,\nwithout ground truth"
NAMES = "Maxence and Sam"
LINK = "github.com/CalamandMaxence/Hackathon_for_Microscopy_3"

CRYO, CRYO_Z, CRYO_CROP = "CryoET008", 8, (0, 250, 140, 390)  # crop = y0, y1, x0, x1; the slice with the most GT
PLACENTA, PLACENTA_PRED, PLACENTA_Z, PLACENTA_CROP = "WL003", 3, 256, (190, 512, 60, 440)
LAMELLA, LAMELLA_SLOT, LAMELLA_CROP = "img_0071", "A", (112, 1012, 350, 1250)  # slot chosen with the layer order check, not the key
PLACENTA_STEP = 8  # z step of the placenta features (scripts/placenta_features.py)

# Share of damaged FIB-SEM masks scored below their original, trained model, held-out images (notes/max_poc.md)
KNOWN_DAMAGE, NEW_DAMAGE = 90, 63

# ---------- style ----------

W, H = 1920, 1080
BG, PANEL, LINE = "#10151c", "#1b232e", "#3a4452"
TEXT, SOFT = "#f3f5f8", "#aab3c0"
TEAL, ORANGE, BLUE, PINK = "#00a888", "#e76624", "#338ced", "#e24d8b"  # the first three stay apart for colour-blind viewers
LAYERS = {fibsem.VACUUM: BLUE, fibsem.LAMELLA: TEAL, fibsem.GIS: ORANGE, fibsem.CRACK: PINK}
FEATURES = {"precision": "Dark wall", "completeness": "Complete ring", "thickness": "Thickness", "vesicle_recall": "Vesicles found"}

OUT = paths.results("video", "images", user="sam")


def canvas():
    fig = plt.figure(figsize=(W / 100, H / 100), dpi=100)
    ax = fig.add_axes((0, 0, 1, 1))
    ax.axis("off")
    ax.set(xlim=(0, W), ylim=(H, 0))
    return fig, ax


def save(fig, name: str) -> None:
    (OUT / "transparent").mkdir(exist_ok=True)
    fig.savefig(OUT / f"{name}.png", facecolor=BG)
    fig.savefig(OUT / "transparent" / f"{name}.png", transparent=True)
    plt.close(fig)
    print(name, flush=True)


def text(ax, x, y, s, size=30, color=TEXT, weight="normal", ha="center", va="center", **kw):
    return ax.text(x, y, s, fontsize=size, color=color, weight=weight, ha=ha, va=va, **kw)


def box(ax, x, y, w, h, face=PANEL, edge="none", lw=3, r=18, **kw):
    p = FancyBboxPatch((x + r, y + r), w - 2 * r, h - 2 * r, boxstyle=f"round,pad={r}", facecolor=face, edgecolor=edge,
                       linewidth=lw, **kw)
    return ax.add_patch(p)


def picture(ax, rgb, x, y, w, h, r=14, alpha=1.0, frame=None, lw=5):
    """An image with rounded corners, its top left corner at (x, y)."""
    im = ax.imshow(rgb, extent=(x, x + w, y + h, y), aspect="auto", interpolation="lanczos", alpha=alpha)
    im.set_clip_path(box(ax, x, y, w, h, face="none", r=r))
    if frame:
        box(ax, x, y, w, h, face="none", edge=frame, lw=lw, r=r)
    ax.set(xlim=(0, W), ylim=(H, 0))


def arrow(ax, start, end, color=SOFT):
    ax.add_patch(FancyArrowPatch(start, end, arrowstyle="-|>", mutation_scale=38, lw=5, color=color))


def column(ax, x, base, w, h, color):
    """A column with a rounded top and a square foot."""
    box(ax, x, base - h, w, h, face=color, r=12)
    ax.add_patch(Rectangle((x, base - h / 2), w, h / 2, color=color, lw=0))


def pill(ax, x, y, label, value, w=430, h=100, color=TEAL):
    """A score that pops up: name on the left, value on the right, centred on (x, y)."""
    box(ax, x - w / 2, y - h / 2, w, h, edge=color, lw=4, r=28)
    text(ax, x - w / 2 + 32, y, label, 24, SOFT, ha="left")
    text(ax, x + w / 2 - 32, y, value, 36, weight="bold", ha="right")


# ---------- images and masks ----------

def crop(a, c):
    return a[c[0]:c[1], c[2]:c[3]]


def grey(image):
    """Grey image as RGB, stretched between its 1st and 99th percentiles."""
    lo, hi = np.percentile(image, [1, 99])
    return np.repeat(np.clip((np.asarray(image, np.float32) - lo) / (hi - lo), 0, 1)[..., None], 3, axis=2)


def enlarge(a, size=1080, order=1):
    """Zoom so that the short side has `size` pixels. Masks use order 0 and keep their real pixels."""
    f = size / min(a.shape[:2])
    return ndi.zoom(a, (f, f) + (1,) * (a.ndim - 2), order=order)


def overlay(rgb, mask, color, alpha=None):
    """`mask` is a bool mask in one colour, or a FIB-SEM label when `color` is a dict class -> colour.

    Small, thin masks such as the vesicle walls are drawn more solid by default, or they get lost in the noise.
    """
    if alpha is None:
        alpha = 0.8 if (mask > 0).mean() < 0.1 else 0.55
    out = rgb.copy()
    for m, c in ([(mask == k, c) for k, c in color.items()] if isinstance(color, dict) else [(mask, color)]):
        out[m] = (1 - alpha) * out[m] + alpha * np.array(to_rgb(c))
    return out


def cutout(mask, color):
    """The mask alone, RGBA, transparent elsewhere."""
    out = np.zeros((*mask.shape, 4))
    for m, c in ([(mask == k, c) for k, c in color.items()] if isinstance(color, dict) else [(mask, color)]):
        out[m] = (*to_rgb(c), 1)
    return out


def outline(mask, width):
    return ndi.binary_dilation(mask, iterations=width) & ~ndi.binary_erosion(mask, iterations=width, border_value=1)


def plane(path, z):
    """One z slice, without reading the whole volume."""
    return tifffile.imread(path, key=z) if len(tifffile.TiffFile(path).pages) > 1 else tifffile.imread(path)[z]


def slice3d(dataset, volume, z):
    return plane(load_roi(dataset, volume).image_path, z)


def mask3d(dataset, volume, pid, z):
    return plane(load_roi(dataset, volume).pred_paths[pid], z) > 0


@functools.cache
def lamella():
    return fibsem.load_fibsem(LAMELLA)


@functools.cache
def cryo_table() -> pd.DataFrame:
    """The 8 masks of CRYO, best score first, with their features and, for scene 4 only, their Dice."""
    key = ["dataset", "volume", "pred_id"]
    d = pd.read_parquet(paths.results("global_score", "scores.parquet", user="sam"))
    d = d.merge(pd.read_parquet(paths.results("global_score", "cryoet_features.parquet", user="sam")), on=key)
    d = d.merge(pd.read_parquet(paths.results("eval", "gt_metrics.parquet", user="sam")), on=key)
    return d[d["volume"] == CRYO].sort_values("rank").reset_index(drop=True)


@functools.cache
def placenta_damages() -> list[tuple]:
    """(name, mask slice, edge score) for the intact mask and three damages, each made on the intact mask.

    The score is the real feature, on the whole volume; only one slice of it is shown.
    """
    roi = load_roi("placenta", PLACENTA)
    grad = placenta_image.gradient(np.array(roi.image()[::PLACENTA_STEP], dtype=np.float32))
    mask, rng = roi.prediction(PLACENTA_PRED)[::PLACENTA_STEP], np.random.default_rng(0)
    rows = [("Intact", mask)] + [(n, damage(mask, k, level, rng)) for n, k, level in
                                 [("Grown", "dilate", 6), ("Shifted", "shift", 12), ("Pieces removed", "miss", 0.15)]]
    return [(n, m[PLACENTA_Z // PLACENTA_STEP], placenta_image.edge_score(grad, m)) for n, m in rows]


@functools.cache
def examples() -> dict[str, tuple]:
    """name -> (image as RGB, mask or label, colour), at the original pixel size, not cropped."""
    best = int(cryo_table().loc[0, "pred_id"])
    return {
        "lamella": (grey(lamella().image), lamella().labels[LAMELLA_SLOT], LAYERS),
        "vesicles": (grey(slice3d("cryoet", CRYO, CRYO_Z)), mask3d("cryoet", CRYO, best, CRYO_Z), TEAL),
        "placenta": (grey(slice3d("placenta", PLACENTA, PLACENTA_Z)), mask3d("placenta", PLACENTA, PLACENTA_PRED, PLACENTA_Z), TEAL),
    }


SQUARE = {"lamella": LAMELLA_CROP, "vesicles": CRYO_CROP, "placenta": (190, 512, 90, 412)}


def square(name):
    """(image, mask, colour) of an example, cropped to a square and enlarged."""
    rgb, mask, color = examples()[name]
    return enlarge(crop(rgb, SQUARE[name])), enlarge(crop(mask, SQUARE[name]), order=0), color


def write_png(name, rgba):
    (OUT / "assets").mkdir(exist_ok=True)
    plt.imsave(OUT / "assets" / f"{name}.png", np.clip(rgba, 0, 1))
    print("assets/" + name, flush=True)


# ---------- scenes ----------

def assets():
    for name in examples():
        rgb, mask, color = square(name)
        write_png(f"{name}_image", rgb)
        write_png(f"{name}_mask", cutout(mask, color))
        write_png(f"{name}_overlay", overlay(rgb, mask, color))
    for i, (name, mask, _) in enumerate(placenta_damages()):
        write_png(f"damaged_mask_{i}_{name.lower().replace(' ', '_')}",
                  cutout(enlarge(crop(mask, PLACENTA_CROP), order=0), TEAL if i == 0 else ORANGE))


def wall_tiles() -> list[tuple]:
    """(dataset, picture, badness) for 112 real masks. Badness is our own score, upside down."""
    scores = pd.read_parquet(paths.results("global_score", "scores.parquet", user="sam")).set_index(["volume", "pred_id"])["score"]
    tiles = []
    for dataset, volumes, z, c in [("cryoet", ["CryoET008", "CryoET020", "CryoET024", "CryoET030", "CryoET042"], None, None),
                                   ("placenta", ["WL001", "WL003", "WL005", "WL012"], PLACENTA_Z, (100, 400, 100, 400))]:
        for v in volumes:
            roi = load_roi(dataset, v)
            if dataset == "cryoet":  # the slice and window with the most labelled voxels in the first prediction
                first = roi.prediction(roi.pred_ids[0])
                z = int(first.sum((1, 2)).argmax())
                y, x = np.unravel_index(ndi.uniform_filter(first[z].astype(float), 250).argmax(), first[z].shape)
                y0, x0 = np.clip(y - 125, 0, first.shape[1] - 250), np.clip(x - 125, 0, first.shape[2] - 250)
                c = (y0, y0 + 250, x0, x0 + 250)
            rgb = crop(grey(slice3d(dataset, v, z)), c)
            for pid in roi.pred_ids:
                tiles.append((dataset, overlay(rgb, crop(mask3d(dataset, v, pid, z), c), TEAL), -scores[v, pid]))
    for i in ["img_0015", "img_0022", "img_0036", "img_0050", "img_0071", "img_0099", "img_0127", "img_0148"]:
        f = fibsem.load_fibsem(i)
        x = int(np.median(np.nonzero(f.labels["A"])[1]))
        x0 = int(np.clip(x - 512, 0, f.image.shape[1] - 1024))
        for lab in f.labels.values():
            bad = fibsem_checks.sequence(lab, None, f.pixel_nm).values["misfit_nm2"]
            tiles.append(("fibsem", overlay(grey(f.image), lab, LAYERS)[:1024:4, x0:x0 + 1024:4], bad))
    return tiles


def scene1():
    fig, ax = canvas()
    text(ax, W / 2, H / 2, "Welcome Hackathon", 90, weight="bold", style="italic")
    save(fig, "scene1_0_welcome")

    cols, rows = 14, 8
    tiles = wall_tiles()
    # What stays: the worst mask of each dataset by our own checks, placed away from the middle, where Maxence stands
    worst = [max((t for t in range(len(tiles)) if tiles[t][0] == d), key=lambda t: tiles[t][2])
             for d in ("cryoet", "placenta", "fibsem")]
    rest = iter(np.random.default_rng(1).permutation([t for t in range(len(tiles)) if t not in worst]))
    kept = dict(zip([2 * cols + 2, 5 * cols + 1, 3 * cols + 11], worst))
    order = [kept[s] if s in kept else next(rest) for s in range(cols * rows)]
    states = [(f"scene1_{k}_wall_{k * 25}_percent", rows - 2 * k, False) for k in (1, 2, 3, 4)]
    size, gap = 122, 10
    left, top = (W - cols * (size + gap) + gap) / 2, (H - rows * (size + gap) + gap) / 2
    for name, first_row, faded in [*states, ("scene1_5_wall_three_left", 0, True)]:
        fig, ax = canvas()
        for s, t in enumerate(order):
            r, c = divmod(s, cols)
            if r >= first_row:
                keep = faded and s in kept
                picture(ax, tiles[t][1], left + c * (size + gap), top + r * (size + gap), size, size, r=8,
                        alpha=0.1 if faded and not keep else 1, frame=ORANGE if keep else None, lw=6)
        save(fig, name)

    wide = {"lamella": (112, 976, 0, 1536), "vesicles": (0, 225, 65, 465), "placenta": (224, 512, 0, 512)}
    for k, (name, (rgb, mask, color)) in enumerate(examples().items(), 6):
        fig, ax = canvas()
        picture(ax, overlay(enlarge(crop(rgb, wide[name])), enlarge(crop(mask, wide[name]), order=0), color), 0, 0, W, H, r=1)
        box(ax, 70, H - 170, 80 + 30 * len(name), 100, face=BG, alpha=0.85)
        text(ax, 100, H - 120, name.capitalize(), 36, weight="bold", ha="left")
        save(fig, f"scene1_{k}_quick_{name}")

    fig, ax = canvas()
    text(ax, W / 2, H / 2, TITLE, 84, weight="bold", linespacing=1.3)
    save(fig, "scene1_9_title")


def questions() -> list[tuple]:
    """(name, question, picture, score name, score) for the three questions of scene 2."""
    rgb, mask, _ = square("placenta")
    placenta = overlay(rgb, outline(mask, 4), TEAL, 1)

    # One clear vesicle of the best mask: the one whose label is darkest against its surroundings
    image, mask, _ = examples()["vesicles"]
    smooth = ndi.gaussian_filter(image[..., 0], 1)
    lab, n = ndi.label(crop(mask, CRYO_CROP))
    part = crop(smooth, CRYO_CROP)
    contrast = [part[ndi.binary_dilation(lab == i, iterations=6) & (lab == 0)].mean() - part[lab == i].mean()
                if (lab == i).sum() > 150 else -1 for i in range(1, n + 1)]
    cy, cx = (int(v) for v in ndi.center_of_mass(lab == 1 + int(np.argmax(contrast))))
    half = 32
    y0, x0 = (int(np.clip(v - half, 0, 250 - 2 * half)) for v in (cy, cx))
    window = (y0, y0 + 2 * half, x0, x0 + 2 * half)
    vesicle = overlay(enlarge(crop(grey(part), window)), outline(enlarge(crop(lab > 0, window), order=0), 4), TEAL, 1)

    rgb, label, _ = square("lamella")
    values = fibsem_checks.sequence(lamella().labels[LAMELLA_SLOT], None, lamella().pixel_nm).values
    breaks = round(sum(values[f"{k}_nm"] for k in fibsem_checks.ORDER_BREAKS) / lamella().pixel_nm)
    return [
        ("placenta_border", "Does the border\nfollow a real edge?", placenta, "Edge score", f"{placenta_damages()[0][2]:.2f}"),
        ("vesicle_ring", "Is the vesicle wall\ntruly dark?", vesicle, "Dark wall", f"{cryo_table().loc[0, 'precision']:.2f}"),
        ("lamella_layers", "Are the layers\nin the correct order?", overlay(rgb, label, LAYERS, 0.5), "Order errors", str(breaks)),
    ]


def scene2():
    for k, (name, question, pic, label, value) in enumerate(questions(), 1):
        for state in ("a", "b"):
            fig, ax = canvas()
            picture(ax, pic, 130, 100, 880, 880, r=24)
            text(ax, 1090, 400, question, 42, weight="bold", ha="left", linespacing=1.35)
            if name == "lamella_layers":  # read from top to bottom
                for y, s in [(170, "Vacuum"), (500, "Lamella"), (655, "GIS"), (900, "Vacuum")]:
                    text(ax, 570, y, s, 26, weight="bold", bbox=dict(facecolor=BG, edgecolor="none", alpha=0.75, pad=8))
            if state == "b":
                pill(ax, 1350, 640, label, value, w=520, h=130)
            save(fig, f"scene2_{k}{state}_{name}" + ("_score" if state == "b" else ""))

    best = cryo_table().iloc[0]
    rgb, mask, color = square("vesicles")
    pic = overlay(rgb, mask, color)
    fig, ax = canvas()
    picture(ax, pic, 660, 240, 600, 600, r=24)
    for (f, label), (x, y) in zip(FEATURES.items(), [(340, 340), (340, 740), (1580, 340), (1580, 740)]):
        pill(ax, x, y, label, f"{best[f]:.2f}", w=500, h=120)
    save(fig, "scene2_4a_small_scores")
    fig, ax = canvas()
    picture(ax, pic, 330, 240, 600, 600, r=24)
    arrow(ax, (970, 540), (1120, 540))
    box(ax, 1160, 350, 430, 380, edge=TEAL, lw=6, r=40)
    text(ax, 1375, 435, "Global score", 30, SOFT)
    text(ax, 1375, 580, f"{best['score']:.2f}", 100, weight="bold")
    save(fig, "scene2_4b_global_score")

    # Ranking. `t` goes from 0 (order of the files) to 1 (best score first)
    d = cryo_table().sort_values("pred_id").reset_index(drop=True)
    c = (20, 195, 140, 390)
    image = crop(examples()["vesicles"][0], c)
    pics = [overlay(image, crop(mask3d("cryoet", CRYO, int(p), CRYO_Z), c), TEAL) for p in d["pred_id"]]
    step, height = 126, 112

    def ranking(t):
        fig, ax = canvas()
        for i, row in d.iterrows():
            y = 42 + step * ((1 - t) * i + t * (row["rank"] - 1))
            x, z = 700, 10 * (len(d) - row["rank"]) + 2  # when rows cross, the better mask passes in front
            box(ax, x, y, 640, height, r=14, zorder=z, edge=TEAL if t == 1 and row["rank"] == 1 else "none")
            picture(ax, pics[i], x + 8, y + 6, 143, 100, r=8)
            ax.images[-1].set_zorder(z + 1)
            text(ax, x + 190, y + height / 2, f"Mask {row['pred_id']}", 25, SOFT, ha="left", zorder=z + 1)
            text(ax, x + 605, y + height / 2, f"{row['score']:.3f}", 34, weight="bold", ha="right", zorder=z + 1)
            text(ax, 630, 42 + step * i + height / 2, str(i + 1), 40, weight="bold", alpha=t)
        return fig

    save(ranking(0), "scene2_5a_before_ranking")
    save(ranking(1), "scene2_5b_after_ranking")
    with imageio.get_writer(OUT / "scene2_ranking.mp4", fps=30, quality=9, macro_block_size=8) as video:
        for f in range(105):  # 0.5 s still, 1.5 s of movement, 1.5 s still
            s = np.clip((f - 15) / 45, 0, 1)
            fig = ranking(s * s * (3 - 2 * s))
            fig.set_facecolor(BG)
            fig.canvas.draw()
            video.append_data(np.asarray(fig.canvas.buffer_rgba())[..., :3])
            plt.close(fig)
    print("scene2_ranking.mp4", flush=True)


def scene3():
    states = placenta_damages()
    assert all(s[2] < states[0][2] for s in states[1:]), "the edge score must fall for each damage shown"
    image = enlarge(crop(grey(slice3d("placenta", PLACENTA, PLACENTA_Z)), PLACENTA_CROP), 900)
    intact = enlarge(crop(states[0][1], PLACENTA_CROP), 900, 0)
    for i, (name, mask, score) in enumerate(states):
        fig, ax = canvas()
        pic = overlay(image, enlarge(crop(mask, PLACENTA_CROP), 900, 0), TEAL if i == 0 else ORANGE)
        if i:
            pic = overlay(pic, outline(intact, 2), TEXT, 1)
        picture(ax, pic, 90, 90, 1062, 900, r=24)
        text(ax, 1500, 250, name, 48, weight="bold")
        text(ax, 1500, 420, "Edge score", 30, SOFT)
        text(ax, 1500, 560, f"{score:.2f}", 110, weight="bold")
        if i:
            text(ax, 1500, 700, f"was {states[0][2]:.2f}", 32, SOFT)
            text(ax, 1500, 900, "White line: the intact mask", 22, SOFT)
        save(fig, f"scene3_{i + 1}_{name.lower().replace(' ', '_')}")

    # How often each feature drops when the mask is grown by 6 voxels, over 36 masks (placenta damage test)
    d = pd.read_parquet(paths.results("global_score", "placenta_damage.parquet", user="sam")).set_index(["volume", "pred_id"])
    before, grown = d[d["kind"] == "none"], d[(d["kind"] == "dilate") & (d["level"] == 6)]
    drops = {f: 100 * (grown[f] < before[f]).mean() for f in ("edge", "texture_ratio")}
    for state in ("a", "b"):
        fig, ax = canvas()
        text(ax, W / 2, 150, "Does the score drop when the mask is too large?", 42, weight="bold")
        for x, f, label in [(300, "edge", "Edge"), (1020, "texture_ratio", "Texture")]:
            out = state == "b" and f == "texture_ratio"
            box(ax, x, 280, 600, 520, edge=LINE if state == "a" else ORANGE if out else TEAL, lw=5, r=30)
            text(ax, x + 300, 380, label, 48, weight="bold", color=SOFT if out else TEXT)
            text(ax, x + 300, 550, f"{drops[f]:.0f}%", 100, weight="bold", color=SOFT if out else TEXT)
            if out:
                ax.plot([x + 60, x + 540], [740, 340], color=ORANGE, lw=14, solid_capstyle="round", zorder=5)
            if state == "b":
                text(ax, x + 300, 725, "Left out" if out else "Kept", 34, weight="bold",
                     bbox=dict(facecolor=PANEL, edgecolor="none", pad=6), zorder=6)
        text(ax, W / 2, 920, f"Share of {len(grown)} placenta masks whose score dropped after growing them by 6 voxels", 24, SOFT)
        save(fig, f"scene3_5{state}_" + ("edge_and_texture" if state == "a" else "texture_crossed_out"))

    # Weights of the four cryo-ET features: equal, and learned from damaged masks
    learned = json.loads(paths.results("cryoet_global", "weights.json", user="sam").read_text())
    rgb, good, _ = square("vesicles")
    roi = load_roi("cryoet", CRYO)
    broken = damage(roi.prediction(int(cryo_table().loc[0, "pred_id"])), "remove_vesicle", 0.3, np.random.default_rng(0))
    broken = enlarge(crop(broken[CRYO_Z], CRYO_CROP), order=0)

    def bars(ax, x, weights, color):
        for k, (f, label) in enumerate(FEATURES.items()):
            h = 900 * weights[f]
            column(ax, x + 190 * k, 900, 120, h, color)
            text(ax, x + 190 * k + 60, 900 - h - 35, f"{100 * weights[f]:.0f}%", 28, weight="bold")
            text(ax, x + 190 * k + 60, 945, label.replace(" ", "\n"), 20, SOFT, va="center")

    for state in ("a", "b"):
        fig, ax = canvas()
        text(ax, 480, 100, "Equal weights", 44, weight="bold")
        bars(ax, 135, dict.fromkeys(FEATURES, 0.25), SOFT)
        if state == "b":
            ax.plot([960, 960], [60, 1020], color=LINE, lw=3)
            text(ax, 1440, 100, "Learned weights", 44, weight="bold")
            for x, m, c, label in [(1030, good, TEAL, "Intact"), (1230, broken, ORANGE, "Broken")]:
                picture(ax, overlay(rgb, m, c), x, 180, 180, 180)
                text(ax, x + 90, 392, label, 22, SOFT)
            arrow(ax, (1425, 270), (1515, 270))
            box(ax, 1530, 200, 320, 140, edge=TEAL, lw=5, r=28)
            text(ax, 1690, 270, "Small model", 30, weight="bold")
            bars(ax, 1095, learned, TEAL)
        save(fig, f"scene3_6{state}_" + ("equal_weights" if state == "a" else "split_screen_weights"))


def scene4():
    d = cryo_table()
    first, last = d.iloc[0], d.iloc[-1]
    image = enlarge(crop(examples()["vesicles"][0], CRYO_CROP), 900)
    gt = plane(load_roi("cryoet", CRYO).gt_path, CRYO_Z) > 0
    masks = [None, gt] + [mask3d("cryoet", CRYO, int(r["pred_id"]), CRYO_Z) for r in (first, last)]
    titles = [("Image", f"{CRYO}, one slice"), ("Ground truth", "used only for this check")]
    titles += [(f"Our rank {r['rank']} of {len(d)}", f"score {r['score']:.2f}, Dice {r['dice']:.2f}") for r in (first, last)]
    is_best = first["dice"] == d["dice"].max()
    for n in range(1, 6 if is_best else 5):
        fig, ax = canvas()
        for k, (mask, color, (title, sub)) in enumerate(zip(masks[:n], [None, BLUE, TEAL, ORANGE], titles)):
            pic = image if mask is None else overlay(image, enlarge(crop(mask, CRYO_CROP), 900, 0), color)
            x = 38 + 466 * k
            picture(ax, pic, x, 365, 446, 446, r=8, frame=TEAL if n == 5 and k == 2 else None, lw=8)
            text(ax, x, 308, title, 25, weight="bold", ha="left")
            text(ax, x, 344, sub, 16, SOFT, ha="left")
        if n == 5:
            text(ax, 38 + 466 * 2 + 223, 880, f"Best of all {len(d)}", 40, weight="bold")
            text(ax, 38 + 466 * 2 + 223, 935, "equal weights, this volume", 18, SOFT)
        save(fig, f"scene4_{n}_results_" + ["image", "ground_truth", "rank_1", "rank_8", "best_of_all_eight"][n - 1])

    for state, shown in (("a", 1), ("b", 2)):
        fig, ax = canvas()
        text(ax, W / 2, 90, "Damage detected", 48, weight="bold")
        base, scale = 850, 6.2
        ax.plot([480, 1440], [base, base], color=LINE, lw=2)
        for x, v, label in [(620, KNOWN_DAMAGE, "Known damage"), (1060, NEW_DAMAGE, "New damage")][:shown]:
            column(ax, x, base, 240, v * scale, TEAL)
            text(ax, x + 120, base - v * scale - 60, f"{v}%", 64, weight="bold")
            text(ax, x + 120, base + 50, label, 30)
        ax.plot([480, 1440], [base - 50 * scale] * 2, color=SOFT, lw=2, dashes=(6, 4))
        text(ax, 1460, base - 50 * scale, "chance 50%", 24, SOFT, ha="left")
        text(ax, W / 2, 1010, "Share of broken FIB-SEM masks scored below the original; chance is 50%", 22, SOFT)
        save(fig, f"scene4_6{state}_bars_" + ("90" if state == "a" else "90_63"))


def icon(ax, kind, x, y):
    """One step of the recipe, centred on (x, y)."""
    box(ax, x - 170, y - 170, 340, 340, r=50, edge=TEAL, lw=6)
    line = dict(color=TEXT, lw=16, solid_capstyle="round", solid_joinstyle="round")
    if kind == "Check":
        ax.plot([x - 80, x - 20, x + 90], [y + 5, y + 70, y - 70], **line)
    elif kind == "Break":  # a disc with a crack through it, its halves pulled apart
        for side in (-1, 1):
            zig = np.array([[0, -130], [22, -60], [-22, 0], [22, 60], [0, 130]], float)
            half = Circle((x + 16 * side, y), 100, facecolor=TEXT, edgecolor="none")
            ax.add_patch(half)
            edge = zig + [x + 16 * side, y]
            far = x + 200 * side
            half.set_clip_path(plt.Polygon([*edge, (far, y + 130), (far, y - 130)], transform=ax.transData))
    else:
        for k, w in enumerate((190, 130, 70)):
            ax.plot([x - 95, x - 95 + w], [y - 65 + 65 * k] * 2, **(line | {"lw": 22}))
    text(ax, x, y + 235, kind, 44, weight="bold")


def scene5():
    steps = ["Check", "Break", "Rank"]
    for n in (1, 2, 3):
        fig, ax = canvas()
        for k, s in enumerate(steps[:n]):
            icon(ax, s, 440 + 520 * k, 490)
            if k:
                arrow(ax, (440 + 520 * k - 320, 490), (440 + 520 * k - 195, 490))
        save(fig, f"scene5_{n}_recipe_" + "_".join(steps[:n]).lower())

    for n in (3, 4):
        fig, ax = canvas()
        for k, name in enumerate(examples()):
            rgb, mask, color = square(name)
            picture(ax, overlay(rgb, mask, color), 90 + 445 * k, 320, 405, 405, r=24)
            text(ax, 292 + 445 * k, 785, name.capitalize(), 34, weight="bold")
        if n == 4:
            box(ax, 90 + 445 * 3, 320, 405, 405, face="none", edge=TEAL, lw=6, r=24, linestyle=(0, (5, 3)))
            text(ax, 292 + 445 * 3, 522, "?", 130, TEAL, "bold")
            text(ax, 292 + 445 * 3, 785, "Yours", 34, weight="bold")
        save(fig, f"scene5_{n + 1}_" + ("three_datasets" if n == 3 else "empty_fourth_tile"))

    fig, ax = canvas()
    text(ax, W / 2, 400, "The next one is yours.", 76, weight="bold")
    text(ax, W / 2, 580, LINK, 34)
    text(ax, W / 2, 700, NAMES, 40)
    save(fig, "scene5_6_end_card")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--scene", type=int, choices=range(6), action="append", help="only this scene, 0 = assets (repeatable)")
    args = ap.parse_args()
    for k in args.scene or range(6):
        [assets, scene1, scene2, scene3, scene4, scene5][k]()
    print(f"-> {OUT}")


if __name__ == "__main__":
    main()
