#!/usr/bin/env python3
"""Контакт-листы для ревью: tools/cache/sheets/<name>_N.png.
Каждая ячейка — обработанная попытка (×3 ближайшим соседом) + исходник (уменьшенный) и подпись
(id, сид, флаги; [*] — выбранный вариант, [R] — отклонён). Подписи только на листах, в игру не идут.

python3 tools/art/sheets.py <kind|group|id-префикс|all> [--raw] [--only-chosen] [--cols N]
"""
import json, os, sys, argparse
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import config as C  # noqa: E402

R = C.R
OUT = f"{R}/tools/cache/sheets"


def load():
    st = json.load(open(f"{HERE}/state.json"))
    man = {e["id"]: e for e in json.load(open(f"{R}/assets/art_manifest.json"))}
    try:
        ovr = json.load(open(f"{HERE}/overrides.json"))
    except FileNotFoundError:
        ovr = {}
    return st, man, ovr


def select(st, man, key):
    order = C.priority_groups(list(man.values()))
    ids = sorted(man, key=lambda i: order[i][1])
    if key == "all":
        return ids
    groups = {order[i][0] for i in ids}
    if key in groups:
        return [i for i in ids if order[i][0] == key]
    kinds = {e["kind"] for e in man.values()}
    if key in kinds:
        return [i for i in ids if man[i]["kind"] == key]
    if "," in key:
        return [i for i in key.split(",") if i in man]
    return [i for i in ids if i.startswith(key)]


def cell_img(a, kind, raw=False, maxw=300, maxh=260):
    p = a.get("proc")
    if not p or not os.path.exists(f"{R}/{p}"):
        return None
    im = Image.open(f"{R}/{p}").convert("RGBA")
    if kind in ("bg", "bg_mid", "scene"):
        s = min(maxw * 2 / im.width, maxh / im.height)
        im = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.NEAREST if s >= 1 else Image.BOX)
    elif kind == "tex":
        # 2×2 тайла, чтобы были видны швы
        t = Image.new("RGBA", (im.width * 2, im.height * 2))
        for dx in (0, 1):
            for dy in (0, 1):
                t.paste(im, (dx * im.width, dy * im.height))
        s = max(1, min(3, maxh // t.height))
        im = t.resize((t.width * s, t.height * s), Image.NEAREST)
    elif kind == "appicon":
        im = im.resize((192, 192), Image.NEAREST)
    else:
        s = 3
        while s > 1 and (im.width * s > maxw or im.height * s > maxh):
            s -= 1
        im = im.resize((im.width * s, im.height * s), Image.NEAREST)
    if raw and a.get("raw") and os.path.exists(f"{R}/{a['raw']}"):
        r = Image.open(f"{R}/{a['raw']}").convert("RGBA")
        s = min(maxh / r.height, maxw / r.width)
        r = r.resize((max(1, int(r.width * s)), max(1, int(r.height * s))), Image.BOX)
        both = Image.new("RGBA", (im.width + r.width + 6, max(im.height, r.height)), (0, 0, 0, 0))
        both.paste(r, (0, 0))
        both.alpha_composite(im, (r.width + 6, 0))
        im = both
    return im


def build(key, raw=False, only_chosen=False, cols=None, per_sheet=24, tag=None):
    st, man, ovr = load()
    ids = select(st, man, key)
    cells = []
    for i in ids:
        ent = st["entries"].get(i, {})
        rj = set(int(s) for s in ovr.get(i, {}).get("reject", []))
        for a in ent.get("attempts", []):
            if a.get("status") != "processed":
                continue
            if only_chosen and a["seed"] != ent.get("chosen"):
                continue
            im = cell_img(a, man[i]["kind"], raw=raw)
            if im is None:
                continue
            mark = "*" if a["seed"] == ent.get("chosen") else ""
            mark += "R" if a["seed"] in rj else ""
            fl = ",".join(a.get("flags", []))
            label = f"{i} {a['seed']}{(' [' + mark + ']') if mark else ''}"
            cells.append((label, fl, im, a["seed"] == ent.get("chosen"), a["seed"] in rj))
    if not cells:
        print("nothing to show for", key)
        return []
    os.makedirs(OUT, exist_ok=True)
    name = tag or key.replace(",", "+")[:40]
    paths = []
    for sn in range(0, len(cells), per_sheet):
        chunk = cells[sn:sn + per_sheet]
        cw = max(c[2].width for c in chunk) + 16
        chh = max(c[2].height for c in chunk) + 40
        n = cols or max(1, min(len(chunk), 1600 // cw))
        rows = (len(chunk) + n - 1) // n
        sheet = Image.new("RGBA", (n * cw, rows * chh), (58, 60, 78, 255))
        d = ImageDraw.Draw(sheet)
        for k, (label, fl, im, chosen, rej) in enumerate(chunk):
            x, y = (k % n) * cw, (k // n) * chh
            if chosen:
                d.rectangle([x + 1, y + 1, x + cw - 2, y + chh - 2], outline=(255, 210, 60, 255), width=2)
            if rej:
                d.rectangle([x + 1, y + 1, x + cw - 2, y + chh - 2], outline=(230, 60, 60, 255), width=2)
            # шахматка под прозрачностью
            bgc = Image.new("RGBA", im.size, (150, 150, 165, 255))
            bgc.alpha_composite(im)
            sheet.paste(bgc, (x + 8, y + 6))
            d.text((x + 6, y + chh - 32), label[:44], fill=(255, 255, 255, 255))
            if fl:
                d.text((x + 6, y + chh - 18), fl[:44], fill=(255, 170, 120, 255))
        p = f"{OUT}/{name}_{sn // per_sheet + 1}.png"
        sheet.convert("RGB").save(p)
        paths.append(p)
        print(p, sheet.size, len(chunk), "cells")
    return paths


def build_sheet_review(sid, scale=4):
    """Лист-предварительный просмотр: исходный лист (768 px) + нарезанные предметы (×scale) с подписями."""
    st, man, ovr = load()
    order = C.priority_groups(list(man.values()))
    sheets = {s["id"]: s for s in C.build_sheets(list(man.values()), order)}
    sh = sheets[sid]
    ent = st["entries"].get(sid, {})
    paths = []
    for a in ent.get("attempts", []):
        if a.get("status") != "processed" or not a.get("proc"):
            continue
        prev = Image.open(f"{R}/{a['proc']}").convert("RGB")
        key = f"{sid}:{a['seed']}"
        cells = []
        for k, it in enumerate(sh["items"]):
            ia = next((x for x in st["entries"].get(it, {}).get("attempts", []) if x.get("sheet_key") == key), None)
            ch = st["entries"].get(it, {}).get("chosen")
            im = None
            if ia and ia.get("proc") and os.path.exists(f"{R}/{ia['proc']}"):
                im = Image.open(f"{R}/{ia['proc']}").convert("RGBA")
                im = im.resize((im.width * scale, im.height * scale), Image.NEAREST)
            other = ""
            if ch is not None and (ia is None or ch != ia["seed"]):
                other = f" [chosen {ch}]"
            cells.append((f"{k}:{it.split('_', 1)[-1][:16]}{other}", ",".join(ia.get("flags", [])) if ia else "MISSING", im))
        cw, chh = 34 * scale + 40, 34 * scale + 36
        cols = sh["cols"]
        rows = (len(cells) + cols - 1) // cols
        W = prev.width + 20 + cols * cw
        H = max(prev.height, rows * chh) + 10
        out = Image.new("RGB", (W, H), (58, 60, 78))
        out.paste(prev, (5, 5))
        d = ImageDraw.Draw(out)
        for k, (label, fl, im) in enumerate(cells):
            x = prev.width + 15 + (k % cols) * cw
            y = 5 + (k // cols) * chh
            if im is not None:
                bgc = Image.new("RGBA", im.size, (150, 150, 165, 255))
                bgc.alpha_composite(im)
                out.paste(bgc.convert("RGB"), (x, y))
            d.text((x, y + 34 * scale + 2), label[:30], fill=(255, 255, 255))
            if fl:
                d.text((x, y + 34 * scale + 16), fl[:30], fill=(255, 170, 120))
        os.makedirs(OUT, exist_ok=True)
        pth = f"{OUT}/{sid}_{a['seed']}.png"
        out.save(pth)
        paths.append(pth)
        print(pth, out.size, a.get("flags"))
    return paths


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--sheet":
        for sid_ in sys.argv[2:]:
            build_sheet_review(sid_)
        sys.exit(0)
    ap = argparse.ArgumentParser()
    ap.add_argument("key")
    ap.add_argument("--raw", action="store_true")
    ap.add_argument("--only-chosen", action="store_true")
    ap.add_argument("--cols", type=int)
    ap.add_argument("--per", type=int, default=24)
    ap.add_argument("--tag")
    a = ap.parse_args()
    build(a.key, raw=a.raw, only_chosen=a.only_chosen, cols=a.cols, per_sheet=a.per, tag=a.tag)
