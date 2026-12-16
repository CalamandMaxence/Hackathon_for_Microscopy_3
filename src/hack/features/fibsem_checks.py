"""Checks of one FIB-SEM label against the layout every lamella image follows (T011, checks 1-4).

The layout (notebook 06): a vertical window of vacuum, bridged by the lamella, with the GIS as a thin strip on the
lamella's front edge, and background (bulk material) on both sides. Each check looks at one label, never at the
other labels of the image, and returns a `CheckResult`:
- `values`: named features, lengths in nm and areas in nm^2, so images of different pixel sizes compare;
- `map`: float32, same shape as the label, 0 where the label looks fine and 1 on suspect pixels.

`regions(map, pixel_nm)` turns a map into the review list: connected suspect pixels, largest first.
Checks 1-4 read the label only; `image` is accepted so that every check has the same signature.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import ndimage as ndi

from hack.features.fibsem import BACKGROUND, CRACK, GIS, LAMELLA, VACUUM

EIGHT = ndi.generate_binary_structure(2, 2)


@dataclass
class CheckResult:
    values: dict[str, float]
    map: np.ndarray  # float32 (H, W), 0 = fine


def _pieces(mask: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """8-connected pieces of `mask`: label image and the size of each piece (index 0 = piece 1)."""
    lab, n = ndi.label(mask, structure=EIGHT)
    return lab, np.bincount(lab.ravel(), minlength=n + 1)[1:]


# --- check 1 -------------------------------------------------------------------------------------------------------

_NAMES = {BACKGROUND: "bg", GIS: "gis", LAMELLA: "lam", CRACK: "crack", VACUUM: "vac"}
FORBIDDEN_PAIRS = [(CRACK, BACKGROUND)]


def forbidden_neighbours(label: np.ndarray, image: np.ndarray | None, pixel_nm: float) -> CheckResult:
    """Boundary length (nm) between classes that should never touch: a crack lies inside the lamella, so it cannot
    meet the bulk material. Every other pair occurs in real lamellae (notebook 06, section 6)."""
    out = np.zeros(label.shape, np.float32)
    values = {}
    for a, b in FORBIDDEN_PAIRS:
        n = 0
        for axis in (0, 1):
            x = np.moveaxis(label, axis, 0)
            m = np.moveaxis(out, axis, 0)
            hit = ((x[:-1] == a) & (x[1:] == b)) | ((x[:-1] == b) & (x[1:] == a))
            n += int(hit.sum())
            m[:-1][hit] = 1
            m[1:][hit] = 1
        values[f"forbid_{_NAMES[a]}_{_NAMES[b]}_nm"] = n * pixel_nm
    return CheckResult(values, out)



# --- checks 2 and 3 ------------------------------------------------------------------------------------------------

def _main_object(label: np.ndarray) -> np.ndarray:
    """The largest 8-connected piece of lamella, GIS and crack together."""
    lab, sizes = _pieces(np.isin(label, [LAMELLA, GIS, CRACK]))
    if sizes.size == 0:
        return np.zeros(label.shape, bool)
    return lab == 1 + int(sizes.argmax())


def cracks_outside(label: np.ndarray, image: np.ndarray | None, pixel_nm: float) -> CheckResult:
    """Crack pixels outside the main lamella-GIS-crack object (nm^2 and pieces). A crack is a break in the lamella,
    so it must be part of that object; the FIB-SEM paper reclassifies the others as vacuum."""
    bad = (label == CRACK) & ~_main_object(label)
    _, sizes = _pieces(bad)
    return CheckResult({"crack_outside_nm2": float(bad.sum()) * pixel_nm**2, "crack_outside_pieces": float(sizes.size)},
                       bad.astype(np.float32))


def stray_pieces(label: np.ndarray, image: np.ndarray | None, pixel_nm: float, n_windows: int = 2) -> CheckResult:
    """Lamella or GIS outside the main object, and vacuum outside the `n_windows` largest vacuum pieces (the milled
    windows above and below the lamella), in nm^2 and pieces. Cracks outside are counted by `cracks_outside`."""
    stray_obj = np.isin(label, [LAMELLA, GIS]) & ~_main_object(label)
    _, obj_sizes = _pieces(stray_obj)
    vlab, vsizes = _pieces(label == VACUUM)
    keep = 1 + np.argsort(vsizes)[::-1][:n_windows]
    stray_vac = (vlab > 0) & ~np.isin(vlab, keep)
    px2 = pixel_nm**2
    values = {
        "stray_object_nm2": float(stray_obj.sum()) * px2,
        "stray_object_pieces": float(obj_sizes.size),
        "stray_vacuum_nm2": float(stray_vac.sum()) * px2,
        "stray_vacuum_pieces": float(max(vsizes.size - n_windows, 0)),
    }
    return CheckResult(values, (stray_obj | stray_vac).astype(np.float32))


# --- check 4 -------------------------------------------------------------------------------------------------------

# The four ways to turn a label so that its GIS lies below its lamella, with the way back.
_VIEWS = {
    "as is": (lambda x: x, lambda v: v),
    "flipped": (lambda x: x[::-1], lambda v: v[::-1]),
    "transposed": (lambda x: x.T, lambda v: v.T),
    "transposed, flipped": (lambda x: x.T[::-1], lambda v: v[::-1].T),
}


def orientation(label: np.ndarray) -> str:
    """The view of `_VIEWS` in which the lamella sits directly above the GIS most often (ties: "as is")."""
    def lam_over_gis(v: np.ndarray) -> int:
        return int(((v[:-1] == LAMELLA) & (v[1:] == GIS)).sum())

    counts = {name: lam_over_gis(fwd(label)) for name, (fwd, _) in _VIEWS.items()}
    return max(counts, key=lambda k: (counts[k], k == "as is"))


@dataclass
class Runs:
    """Runs of equal class down each column of a (H, W) array, in column-major order."""

    cls: np.ndarray
    start: np.ndarray  # flat index in the transposed array
    length: np.ndarray
    at_top: np.ndarray  # first run of its column
    at_bottom: np.ndarray  # last run of its column
    shape: tuple[int, int]

    def paint(self, flag: np.ndarray) -> np.ndarray:
        """A per-run boolean back to a (H, W) mask."""
        h, w = self.shape
        return np.repeat(flag, self.length).reshape(w, h).T


def _neighbours(r: Runs) -> tuple[np.ndarray, np.ndarray]:
    """Class of the run before and after each run in its column, -1 at the image edge."""
    prev_cls = np.r_[-1, r.cls[:-1]]
    next_cls = np.r_[r.cls[1:], -1]
    prev_cls[r.at_top] = -1
    next_cls[r.at_bottom] = -1
    return prev_cls, next_cls


def column_runs(x: np.ndarray) -> Runs:
    h, w = x.shape
    flat = np.ascontiguousarray(x.T).ravel()
    new = np.ones(flat.size, bool)
    new[1:] = flat[1:] != flat[:-1]
    new[::h] = True
    start = np.flatnonzero(new)
    length = np.diff(np.r_[start, flat.size])
    return Runs(flat[start].astype(np.int16), start, length, start % h == 0, (start + length) % h == 0, (h, w))


# Transitions down a column (after turning the label so that the GIS lies below the lamella) that break the
# sequence vacuum, lamella, GIS, vacuum. A crack may touch any window class: it can cross the whole lamella and its
# GIS (img_0015, where all four labels read vacuum, crack, vacuum down the crack). Only a crack below the GIS breaks
# the sequence; it is always the crack that is blamed.
ORDER_BREAKS = {"lam_over_vac": (LAMELLA, VACUUM), "vac_over_gis": (VACUUM, GIS), "gis_over_lam": (GIS, LAMELLA)}
WINDOW = [VACUUM, LAMELLA, GIS, CRACK]


def sequence(label: np.ndarray, image: np.ndarray | None, pixel_nm: float) -> CheckResult:
    """Does each column read vacuum, lamella, GIS, vacuum (background only at the ends)?

    The label is first turned so that its own GIS lies below its lamella. Three kinds of misfit:
    - background inside the window: background with window classes on all four sides along its column and its row,
      not vacuum on both sides along the column (img_0169: background over undetected lamella). Two kinds of
      background are left out as geometry rather than errors: background between vacuum above and vacuum below (the
      bulk at the ends of the lamella, where it is anchored and the walls of the window step inwards; kept as a value
      of its own), and strips along a wall, which have bulk material on one side of the row;
    - an order break between two runs (`ORDER_BREAKS`): the shorter run is blamed. A run that touches the image edge
      is cut by the frame, so its length says nothing and the other run is blamed;
    - a crack directly below the GIS, outside the lamella: the crack is blamed.
    Values: length of each break in nm (one pixel width per column), areas of background inside the window and of
    all misfits in nm^2, number of misfit regions and area of the largest. Map: the misfit pixels.
    """
    view = orientation(label)
    fwd, back = _VIEWS[view]
    v = np.ascontiguousarray(fwd(label))
    r = column_runs(v)
    prev_cls, next_cls = _neighbours(r)
    sandwiched = (r.cls == BACKGROUND) & np.isin(prev_cls, WINDOW) & np.isin(next_cls, WINDOW)
    anchor = sandwiched & (prev_cls == VACUUM) & (next_cls == VACUUM)
    rows = column_runs(np.ascontiguousarray(v.T))  # runs along the rows of v
    row_prev, row_next = _neighbours(rows)
    row_sandwiched = (rows.cls == BACKGROUND) & np.isin(row_prev, WINDOW) & np.isin(row_next, WINDOW)
    bg_inside = r.paint(sandwiched & ~anchor) & rows.paint(row_sandwiched).T

    blame = np.zeros(r.cls.size, bool)
    values = {}
    eff = np.where(r.at_top | r.at_bottom, np.iinfo(np.int64).max, r.length)  # edge runs are never the shorter
    for name, (up, down) in ORDER_BREAKS.items():
        i = np.flatnonzero((r.cls[:-1] == up) & (next_cls[:-1] == down))  # break between run i and run i + 1
        values[f"{name}_nm"] = i.size * pixel_nm
        upper_shorter = eff[i] <= eff[i + 1]
        blame[i[upper_shorter]] = True
        blame[i[~upper_shorter] + 1] = True
    i = np.flatnonzero((r.cls[:-1] == GIS) & (next_cls[:-1] == CRACK))
    values["crack_below_gis_nm"] = i.size * pixel_nm
    blame[i + 1] = True

    mis = back(r.paint(blame) | bg_inside)
    _, sizes = _pieces(mis)
    px2 = pixel_nm**2
    values |= {
        "bg_in_window_nm2": float(bg_inside.sum()) * px2,
        "bg_between_windows_nm2": float(r.paint(anchor).sum()) * px2,
        "misfit_nm2": float(mis.sum()) * px2,
        "misfit_regions": float(sizes.size),
        "misfit_largest_nm2": float(sizes.max() if sizes.size else 0) * px2,
        "turned": float(view != "as is"),
    }
    return CheckResult(values, np.ascontiguousarray(mis, dtype=np.float32))


# --- all checks and the review list ----------------------------------------------------------------------------------

LABEL_CHECKS = {
    "forbidden": forbidden_neighbours,
    "crack_out": cracks_outside,
    "stray": stray_pieces,
    "sequence": sequence,
}


def run_label_checks(label: np.ndarray, image: np.ndarray | None, pixel_nm: float) -> tuple[dict[str, float], dict]:
    """All of checks 1-4 on one label: the flat feature dict and the map of each check."""
    values, maps = {}, {}
    for name, check in LABEL_CHECKS.items():
        res = check(label, image, pixel_nm)
        values |= res.values
        maps[name] = res.map
    return values, maps


def regions(error_map: np.ndarray, pixel_nm: float, min_nm2: float = 0.0) -> pd.DataFrame:
    """Connected suspect pixels of a map, largest first: area in nm^2, centre and bounding box in pixels."""
    lab, sizes = _pieces(error_map > 0)
    if sizes.size == 0:
        return pd.DataFrame(columns=["area_nm2", "row", "col", "top", "left", "bottom", "right"])
    centres = ndi.center_of_mass(np.ones_like(lab), lab, np.arange(1, sizes.size + 1))
    boxes = ndi.find_objects(lab)
    df = pd.DataFrame({
        "area_nm2": sizes * pixel_nm**2,
        "row": [c[0] for c in centres], "col": [c[1] for c in centres],
        "top": [b[0].start for b in boxes], "left": [b[1].start for b in boxes],
        "bottom": [b[0].stop for b in boxes], "right": [b[1].stop for b in boxes],
    })
    return df[df.area_nm2 >= min_nm2].sort_values("area_nm2", ascending=False).reset_index(drop=True)
