"""Render SDF primitives into a pixel-art frame.

Five-tone cel ramps per material, ambient occlusion steps, far-side darkening,
separation lines where one body part overlaps another, and a 1 px outline.
Also produces a tangent-free normal map and per-pixel part / tag grids (for hitboxes)."""
import math
import numpy as np
from PIL import Image
from sdf import scene_dist, march, normals


def _hx(s):
    s = s.lstrip('#')
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))


# material -> (highlight, light, base, shadow, deep)
PAL = {
    'skin':    ('ffe7cc', 'ffd2ac', 'efb68d', 'c68a69', '93604a'),
    'skin_d':  ('efb68d', 'd99f7a', 'c68a69', '9c664e', '6e4334'),
    'lip':     ('c98472', 'b0705f', '985c4e', '7a4740', '5a3330'),
    'sclera':  ('ffffff', 'f7f4ee', 'e6e0d6', 'c2bbb0', '9a9389'),
    'iris':    ('ffffff', '3b3150', '241c32', '17111f', '0f0b15'),
    'hair':    ('77729a', '4a4562', '2d2a3a', '1c1925', '110f17'),
    'brow':    ('2d2a3a', '211e2b', '1c1925', '141219', '0e0c12'),
    'band':    ('fcf9f2', 'eee8d8', 'd8cfba', 'aaa08a', '7a715f'),
    'band_d':  ('e6dfcd', 'd0c7b1', 'b4aa94', '8c826e', '645c4d'),
    'shirt':   ('fcf9f2', 'eee8d8', 'd8cfba', 'aaa08a', '7a715f'),
    'shirt_d': ('e6dfcd', 'd0c7b1', 'b4aa94', '8c826e', '645c4d'),
    'wrap':    ('f8f4ea', 'e6dfcd', 'cfc6b0', 'a1977f', '736b59'),
    'wrap_d':  ('d6cdb6', 'c0b69e', 'a59b84', '7f7663', '5c5547'),
    'scarf':   ('ff9089', 'f6555b', 'd8303b', '9b1d2b', '62111d'),
    'scarf_d': ('f0646a', 'd83a44', 'b52633', '7f1825', '520e18'),
    'jacket':  ('6e7cc2', '4c599e', '343e76', '232a53', '151938'),
    'jacket_t': ('8a97d6', '6170b4', '465292', '2f3868', '1c2146'),
    'cuff':    ('4c599e', '343e76', '262e5a', '1a2042', '10142c'),
    'pants':   ('6f6f86', '515164', '3b3b4a', '282833', '18181f'),
    'pants_d': ('5a5a6e', '434354', '30303d', '20202a', '131319'),
    'boot':    ('c88d5c', 'a26e45', '7d5335', '573824', '392417'),
    'strap':   ('6e4630', '573824', '432a1b', '301d12', '20130c'),
    'sole':    ('5c3c27', '462d1d', '352217', '261810', '1a100b'),
    'grip':    ('94603f', '704731', '533420', '382214', '23150d'),
    'gold':    ('fff3b4', 'ffd76c', 'e2aa40', 'a6752b', '6c4b19'),
    'steel':   ('ffffff', 'e7eef5', 'b8c4d0', '7f8d9b', '525e6b'),
    'fuller':  ('c4ceda', 'a3afbd', '8896a6', '667483', '48535f'),
}
PAL_RGB = {k: [_hx(c) for c in v] for k, v in PAL.items()}
OUTLINE = _hx('120e19')
LIGHT = np.array([0.40, 0.78, 0.48])
LIGHT = LIGHT / np.linalg.norm(LIGHT)


class Frame:
    def __init__(self, W, H):
        self.rgba = np.zeros((H, W, 4), np.uint8)
        self.normal = np.zeros((H, W, 4), np.uint8)
        self.depth = np.full((H, W), -1e9)
        self.tag = np.full((H, W), '', dtype=object)
        self.part = np.full((H, W), '', dtype=object)
        self.W, self.H = W, H

    def image(self):
        return Image.fromarray(self.rgba, 'RGBA')

    def normal_image(self):
        return Image.fromarray(self.normal, 'RGBA')


def render(prims, W, H, ox, oy, scale, outline=True):
    """ox, oy: pixel position of the world origin (feet); scale: pixels per body unit."""
    fr = Frame(W, H)
    lo = np.min([p.bbox()[0] for p in prims], axis=0)
    hi = np.max([p.bbox()[1] for p in prims], axis=0)
    i0 = max(0, int(math.floor(ox + lo[0] * scale)) - 1)
    i1 = min(W, int(math.ceil(ox + hi[0] * scale)) + 2)
    j0 = max(0, int(math.floor(oy - hi[1] * scale)) - 1)
    j1 = min(H, int(math.ceil(oy - lo[1] * scale)) + 2)
    if i1 <= i0 or j1 <= j0:
        return fr
    jj, ii = np.mgrid[j0:j1, i0:i1]
    ii = ii.ravel(); jj = jj.ravel()
    xs = (ii + 0.5 - ox) / scale
    ys = (oy - (jj + 0.5)) / scale
    hit, z = march(prims, xs, ys, z0=hi[2] + 2.0, z1=lo[2] - 2.0, steps=110, eps=0.05)
    if not hit.any():
        return fr
    ii, jj, xs, ys, z = ii[hit], jj[hit], xs[hit], ys[hit], z[hit]
    P = np.stack([xs, ys, z], axis=1)
    _, pid = scene_dist(prims, P, want_id=True)
    nrm = normals(prims, P, e=0.12)
    ndl = nrm @ LIGHT
    tone = np.select([ndl > 0.80, ndl > 0.50, ndl > 0.12, ndl > -0.30], [0, 1, 2, 3], 4)
    # ambient occlusion: crevices (armpits, under the scarf, between the legs) go a step darker
    occ = np.zeros(len(P))
    for k in (2.5, 5.0):
        d = scene_dist(prims, P + nrm * k)
        occ += np.clip((k - d) / k, 0, 1)
    tone = tone + (occ > 0.55).astype(int)
    mats = np.empty(len(P), dtype=object)
    far = np.zeros(len(P), dtype=bool)
    tags = np.empty(len(P), dtype=object)
    parts = np.empty(len(P), dtype=object)
    for k in np.unique(pid):
        m = pid == k
        pr = prims[k]
        mats[m] = pr.matfn(pr, P[m]) if pr.matfn is not None else pr.mat
        far[m] = pr.far
        tags[m] = pr.tag
        parts[m] = pr.part
    tone = tone + far.astype(int)
    # polished metal keeps a crisp highlight; the eye highlight is a fixed pixel
    shiny = np.isin(mats, ['steel', 'gold'])
    tone = np.where(shiny & (ndl > 0.72), 0, tone)
    tone = np.minimum(tone, 4)
    for n_, (i, j) in enumerate(zip(ii, jj)):
        fr.rgba[j, i, :3] = PAL_RGB[mats[n_]][tone[n_]]
    fr.rgba[jj, ii, 3] = 255
    fr.depth[jj, ii] = z
    fr.tag[jj, ii] = tags
    fr.part[jj, ii] = parts
    fr.normal[jj, ii, 0] = ((nrm[:, 0] * 0.5 + 0.5) * 255).astype(np.uint8)
    fr.normal[jj, ii, 1] = ((nrm[:, 1] * 0.5 + 0.5) * 255).astype(np.uint8)
    fr.normal[jj, ii, 2] = ((nrm[:, 2] * 0.5 + 0.5) * 255).astype(np.uint8)
    fr.normal[jj, ii, 3] = 255
    mat_grid = np.full((H, W), None, dtype=object)
    mat_grid[jj, ii] = mats
    fr.mat = mat_grid
    _inner_lines(fr, mat_grid, fr.part)
    _despeckle(fr, mat_grid)
    if outline:
        _outline(fr)
    return fr


def _shift(arr, dj, di, fill):
    H, W = arr.shape[:2]
    out = np.full(arr.shape, fill, dtype=arr.dtype)
    sj0, sj1 = max(0, dj), H + min(0, dj)
    si0, si1 = max(0, di), W + min(0, di)
    out[sj0 - dj:sj1 - dj, si0 - di:si1 - di] = arr[sj0:sj1, si0:si1]
    return out


def _inner_lines(fr, mat_grid, part_grid, thr_part=2.2, thr_same=10.0):
    """Darken the far side of a depth step so overlapping parts separate cleanly."""
    a = fr.rgba[:, :, 3] > 0
    out = fr.rgba.copy()
    for dj, di in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        nb_depth = _shift(fr.depth, dj, di, -1e9)
        nb_part = _shift(part_grid, dj, di, '')
        diff = nb_depth - fr.depth
        step = a & (((diff > thr_part) & (nb_part != part_grid) & (nb_part != '')) | (diff > thr_same))
        js, is_ = np.nonzero(step)
        for j, i in zip(js, is_):
            m = mat_grid[j, i]
            if m is None or m in ('iris', 'sclera'):
                continue
            out[j, i, :3] = PAL_RGB[m][4]
    fr.rgba = out


def _despeckle(fr, mat_grid):
    """Remove lone pixels whose colour differs from all four neighbours of the same material
    (toon banding noise); keeps intentional details on other materials."""
    rgb = fr.rgba[:, :, :3].astype(np.int32)
    key = rgb[:, :, 0] * 65536 + rgb[:, :, 1] * 256 + rgb[:, :, 2]
    a = fr.rgba[:, :, 3] > 0
    nbs = [_shift(key, dj, di, -1) for dj, di in ((0, 1), (0, -1), (1, 0), (-1, 0))]
    mats = [_shift(mat_grid, dj, di, None) for dj, di in ((0, 1), (0, -1), (1, 0), (-1, 0))]
    lone = a.copy()
    for nb, mt in zip(nbs, mats):
        lone &= (nb != key) & (mt == mat_grid)
    js, is_ = np.nonzero(lone)
    for j, i in zip(js, is_):
        if mat_grid[j, i] in ('iris', 'sclera', 'lip', 'brow'):
            continue
        # take the most common neighbour colour
        vals = [nb[j, i] for nb in nbs if nb[j, i] >= 0]
        if not vals:
            continue
        v = max(set(vals), key=vals.count)
        fr.rgba[j, i, :3] = (v >> 16, (v >> 8) & 255, v & 255)


def _outline(fr):
    a = fr.rgba[:, :, 3] > 0
    edge = np.zeros_like(a)
    edge[1:, :] |= a[:-1, :]
    edge[:-1, :] |= a[1:, :]
    edge[:, 1:] |= a[:, :-1]
    edge[:, :-1] |= a[:, 1:]
    edge &= ~a
    fr.rgba[edge, :3] = OUTLINE
    fr.rgba[edge, 3] = 255
    fr.tag[edge] = 'outline'
