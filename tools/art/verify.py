#!/usr/bin/env python3
"""Проверка готовых ассетов по манифесту: файл есть, размер верный, только цвета палитры,
альфа бинарная (или её нет у фонов/сцен), для спрайтов есть очищенный исходник assets/_src/<id>.png.
python3 tools/art/verify.py [--quiet]"""
import json, os, sys
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.abspath(HERE + "/../..")
sys.path.insert(0, f"{R}/tools")
import palette  # noqa: E402

PAL = set(tuple(c) for c in palette.RGB)
SPRITES = ("char", "enemy", "boss", "prop", "portrait", "icon")


def check(e):
    p = f"{R}/{e['out']}"
    if not os.path.exists(p):
        return "missing"
    im = Image.open(p)
    k = e["kind"]
    errs = []
    w, h = im.size
    if k in ("char", "enemy", "boss", "prop") and h != e["target_h"]:
        errs.append(f"height {h}!={e['target_h']}")
    if k in ("icon", "portrait", "tex") and (w, h) != (e["target"], e["target"]):
        errs.append(f"size {w}x{h}!={e['target']}")
    if k == "proj" and (w > e["box_w"] or h > e["box_h"]):
        errs.append(f"size {w}x{h} > box {e['box_w']}x{e['box_h']}")
    if k in ("bg", "bg_mid", "scene") and (w, h) != (e["w"], e["h"]):
        errs.append(f"size {w}x{h}!={e['w']}x{e['h']}")
    if k == "appicon":
        if (w, h) != (512, 512):
            errs.append("icon size")
        for f, sz, mode in (("icon_fg.png", 432, "RGBA"), ("icon_bg.png", 432, None)):
            q = f"{os.path.dirname(p)}/{f}"
            if not os.path.exists(q):
                errs.append(f"{f} missing")
            elif Image.open(q).size != (sz, sz):
                errs.append(f"{f} size")
    a = np.asarray(im.convert("RGBA"))
    if k in ("bg", "scene", "tex", "appicon"):
        if im.mode == "RGBA" and (a[..., 3] < 255).any():
            errs.append("unexpected alpha")
    else:
        if not np.all((a[..., 3] == 0) | (a[..., 3] == 255)):
            errs.append("non-binary alpha")
        if (a[..., 3] == 255).sum() == 0:
            errs.append("empty")
    op = a[..., 3] > 0
    cols = np.unique(a[op][:, :3].reshape(-1, 3), axis=0)
    bad = [tuple(int(v) for v in c) for c in cols if tuple(int(v) for v in c) not in PAL]
    if bad:
        errs.append(f"{len(bad)} off-palette colors")
    if k in SPRITES and not os.path.exists(f"{R}/assets/_src/{e['id']}.png"):
        errs.append("no _src")
    return "; ".join(errs) if errs else "ok"


def main():
    man = json.load(open(f"{R}/assets/art_manifest.json"))
    res = {}
    for e in man:
        res[e["id"]] = check(e)
    ok = [i for i, v in res.items() if v == "ok"]
    miss = [i for i, v in res.items() if v == "missing"]
    bad = {i: v for i, v in res.items() if v not in ("ok", "missing")}
    print(f"ok {len(ok)} / {len(man)}; missing {len(miss)}; problems {len(bad)}")
    if "--quiet" not in sys.argv:
        for i, v in bad.items():
            print("  BAD", i, v)
        if miss:
            print("  missing:", " ".join(miss))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
