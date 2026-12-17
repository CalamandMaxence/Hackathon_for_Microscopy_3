"""Checks of hack.common.damage on synthetic cryo-ET masks. Run: uv run --with pytest pytest tests/test_damage.py"""

import numpy as np
from scipy import ndimage as ndi

from hack.common.damage import damage

SHAPE = (20, 96, 192)
FULL = np.ones((3, 3, 3), bool)


def ring(mask, cy, cx, r, z, thick=3):
    yy, xx = np.ogrid[:SHAPE[1], :SHAPE[2]]
    d = np.abs(np.hypot(yy - cy, xx - cx) - r) <= thick / 2
    mask[z] |= d
    return mask


def components(mask):
    return ndi.label(mask, FULL)[1]


def test_merge_joins_two_vesicles_not_a_speck():
    mask = ring(ring(np.zeros(SHAPE, bool), 48, 40, 12, slice(4, 12)), 48, 80, 12, slice(6, 14))
    mask[9, 48, 150] = True  # a speck, nearer to nothing but present
    mask[9, 20, 20:23] = True  # and a tiny fragment
    out = damage(mask, "merge_vesicles", 1, np.random.default_rng(0))
    lab, n = ndi.label(out, FULL)
    assert n == components(mask) - 1  # the two rings became one object
    assert lab[9, 48, 28] == lab[9, 48, 92] and lab[9, 48, 28] != lab[9, 48, 150]
    assert (out & ~mask)[:, :, 140:].sum() == 0 and (out & ~mask)[:, :30, :30].sum() == 0


def test_merge_needs_a_shared_slice():
    mask = ring(ring(np.zeros(SHAPE, bool), 48, 40, 12, slice(0, 8)), 48, 80, 12, slice(10, 18))
    out = damage(mask, "merge_vesicles", 4, np.random.default_rng(0))
    assert (out == mask).all()


def test_merge_each_vesicle_once():
    mask = np.zeros(SHAPE, bool)
    for cx in (25, 60, 95, 130, 165):
        ring(mask, 48, cx, 12, slice(5, 13))
    out = damage(mask, "merge_vesicles", 4, np.random.default_rng(1))
    assert components(out) == 3  # 5 vesicles, at most 2 disjoint pairs: 2 merged objects + 1 left alone
