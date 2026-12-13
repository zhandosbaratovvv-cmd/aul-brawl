"""Render every hero animation and write a game-ready package:

  hero_sheet.png     colour frames, one row per animation, trimmed
  hero_normals.png   matching normal-map frames (for dynamic lighting)
  hero.json          per-frame rects, pivots, hurtboxes, attack hitboxes, sockets; collision boxes; fps
  preview/*.gif      animated previews (plain and with hitbox overlay)

Pixel coordinates in hero.json are relative to the frame pivot (feet centre on the ground),
x to the right (the hero faces right), y up.

usage: python3 export.py OUT_DIR [height_px]
"""
import json
import math
import os
import sys
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from model import build                       # noqa: E402
from render import render                     # noqa: E402
from sdf import transform_all, rot_z, v3      # noqa: E402
import anim                                   # noqa: E402

HEIGHT_PX = 128
SCALE = HEIGHT_PX / 176.0
W, H = 460, 440
OX, OY = 230, 330
BODY_PARTS = {'head', 'face', 'torso', 'leg_n', 'leg_f'}
SMEAR = [(255, 255, 255), (214, 242, 255), (160, 214, 250)]


def px(p):
    return OX + p[0] * SCALE, OY - p[1] * SCALE


def render_frame(args):
    name, idx, fr = args
    pose = fr['pose']
    prims, info = build(pose)
    roll = fr.get('roll', 0.0)
    if roll:
        pivot = info['pelvis'] + v3(0, 8)
        transform_all(prims, rot_z(math.radians(roll)), pivot)
        R = rot_z(math.radians(roll))
        for k, v in list(info.items()):
            if isinstance(v, np.ndarray) and v.shape == (3,) and not k.endswith('fdir'):
                info[k] = R @ (v - pivot) + pivot
        if 'blade' in info:
            info['blade'] = tuple(R @ (b - pivot) + pivot for b in info['blade'])
    f = render(prims, W, H, OX, OY, SCALE)
    rgba, nrm, part = f.rgba, f.normal, f.part
    # ground contact: lowest body pixel sits on the ground line (row OY-1), minus flight height
    dy = 0
    if fr.get('ground') or 'air' in fr:
        mask = np.isin(part, list(BODY_PARTS | {'arm_n', 'arm_f', 'hair', 'band'})) if roll else np.isin(part, ['leg_n', 'leg_f'])
        rows = np.nonzero(mask.any(axis=1))[0]
        if len(rows):
            low = rows.max() + 1                     # +1: the outline row under the soles
            dy = (OY - 1) - low - int(round(fr.get('air', 0.0) * SCALE * 1.0))
    if dy:
        rgba = np.roll(rgba, dy, axis=0)
        nrm = np.roll(nrm, dy, axis=0)
        part = np.roll(part, dy, axis=0)
        if dy > 0:
            rgba[:dy] = 0; nrm[:dy] = 0; part[:dy] = ''
        else:
            rgba[dy:] = 0; nrm[dy:] = 0; part[dy:] = ''
    shift = v3(0, -dy / SCALE)
    out = {'name': name, 'idx': idx}
    # weapon smear: a crescent between the previous and current blade angle, behind the blade
    smear_px = None
    if fr.get('smear') and 'blade' in info:
        guard, tip = (b + shift for b in info['blade'])
        hand = info['near_hand'] + shift
        a0, a1 = fr['smear']
        smear_px = _smear(rgba, part, px(hand), np.linalg.norm(guard - hand) * SCALE,
                          np.linalg.norm(tip - hand) * SCALE + 2.5, a0, a1)
    a = rgba[:, :, 3] > 0
    if not a.any():
        out.update(img=None)
        return out
    out['rgba'] = rgba
    out['nrm'] = nrm
    # hurtbox: as wide as the head and torso (legs swinging out do not stretch it),
    # from the lowest foot to the top of the head; hair spikes, cloth and the weapon excluded
    core = np.isin(part, ['head', 'face', 'torso'])
    body = np.isin(part, list(BODY_PARTS))
    cb, bb = _box(core), _box(body)
    if cb and bb:
        out['hurt'] = [cb[0] - 1, bb[1], cb[2] + 2, bb[1] + bb[3] - bb[1]]
    else:
        out['hurt'] = bb
    wb = part == 'weapon'
    if fr.get('active'):
        m = wb.copy()
        if smear_px is not None:
            m |= smear_px
        out['hit'] = _box(m)
    else:
        out['hit'] = None
    if 'blade' in info:
        g, t = (b + shift for b in info['blade'])
        out['socket'] = {'hand': _rel(px(info['near_hand'] + shift)), 'blade_base': _rel(px(g)), 'blade_tip': _rel(px(t))}
    if fr.get('ledge'):
        hands = [(info['near_hand'] + shift), (info['far_hand'] + shift)]
        top = max(h_[1] for h_ in hands)
        out['ledge'] = _rel(px(v3(max(h_[0] for h_ in hands), top)))
    return out


def _rel(p):
    return [round(p[0] - OX, 1), round(OY - p[1], 1)]


def _box(mask, shrink=0):
    rows = np.nonzero(mask.any(axis=1))[0]
    cols = np.nonzero(mask.any(axis=0))[0]
    if not len(rows):
        return None
    x0, x1 = cols.min() + shrink, cols.max() + 1 - shrink
    y0, y1 = rows.min(), rows.max() + 1
    # -> pivot-relative, y up: [x, y, w, h] with (x, y) the bottom-left corner
    return [int(x0 - OX), int(OY - y1), int(x1 - x0), int(y1 - y0)]


def _smear(rgba, part, c, r_in, r_out, a0, a1):
    Hh, Ww = part.shape
    cx, cy = c
    jj, ii = np.mgrid[0:Hh, 0:Ww]
    dx = ii + 0.5 - cx
    dy = cy - (jj + 0.5)
    r = np.hypot(dx, dy)
    ang = np.degrees(np.arctan2(dy, dx))
    span = a1 - a0
    u = ((ang - a0) * np.sign(span)) % 360 / max(abs(span), 1e-6)
    inside = (u >= 0) & (u <= 1) & (r <= r_out)
    width = (r_out - r_in) * (0.18 + 0.82 * np.clip(u, 0, 1) ** 1.3)
    inside &= r >= r_out - width
    # never paint over the blade, the near arm or the face
    inside &= ~np.isin(part, ['weapon', 'arm_n', 'face', 'head', 'hair'])
    col = np.where(u > 0.72, 0, np.where(u > 0.38, 1, 2))
    edge = r > r_out - 1.6
    col = np.where(edge & (u > 0.2), 0, col)
    for k in range(3):
        m = inside & (col == k)
        rgba[m, :3] = SMEAR[k]
        rgba[m, 3] = 255
    return inside


def main(out_dir, height=None):
    global HEIGHT_PX, SCALE
    if height:
        HEIGHT_PX = height
        SCALE = HEIGHT_PX / 176.0
    os.makedirs(os.path.join(out_dir, 'preview'), exist_ok=True)
    jobs = []
    meta_anim = {}
    for name, (fn, fps, loop) in anim.ANIMS.items():
        frames = fn()
        meta_anim[name] = {'fps': fps, 'loop': loop, 'n': len(frames)}
        for i, fr in enumerate(frames):
            jobs.append((name, i, fr))
    with Pool(os.cpu_count() or 2) as pool:
        results = pool.map(render_frame, jobs, chunksize=1)
    by = {}
    for r in results:
        by.setdefault(r['name'], []).append(r)
    # ---------------------------------------------------------------- pack rows
    pad = 2
    rows = []
    for name in anim.ANIMS:
        cells = []
        for r in sorted(by[name], key=lambda r: r['idx']):
            a = r['rgba'][:, :, 3] > 0
            ys, xs = np.nonzero(a)
            x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
            cells.append((r, x0, y0, x1, y1))
        rows.append((name, cells))
    sheet_w = max(sum(c[3] - c[1] + pad for c in cells) for _, cells in rows) + pad
    sheet_h = sum(max(c[4] - c[2] for c in cells) + pad for _, cells in rows) + pad
    sheet = Image.new('RGBA', (sheet_w, sheet_h), (0, 0, 0, 0))
    nsheet = Image.new('RGBA', (sheet_w, sheet_h), (0, 0, 0, 0))
    meta = {
        'format': 'hero sprite package v1',
        'height_px': HEIGHT_PX,
        'pixels_per_unit': SCALE,
        'facing': 'right',
        'pivot': 'feet centre on the ground; frame rect + pivot give the draw offset',
        'coords': 'pixels relative to the pivot, x right, y up; boxes are [x, y, w, h] with (x, y) the bottom-left corner',
        'animations': {},
    }
    y = pad
    for name, cells in rows:
        x = pad
        rh = max(c[4] - c[2] for c in cells)
        frames_meta = []
        for r, x0, y0, x1, y1 in cells:
            w_, h_ = x1 - x0, y1 - y0
            sheet.alpha_composite(Image.fromarray(r['rgba'][y0:y1, x0:x1], 'RGBA'), (x, y))
            nsheet.alpha_composite(Image.fromarray(r['nrm'][y0:y1, x0:x1], 'RGBA'), (x, y))
            fm = {'rect': [int(x), int(y), int(w_), int(h_)], 'pivot': [int(OX - x0), int(OY - y0)],
                  'hurt': r['hurt'], 'hit': r['hit']}
            if 'socket' in r:
                fm['socket'] = r['socket']
            if 'ledge' in r:
                fm['ledge'] = r['ledge']
            frames_meta.append(fm)
            x += w_ + pad
        meta['animations'][name] = dict(meta_anim[name], frames=frames_meta)
        y += rh + pad
    # collision boxes: constant per state, from the standing and rolling hurtboxes
    stand = [f['hurt'] for f in meta['animations']['idle']['frames']]
    w_c = int(round(np.median([b[2] for b in stand]) / 2) * 2)
    top = max(b[1] + b[3] for b in stand)
    rolls = [f['hurt'] for f in meta['animations']['roll']['frames'][1:-1] if f['hurt']]
    rt = float(np.median([b[1] + b[3] for b in rolls]))       # the tucked ball, not its tallest frame
    meta['collision'] = {'stand': [-w_c // 2, 0, w_c, int(top)], 'roll': [-w_c // 2, 0, w_c, int(rt)]}
    sheet.save(os.path.join(out_dir, 'hero_sheet.png'), optimize=True)
    nsheet.save(os.path.join(out_dir, 'hero_normals.png'), optimize=True)
    with open(os.path.join(out_dir, 'hero.json'), 'w') as fp:
        json.dump(meta, fp, indent=1)
    _gifs(out_dir, by, meta)
    print('frames:', len(results), 'sheet:', sheet.size, 'collision:', meta['collision'])


def _gifs(out_dir, by, meta, k=3):
    bg = (54, 58, 74)
    ground = (34, 36, 48)
    all_frames, all_durs = [], []
    all_hb, hb_durs = [], []
    for name, info in meta['animations'].items():
        res = sorted(by[name], key=lambda r: r['idx'])
        # common canvas for the animation: union of opaque bboxes
        boxes = []
        for r in res:
            ys, xs = np.nonzero(r['rgba'][:, :, 3] > 0)
            boxes.append((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
        x0 = min(b[0] for b in boxes) - 6
        y0 = min(b[1] for b in boxes) - 6
        x1 = max(b[2] for b in boxes) + 6
        y1 = max(max(b[3] for b in boxes), OY) + 8
        dur = int(1000 / info['fps'])
        plain, boxed = [], []
        for r, fm in zip(res, info['frames']):
            im = Image.new('RGB', (x1 - x0, y1 - y0), bg)
            d = ImageDraw.Draw(im)
            d.rectangle([0, OY - y0, x1 - x0, y1 - y0], fill=ground)
            im.paste(Image.fromarray(r['rgba'][y0:y1, x0:x1], 'RGBA'), (0, 0), Image.fromarray(r['rgba'][y0:y1, x0:x1], 'RGBA'))
            big = im.resize((im.width * k, im.height * k), Image.NEAREST)
            plain.append(big)
            ov = big.copy()
            dd = ImageDraw.Draw(ov)

            def rect(b, col, w=2):
                if not b:
                    return
                bx, by_, bw, bh = b
                X0 = (OX + bx - x0) * k
                Y1 = (OY - by_ - y0) * k
                dd.rectangle([X0, Y1 - bh * k, X0 + bw * k, Y1], outline=col, width=w)
            rect(fm['hurt'], (90, 255, 120))
            rect(fm['hit'], (255, 70, 70), 3)
            col = meta['collision']['roll' if name == 'roll' and 0 < res.index(r) < len(res) - 1 else 'stand']
            rect(col, (255, 220, 80), 1)
            boxed.append(ov)
        plain[0].save(os.path.join(out_dir, 'preview', f'{name}.gif'), save_all=True, append_images=plain[1:], duration=dur, loop=0, disposal=2)
        boxed[0].save(os.path.join(out_dir, 'preview', f'{name}_hitbox.gif'), save_all=True, append_images=boxed[1:], duration=dur, loop=0, disposal=2)
        reps = 3 if info['loop'] else 1
        for _ in range(reps):
            all_frames += plain
            all_durs += [dur] * len(plain)
            all_hb += boxed
            hb_durs += [dur] * len(boxed)
    # showcase: every animation in a row, on one canvas size
    Wm = max(f.width for f in all_frames)
    Hm = max(f.height for f in all_frames)

    def pad_to(fs):
        out = []
        for f in fs:
            c = Image.new('RGB', (Wm, Hm), bg)
            c.paste(f, ((Wm - f.width) // 2, Hm - f.height))
            out.append(c)
        return out
    sc = pad_to(all_frames)
    sc[0].save(os.path.join(out_dir, 'preview', 'showcase.gif'), save_all=True, append_images=sc[1:], duration=all_durs, loop=0)
    sh = pad_to(all_hb)
    sh[0].save(os.path.join(out_dir, 'preview', 'showcase_hitbox.gif'), save_all=True, append_images=sh[1:], duration=hb_durs, loop=0)


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'out', int(sys.argv[2]) if len(sys.argv) > 2 else None)
