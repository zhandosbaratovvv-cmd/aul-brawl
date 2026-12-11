"""Shared pixel-art helpers: palette, canvas with primitives, auto shading, outline, atlas packer."""
import json
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw


def hx(s, a=255):
    s = s.lstrip('#')
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16), a)


# ---------------------------------------------------------------- palette
P = {k: hx(v) for k, v in {
    'out': '1b1424', 'black': '0e0a14', 'white': 'fbf5ef', 'shadow': '2b2236',
    'skin': 'f2c39b', 'skin_d': 'c98b6b', 'skin_l': 'ffe2c4',
    'hair': '6b3e26', 'hair_d': '4a2818', 'hair_l': '8f5a36',
    'tunic': '2f8f9d', 'tunic_d': '1f5f73', 'tunic_l': '56c2c4',
    'scarf': 'e8743b', 'scarf_d': 'b34a2a', 'scarf_l': 'ffa75e',
    'pants': '4b4e6d', 'pants_d': '33354d',
    'boot': '6e4630', 'boot_d': '4a2d1f',
    'steel': 'c7d1dc', 'steel_d': '8b97a8', 'steel_dd': '5d6577', 'steel_l': 'eef4fa',
    'gold': 'f6c453', 'gold_d': 'c98a2b', 'gold_l': 'fff0a0',
    'wood': '8a5a35', 'wood_d': '5e3b23', 'wood_l': 'b07a4a',
    'leaf': '6fbf4a', 'leaf_d': '3f8f3a', 'leaf_dd': '2a6030', 'leaf_l': 'a6e06a',
    'dirt': '8b5a3c', 'dirt_d': '6b4230', 'dirt_dd': '4a2c22', 'dirt_l': 'a9744e',
    'stone': '8c8a99', 'stone_d': '646273', 'stone_dd': '45434f', 'stone_l': 'b4b2c2',
    'rock': '4d4566', 'rock_d': '3a3350', 'rock_dd': '2a2440', 'rock_l': '6a5f88',
    'cyan': '5fe0e8', 'cyan_d': '2aa3c4', 'cyan_l': 'c8fbff',
    'pink': 'e86fb5', 'pink_d': 'a8407e',
    'brick': '6b6577', 'brick_d': '514c5e', 'brick_dd': '3b3746', 'brick_l': '8a8496',
    'red': 'd1424f', 'red_d': 'a3283b', 'red_dd': '6e1a2c', 'red_l': 'ff7a6e',
    'purple': '8e4fc9', 'purple_d': '5d2f8f', 'purple_dd': '3a1d5c', 'purple_l': 'c08cf0',
    'blue': '3f6fd9', 'blue_d': '2a4a9e', 'blue_l': '7fa8ff',
    'green': '4fc95a', 'green_d': '2e8a3d', 'green_l': '9bf08a',
    'orange': 'f08a2e', 'orange_d': 'b85a1a', 'orange_l': 'ffc070',
    'yellow': 'ffe14d', 'bone': 'e8e0c8', 'bone_d': 'b3a888', 'bone_dd': '7d745c',
    'slime': '6fd35a', 'slime_d': '3b9a3f', 'slime_l': 'b8f59a',
    'ghost': 'b8e8f0', 'ghost_d': '6fa8c8',
    'fire': 'ff9a3c', 'fire_l': 'ffe08a', 'fire_d': 'd9461f',
}.items()}

RARITY = [hx('b8b8c0'), hx('4f9dff'), hx('b65cff'), hx('ff9a2e')]


def darker(c, f=0.7):
    return (int(c[0] * f), int(c[1] * f), int(c[2] * f), c[3])


def lighter(c, f=0.35):
    return (int(c[0] + (255 - c[0]) * f), int(c[1] + (255 - c[1]) * f), int(c[2] + (255 - c[2]) * f), c[3])


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(4))


# ---------------------------------------------------------------- canvas
class Spr:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.img = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)

    @staticmethod
    def of(img):
        s = Spr(img.width, img.height)
        s.img = img.convert('RGBA')
        s.d = ImageDraw.Draw(s.img)
        return s

    def copy(self):
        return Spr.of(self.img.copy())

    def px(self, x, y, c):
        x, y = int(round(x)), int(round(y))
        if 0 <= x < self.w and 0 <= y < self.h:
            self.img.putpixel((x, y), c)

    def get(self, x, y):
        if 0 <= x < self.w and 0 <= y < self.h:
            return self.img.getpixel((x, y))
        return (0, 0, 0, 0)

    def rect(self, x, y, w, h, c):
        if w <= 0 or h <= 0:
            return
        x, y = int(round(x)), int(round(y))
        self.d.rectangle([x, y, x + int(w) - 1, y + int(h) - 1], fill=c)

    def ellipse(self, cx, cy, rx, ry, c):
        self.d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=c)

    def poly(self, pts, c):
        self.d.polygon([(round(x), round(y)) for x, y in pts], fill=c)

    def line(self, x0, y0, x1, y1, c, t=1):
        """Thick pixel line: stamps a t x t square along a bresenham path."""
        x0, y0, x1, y1 = int(round(x0)), int(round(y0)), int(round(x1)), int(round(y1))
        dx, dy = abs(x1 - x0), -abs(y1 - y0)
        sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
        err = dx + dy
        o = (t - 1) // 2
        while True:
            if t == 1:
                self.px(x0, y0, c)
            else:
                self.rect(x0 - o, y0 - o, t, t, c)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    def paste(self, other, x=0, y=0):
        o = other.img if isinstance(other, Spr) else other
        self.img.alpha_composite(o, (int(x), int(y)))

    def arr(self):
        return np.array(self.img)

    def set_arr(self, a):
        self.img = Image.fromarray(a.astype(np.uint8), 'RGBA')
        self.d = ImageDraw.Draw(self.img)

    def shade(self, light, dark, depth=1, light_depth=1):
        """Auto-shade every opaque pixel: lit from the top-left, shadowed to the bottom-right."""
        a = self.arr()
        op = a[:, :, 3] > 0
        h, w = op.shape

        def shifted(dx, dy):
            s = np.zeros_like(op)
            ys = slice(max(0, dy), h + min(0, dy))
            yd = slice(max(0, -dy), h + min(0, -dy))
            xs = slice(max(0, dx), w + min(0, dx))
            xd = slice(max(0, -dx), w + min(0, -dx))
            s[yd, xd] = op[ys, xs]
            return s

        dk = np.zeros_like(op)
        for k in range(1, depth + 1):
            dk |= ~shifted(k, 0) | ~shifted(0, k)
        lt = np.zeros_like(op)
        for k in range(1, light_depth + 1):
            lt |= ~shifted(-k, 0) | ~shifted(0, -k)
        dmask = op & dk
        lmask = op & lt & ~dmask
        if dark is not None:
            a[dmask] = dark
        if light is not None:
            a[lmask] = light
        self.set_arr(a)
        return self

    def outline(self, c=None, diagonal=False):
        c = c or P['out']
        a = self.arr()
        op = a[:, :, 3] > 40
        n = np.zeros_like(op)
        n[1:, :] |= op[:-1, :]
        n[:-1, :] |= op[1:, :]
        n[:, 1:] |= op[:, :-1]
        n[:, :-1] |= op[:, 1:]
        if diagonal:
            n[1:, 1:] |= op[:-1, :-1]
            n[:-1, :-1] |= op[1:, 1:]
            n[1:, :-1] |= op[:-1, 1:]
            n[:-1, 1:] |= op[1:, :-1]
        m = n & ~op
        a[m] = c
        self.set_arr(a)
        return self

    def flip(self):
        return Spr.of(self.img.transpose(Image.FLIP_LEFT_RIGHT))

    def rotate(self, deg, cx, cy):
        return Spr.of(self.img.rotate(deg, resample=Image.NEAREST, center=(cx, cy)))

    def tint(self, c, amount):
        a = self.arr().astype(np.float32)
        for i in range(3):
            a[:, :, i] = a[:, :, i] * (1 - amount) + c[i] * amount
        self.set_arr(a)
        return self

    def alpha(self, f):
        a = self.arr().astype(np.float32)
        a[:, :, 3] *= f
        self.set_arr(a)
        return self

    def dither_rect(self, x, y, w, h, c, phase=0):
        for yy in range(int(y), int(y + h)):
            for xx in range(int(x), int(x + w)):
                if (xx + yy + phase) % 2 == 0:
                    self.px(xx, yy, c)


def layer(w, h, fn, base, light=None, dark=None, depth=1):
    """Draw a part on its own layer with fn(spr, color), then auto-shade it."""
    s = Spr(w, h)
    fn(s, base)
    if light or dark:
        s.shade(light, dark, depth)
    return s


# ---------------------------------------------------------------- atlas
class Atlas:
    """Collects named frame lists, packs them with a shelf packer and writes png + json."""

    def __init__(self):
        self.anims = {}   # name -> list of (Spr, (ox, oy))  origin = anchor point in the frame

    def add(self, name, frames, origin=None):
        if isinstance(frames, Spr):
            frames = [frames]
        if origin is None:
            origin = (frames[0].w / 2, 0)
        self.anims[name] = [(f, origin) for f in frames]

    def pack(self, path_png, path_json, size=2048):
        items = []
        for name, frames in self.anims.items():
            for i, (f, org) in enumerate(frames):
                items.append((name, i, f, org))
        items.sort(key=lambda t: (-t[2].h, -t[2].w))
        sheet = Image.new('RGBA', (size, size), (0, 0, 0, 0))
        x = y = 0
        shelf = 0
        pad = 2
        meta = {}
        for name, i, f, org in items:
            if x + f.w + pad > size:
                x = 0
                y += shelf + pad
                shelf = 0
            if y + f.h > size:
                raise RuntimeError('atlas overflow')
            # extrude 1px border to avoid bleeding
            sheet.alpha_composite(f.img, (x + 1, y + 1))
            meta.setdefault(name, []).append((i, [x + 1, y + 1, f.w, f.h, org[0], org[1]]))
            x += f.w + pad
            shelf = max(shelf, f.h + 2)
        used_h = y + shelf + 2
        h2 = 1
        while h2 < used_h:
            h2 *= 2
        sheet = sheet.crop((0, 0, size, h2))
        sheet.save(path_png, optimize=True)
        out = {k: [r for _, r in sorted(v)] for k, v in meta.items()}
        with open(path_json, 'w') as fp:
            json.dump(out, fp, separators=(',', ':'))
        return sheet.size


def rng(seed):
    return random.Random(seed)


def periodic_noise(width, seed, octaves=((1, 1.0), (2, 0.5), (3, 0.35), (5, 0.2), (8, 0.12), (13, 0.06))):
    """1-D noise that tiles exactly over `width` (sum of integer-period sines)."""
    r = rng(seed)
    xs = np.arange(width)
    v = np.zeros(width)
    for per, amp in octaves:
        ph = r.random() * math.tau
        v += amp * np.sin(xs / width * math.tau * per + ph)
    v -= v.min()
    v /= max(1e-6, v.max())
    return v
