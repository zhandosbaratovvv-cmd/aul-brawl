"""Tiny vectorised signed-distance toolkit: primitives, ray marching, normals.

Coordinates: x forward (the hero faces +x), y up, z toward the camera.  Units are
centimetre-like body units; the renderer maps them to pixels.  Rays are orthographic,
cast along -z, so the image is a pure side view the way 3D-to-2D sprite pipelines render.
"""
import numpy as np


def rot_z(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]], dtype=np.float64)


def rot_y(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]], dtype=np.float64)


def rot_x(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]], dtype=np.float64)


def v3(x, y, z=0.0):
    return np.array([x, y, z], dtype=np.float64)


# ---------------------------------------------------------------- primitives
# Each primitive is an object with .dist(P) -> (N,), .bbox() -> (lo, hi), .mat, .local(P)

class Prim:
    mat = 'skin'
    far = False          # far-side limb: rendered a step darker for depth separation
    tag = 'body'         # body / hair / cloth / weapon / fx  (used for hurtboxes)
    part = 'body'        # body part, used to draw separation lines between overlapping parts

    def local(self, P):
        return P


class Capsule(Prim):
    """Round cone between a (radius r1) and b (radius r2); r1 == r2 gives a capsule."""

    def __init__(self, a, b, r1, r2=None, mat='skin', far=False, tag='body', matfn=None):
        self.a = np.asarray(a, float)
        self.b = np.asarray(b, float)
        self.r1 = float(r1)
        self.r2 = float(r1 if r2 is None else r2)
        self.mat, self.far, self.tag, self.matfn = mat, far, tag, matfn

    def dist(self, P):
        a, b, r1, r2 = self.a, self.b, self.r1, self.r2
        ba = b - a
        l2 = ba @ ba
        if l2 < 1e-9:
            return np.linalg.norm(P - a, axis=1) - max(r1, r2)
        rr = r1 - r2
        a2 = l2 - rr * rr
        il2 = 1.0 / l2
        pa = P - a
        y = pa @ ba
        z = y - l2
        q = pa * l2 - y[:, None] * ba
        x2 = np.einsum('ij,ij->i', q, q)
        y2 = y * y * l2
        z2 = z * z * l2
        k = np.sign(rr) * rr * rr * x2
        d_end = np.sqrt(x2 + z2) * il2 - r2
        d_start = np.sqrt(x2 + y2) * il2 - r1
        d_mid = (np.sqrt(np.maximum(x2 * a2 * il2, 0)) + y * rr) * il2 - r1
        return np.where(np.sign(z) * a2 * z2 > k, d_end, np.where(np.sign(y) * a2 * y2 < k, d_start, d_mid))

    def t_along(self, P):
        ba = self.b - self.a
        return np.clip(((P - self.a) @ ba) / max(ba @ ba, 1e-9), 0, 1)

    def bbox(self):
        r = max(self.r1, self.r2)
        return np.minimum(self.a, self.b) - r, np.maximum(self.a, self.b) + r


class Ellipsoid(Prim):
    def __init__(self, c, rad, R=None, mat='skin', far=False, tag='body', matfn=None):
        self.c = np.asarray(c, float)
        self.rad = np.asarray(rad, float)
        self.R = np.eye(3) if R is None else np.asarray(R, float)
        self.mat, self.far, self.tag, self.matfn = mat, far, tag, matfn

    def local(self, P):
        return (P - self.c) @ self.R

    def dist(self, P):
        q = self.local(P)
        k0 = np.linalg.norm(q / self.rad, axis=1)
        k1 = np.linalg.norm(q / (self.rad * self.rad), axis=1)
        return k0 * (k0 - 1.0) / np.maximum(k1, 1e-9)

    def bbox(self):
        r = np.max(self.rad)
        return self.c - r, self.c + r


class RoundBox(Prim):
    def __init__(self, c, half, R=None, r=0.5, mat='boot', far=False, tag='body', matfn=None):
        self.c = np.asarray(c, float)
        self.half = np.asarray(half, float)
        self.R = np.eye(3) if R is None else np.asarray(R, float)
        self.r = r
        self.mat, self.far, self.tag, self.matfn = mat, far, tag, matfn

    def local(self, P):
        return (P - self.c) @ self.R

    def dist(self, P):
        q = np.abs(self.local(P)) - self.half
        outside = np.linalg.norm(np.maximum(q, 0), axis=1)
        inside = np.minimum(np.max(q, axis=1), 0)
        return outside + inside - self.r

    def bbox(self):
        r = np.linalg.norm(self.half) + self.r
        return self.c - r, self.c + r


class Torus(Prim):
    """Ring around the local y axis (R gives the ring's orientation)."""

    def __init__(self, c, major, minor, R=None, mat='scarf', far=False, tag='cloth', matfn=None, squash=1.0):
        self.c = np.asarray(c, float)
        self.major, self.minor = major, minor
        self.R = np.eye(3) if R is None else np.asarray(R, float)
        self.squash = squash
        self.mat, self.far, self.tag, self.matfn = mat, far, tag, matfn

    def local(self, P):
        return (P - self.c) @ self.R

    def dist(self, P):
        q = self.local(P)
        qxz = np.sqrt(q[:, 0] ** 2 + q[:, 2] ** 2) - self.major
        return np.sqrt(qxz ** 2 + (q[:, 1] / self.squash) ** 2) - self.minor

    def bbox(self):
        r = self.major + self.minor * max(1, self.squash)
        return self.c - r, self.c + r


class Cut(Prim):
    """A primitive with everything on the positive side of a plane removed.
    The plane lives in the frame given by origin / R (world axes by default)."""

    def __init__(self, base, plane_n, plane_d, origin=None, R=None):
        self.base = base
        self.n = np.asarray(plane_n, float)
        self.d = plane_d
        self.o = np.zeros(3) if origin is None else np.asarray(origin, float)
        self.Rc = np.eye(3) if R is None else np.asarray(R, float)
        self.mat, self.far, self.tag, self.matfn = base.mat, base.far, base.tag, base.matfn

    def local(self, P):
        return self.base.local(P)

    def dist(self, P):
        q = (P - self.o) @ self.Rc
        return np.maximum(self.base.dist(P), q @ self.n - self.d)

    def bbox(self):
        return self.base.bbox()


class Shell(Prim):
    """Hollow version of a primitive (cloth), thickness th."""

    def __init__(self, base, th):
        self.base, self.th = base, th
        self.mat, self.far, self.tag, self.matfn = base.mat, base.far, base.tag, base.matfn

    def local(self, P):
        return self.base.local(P)

    def dist(self, P):
        return np.abs(self.base.dist(P)) - self.th

    def bbox(self):
        return self.base.bbox()


# ---------------------------------------------------------------- scene evaluation

def scene_dist(prims, P, want_id=False):
    best = np.full(len(P), 1e9)
    bid = np.zeros(len(P), dtype=np.int32) if want_id else None
    for i, pr in enumerate(prims):
        d = pr.dist(P)
        if want_id:
            m = d < best
            bid[m] = i
        best = np.minimum(best, d)
    return (best, bid) if want_id else best


def march(prims, xs, ys, z0, z1, steps=72, eps=0.12):
    """Orthographic rays at (xs, ys) from z0 toward z1 (< z0).  Returns hit mask, z of the hit."""
    n = len(xs)
    z = np.full(n, z0, dtype=np.float64)
    alive = np.ones(n, dtype=bool)
    hit = np.zeros(n, dtype=bool)
    for _ in range(steps):
        idx = np.nonzero(alive)[0]
        if len(idx) == 0:
            break
        P = np.stack([xs[idx], ys[idx], z[idx]], axis=1)
        d = scene_dist(prims, P)
        h = d < eps
        hit[idx[h]] = True
        alive[idx[h]] = False
        step = np.maximum(d, eps * 0.5)
        z[idx] -= np.where(h, 0, step)
        gone = z[idx] < z1
        alive[idx[gone]] = False
    return hit, z


def normals(prims, P, e=0.15):
    ex = np.array([e, 0, 0]); ey = np.array([0, e, 0]); ez = np.array([0, 0, e])
    nx = scene_dist(prims, P + ex) - scene_dist(prims, P - ex)
    ny = scene_dist(prims, P + ey) - scene_dist(prims, P - ey)
    nz = scene_dist(prims, P + ez) - scene_dist(prims, P - ez)
    n = np.stack([nx, ny, nz], axis=1)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)


# ---------------------------------------------------------------- rigid transforms (rolls, flips)

def transform_prim(pr, R, pivot, offset):
    """Rotate a primitive by R about pivot, then move it by offset (in place)."""
    def pt(v):
        return (R @ (np.asarray(v, float) - pivot)) + pivot + offset
    if isinstance(pr, Capsule):
        pr.a, pr.b = pt(pr.a), pt(pr.b)
    elif isinstance(pr, (Ellipsoid, RoundBox, Torus)):
        pr.c = pt(pr.c)
        pr.R = R @ pr.R
    elif isinstance(pr, Cut):
        transform_prim(pr.base, R, pivot, offset)
        pr.o = pt(pr.o)
        pr.Rc = R @ pr.Rc
    elif isinstance(pr, Shell):
        transform_prim(pr.base, R, pivot, offset)
    return pr


def transform_all(prims, R, pivot, offset=(0, 0, 0)):
    pivot = np.asarray(pivot, float)
    offset = np.asarray(offset, float)
    for pr in prims:
        transform_prim(pr, R, pivot, offset)
    return prims
