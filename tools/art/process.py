"""Обработка сгенерированных нейросетью картинок в игровой пиксель-арт.

Код здесь ничего не рисует сам: только удаление фона, кадрирование, уменьшение,
приведение к палитре, обводка, бесшовность, раскладка.
"""
import os, sys
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter
from scipy import ndimage as ndi

R = os.path.abspath(os.path.dirname(os.path.abspath(__file__)) + "/../..")
sys.path.insert(0, f"{R}/tools")
import palette  # noqa: E402

PAL = np.array(palette.RGB, dtype=np.float32)          # (52,3)
PAL_SET = set(tuple(c) for c in palette.RGB)
OUTLINE = tuple(palette.RGB[0])

_SESS = {}


def rembg_session(name="isnet-general-use"):
    if name not in _SESS:
        from rembg import new_session
        _SESS[name] = new_session(name)
    return _SESS[name]


# ---------------------------------------------------------------- проверки
def blank_reason(img):
    """Возвращает строку-причину, если картинка пустая/чёрная/цензура, иначе None."""
    a = np.asarray(img.convert("RGB"), dtype=np.float32)
    if a.mean() < 6:
        return "black"
    if a.std() < 5:
        return "uniform"
    # почти вся картинка одного цвета (например, белая) — предмета нет
    g = a.mean(axis=2)
    small = np.asarray(img.convert("L").resize((64, 64), Image.BOX), dtype=np.float32)
    if small.std() < 6:
        return "flat"
    return None


def border_stats(rgb):
    """Медианный цвет рамки 6px и доля пикселей рамки, близких к нему."""
    a = np.asarray(rgb, dtype=np.float32)
    b = np.concatenate([a[:6].reshape(-1, 3), a[-6:].reshape(-1, 3), a[:, :6].reshape(-1, 3), a[:, -6:].reshape(-1, 3)])
    med = np.median(b, axis=0)
    d = np.sqrt(((b - med) ** 2).sum(1))
    return med, float((d < 40).mean())


# ---------------------------------------------------------------- удаление фона
def light_color(c):
    """Белый/светло-серый фон (в отличие от хромакея)."""
    c = [float(x) for x in c]
    return min(c) > 200 and max(c) - min(c) < 40


def refill_cut(cut, bg, hole_max, tol=40.0):
    """Заливка дырок у уже вырезанного предмета (RGB под прозрачными пикселями сохранён)."""
    arr = np.asarray(cut).copy()
    fg = arr[..., 3] > 127
    d = np.sqrt(((arr[..., :3].astype(np.float32) - np.array(bg, dtype=np.float32)) ** 2).sum(2))
    fg2, nf = fill_mask_holes(fg, d < tol, hole_max if light_color(bg) else 0.0)
    if nf:
        arr[..., 3] = np.where(fg2, 255, 0).astype(np.uint8)
        return Image.fromarray(arr, "RGBA"), nf
    return cut, 0


def fill_mask_holes(fg, bgl, hole_max):
    """Дырки маски объекта: не цвета фона — всегда часть объекта (фон однородный); цвета фона —
    часть объекта, если меньше hole_max площади объекта (белый рукав, перо, снег); крупные
    (просвет лука, арки, качелей) остаются дырами. Возвращает (маска, число залитых дырок)."""
    holes = ndi.binary_fill_holes(fg) & ~fg
    hl, hn = ndi.label(holes)
    if not hn:
        return fg, 0
    tot = float((fg | holes).sum())
    sizes = ndi.sum(holes, hl, range(1, hn + 1))
    bgs = ndi.sum(bgl & holes, hl, range(1, hn + 1))
    hm = float(hole_max or 0.0)
    keep = [k + 1 for k in range(hn) if sizes[k] >= 4 and (bgs[k] < 0.5 * sizes[k] or sizes[k] < hm * tot)]
    if not keep:
        return fg, 0
    return fg | np.isin(hl, keep), len(keep)


def chroma_kind(c):
    """Хромакей-фон: 'green' / 'magenta' / None."""
    r, g, b = [float(x) for x in c]
    if g > 150 and g > r + 60 and g > b + 60:
        return "green"
    if r > 150 and b > 150 and r > g + 60 and b > g + 60:
        return "magenta"
    return None


def _hsv(a):
    """float RGB (…,3) 0..255 -> (hue° 0..360, sat 0..1, val 0..1)."""
    R, G, B = a[..., 0], a[..., 1], a[..., 2]
    mx = np.maximum(np.maximum(R, G), B)
    mn = np.minimum(np.minimum(R, G), B)
    df = mx - mn
    safe = np.where(df == 0, 1.0, df)
    h = np.where(mx == R, ((G - B) / safe) % 6.0, np.where(mx == G, (B - R) / safe + 2.0, (R - G) / safe + 4.0)) * 60.0
    h = np.where(df == 0, 0.0, h)
    sat = np.where(mx == 0, 0.0, df / np.where(mx == 0, 1.0, mx))
    return h, sat, mx / 255.0


def chroma_mask(a, bg, tol):
    """Маска объекта на хромакее без rembg: фон — пиксели цвета ключа и «ключеподобные» (зелёные/пурпурные
    с явным перевесом канала: ореол, нарисованная травка), связанные с краем листа; плюс замкнутые
    области точного цвета ключа (просветы между ногами, у лука) — тоже фон."""
    ck = chroma_kind(bg)
    d = np.sqrt(((a - bg) ** 2).sum(2))
    # «ключеподобные»: тот же оттенок, что у фона (±25° для зелёного, ±18° для пурпурного), заметная
    # насыщенность и не тёмные (обводка не в счёт) — тени и травка, которые модель рисует под ногами
    hue, sat, val = _hsv(a)
    bh, _, _ = _hsv(np.asarray(bg, dtype=np.float32).reshape(1, 1, 3))
    dh = np.abs(((hue - bh[0, 0]) + 180.0) % 360.0 - 180.0)
    win = 35.0 if ck == "green" else 18.0
    keyish = (d < tol) | ((dh < win) & (sat > 0.3) & (val > 0.25))
    lab, n = ndi.label(keyish)
    edge = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
    flood = np.isin(lab, list(edge))
    # замкнутые островки цвета ключа (тень между ногами, травинки) — тоже фон; у зимних существ такого
    # насыщенного зелёного/пурпурного нет
    inner = (d < tol) | ((dh < win) & (sat > 0.45) & (val > 0.3))
    return ~flood & ~inner, inner


def remove_bg(img, model="isnet-general-use", tol=42.0, hole_max=0.2):
    """RGB -> (RGBA с бинарной альфой, info). rembg + ключ по цвету фона от краёв.
    На хромакее (зелёный/пурпурный фон) — только ключ: rembg там теряет светлые части (снег, лёд, белые звери)."""
    rgb = img.convert("RGB")
    a = np.asarray(rgb, dtype=np.float32)
    H, W = a.shape[:2]
    info = {}
    bg0, frac0 = border_stats(rgb)
    if frac0 > 0.80 and chroma_kind(bg0):
        info["bg"] = [int(x) for x in bg0]
        info["border_uniform"] = round(frac0, 3)
        fg, inner = chroma_mask(a, bg0, tol)
        fg = clean_mask(fg) & ~inner   # clean_mask закрывает мелкие дырки — дырки цвета ключа не закрываем
        info["method"] = "chroma"
        arr = despill(np.asarray(rgb).copy(), fg, bg0)
        rgba = Image.fromarray(arr, "RGB").convert("RGBA") if arr is not None else rgb.convert("RGBA")
        rgba.putalpha(Image.fromarray((fg * 255).astype(np.uint8)))
        info["fg_frac"] = round(float(fg.mean()), 4)
        return rgba, info
    # 1) rembg
    m_rem = None
    try:
        from rembg import remove
        out = remove(rgb, session=rembg_session(model), post_process_mask=True)
        m_rem = np.asarray(out.getchannel("A"), dtype=np.float32) / 255.0
        info["rembg"] = model
    except Exception as e:  # noqa
        info["rembg_error"] = str(e)[:200]
    # 2) ключ по фону, связанному с краем
    bg, frac = border_stats(rgb)
    info["bg"] = [int(x) for x in bg]
    info["border_uniform"] = round(frac, 3)
    if frac > 0.80:
        d = np.sqrt(((a - bg) ** 2).sum(2))
        bgl = d < tol
        lab, n = ndi.label(bgl)
        edge = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
        flood = np.isin(lab, list(edge))
        if m_rem is not None and (m_rem > 0.5).any():
            rem_fg = m_rem > 0.5
            # основа — маска rembg; фон, связанный с краем, срезает ореол, но только там,
            # где rembg не уверен (иначе тёмные штаны на тёмном фоне «съедаются»)
            fg = rem_fg & ~(flood & (m_rem < 0.9))
            # фоноподобные пиксели внутри (просветы между рукой и телом)
            fg &= ~(bgl & (m_rem < 0.6))
            # тонкие детали, которые rembg пропустил (посох, перо): явно не цвет фона и рядом с объектом
            r = max(3, int(0.015 * max(H, W)))
            near = ndi.binary_dilation(rem_fg, iterations=r)
            fg |= (d > 2.2 * tol) & near & ~flood
            info["method"] = "rembg+key"
            # страховка: если ключ срезал больше трети того, что нашёл rembg (белое на светлом) — верим rembg
            if fg.sum() < 0.67 * rem_fg.sum():
                fg = rem_fg & ~(bgl & (m_rem < 0.6))
                info["method"] = "rembg(key-guard)"
            # белое на белом: замкнутые обводкой области цвета фона (белый рукав, перо, снег) rembg
            # часто считает фоном. Дырки маски: не цвета фона — всегда часть объекта (фон однородный);
            # цвета фона — часть объекта, если небольшие (< hole_max площади объекта); крупные
            # (просвет лука, арки, качелей) остаются дырами. hole_max=1 — заливать всё (снеговик).
            # на цветном фоне (хромакей) замкнутые области цвета фона — настоящие просветы, их не заливаем
            if not light_color(bg):
                hole_max = 0.0
            fg, nf = fill_mask_holes(fg, bgl, hole_max)
            if nf:
                info["holes_filled"] = nf
        else:
            fg = ~flood
            info["method"] = "key"
    elif m_rem is not None:
        fg = m_rem > 0.5
        info["method"] = "rembg"
    else:
        fg = np.ones((H, W), bool)
        info["method"] = "none"
    fg = clean_mask(fg)
    rgba = rgb.convert("RGBA")
    if frac > 0.80:
        arr = despill(np.asarray(rgb).copy(), fg, bg)
        if arr is not None:
            rgba = Image.fromarray(arr, "RGB").convert("RGBA")
            info["despill"] = True
    rgba.putalpha(Image.fromarray((fg * 255).astype(np.uint8)))
    info["fg_frac"] = round(float(fg.mean()), 4)
    return rgba, info


def lift_levels(rgba, mean_target=70.0, p90_min=125.0, black=1.0, white=99.5):
    """Осветление слишком тёмного спрайта (вспышка попадания в игре — умножение цвета, на чёрном не видна):
    уровни по перцентилям непрозрачных пикселей (black..white -> 0..255, одинаково для всех каналов, оттенок
    сохраняется) и гамма, подобранная так, чтобы средняя яркость стала mean_target, а 90-й перцентиль — не ниже
    p90_min. Обводка спрайта добавляется позже и остаётся тёмной."""
    arr = np.asarray(rgba.convert("RGBA")).astype(np.float32)
    a = arr[..., 3] > 127
    if not a.any():
        return rgba, {}
    rgb = arr[..., :3]
    w = np.array([0.299, 0.587, 0.114], np.float32)
    L = (rgb @ w)[a]
    if L.mean() >= 0.85 * mean_target and np.percentile(L, 90) >= p90_min:
        return rgba, {"lift": "skip"}   # и так достаточно светлый — только осветляем, не затемняем
    lo, hi = float(np.percentile(L, black)), float(np.percentile(L, white))
    x = np.clip((rgb - lo) / max(1.0, hi - lo), 0.0, 1.0)
    xl = (x @ w)[a]

    def stats(g):
        y = xl ** g * 255.0
        return float(y.mean()), float(np.percentile(y, 90))

    g_lo, g_hi = 0.05, 1.0
    for _ in range(40):
        g = (g_lo + g_hi) / 2
        m, p90 = stats(g)
        if m > mean_target:
            g_lo = g
        else:
            g_hi = g
    g = (g_lo + g_hi) / 2
    # если 90-й перцентиль всё ещё низкий — ещё немного светлее (но не выше mean_target + 15)
    while stats(g)[1] < p90_min and stats(g)[0] < mean_target + 15 and g > 0.05:
        g *= 0.95
    m, p90 = stats(g)
    out = arr.copy()
    out[..., :3] = np.where(a[..., None], (x ** g) * 255.0, rgb)
    res = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGBA")
    return res, {"lift": dict(lo=round(lo, 1), hi=round(hi, 1), gamma=round(g, 3), mean=round(m, 1), p90=round(p90, 1))}


def despill(arr, fg, bg, width=4):
    """Убирает цветной ореол хромакея (зелёный/пурпурный) у края объекта. None — фон не хромакей."""
    r, g, b = [float(x) for x in bg]
    green = g > 150 and g > r + 60 and g > b + 60
    magenta = r > 150 and b > 150 and r > g + 60 and b > g + 60
    if not (green or magenta):
        return None
    ring = fg & ~ndi.binary_erosion(fg, iterations=width)
    a = arr.astype(np.int16)
    R, G, B = a[..., 0], a[..., 1], a[..., 2]
    if green:
        lim = np.maximum(R, B)
        m = ring & (G > lim)
        G[m] = lim[m]
    else:
        lim = G + 10
        m = ring & (np.minimum(R, B) > lim)
        R[m] = np.minimum(R[m], (R[m] + lim[m]) // 2)
        B[m] = np.minimum(B[m], (B[m] + lim[m]) // 2)
    return np.clip(a, 0, 255).astype(np.uint8)


def clean_mask(fg, min_rel=0.02):
    """Оставляет компоненты не меньше min_rel от крупнейшей, закрывает мелкие дырки."""
    lab, n = ndi.label(fg, structure=np.ones((3, 3)))
    if n == 0:
        return fg
    sizes = ndi.sum(fg, lab, range(1, n + 1))
    big = sizes.max()
    keep = [i + 1 for i, s in enumerate(sizes) if s >= big * min_rel]
    fg = np.isin(lab, keep)
    # мелкие дырки (шум) закрываем, большие (просветы) оставляем
    holes = ndi.binary_fill_holes(fg) & ~fg
    hl, hn = ndi.label(holes)
    if hn:
        hs = ndi.sum(holes, hl, range(1, hn + 1))
        small = [i + 1 for i, s in enumerate(hs) if s < 0.0008 * fg.size]
        fg = fg | np.isin(hl, small)
    return fg


def components_info(rgba):
    a = np.asarray(rgba.getchannel("A")) > 127
    lab, n = ndi.label(a, structure=np.ones((3, 3)))
    if n == 0:
        return 0, 0.0
    sizes = sorted(ndi.sum(a, lab, range(1, n + 1)), reverse=True)
    second = sizes[1] / sizes[0] if len(sizes) > 1 else 0.0
    return n, float(second)


def crop_alpha(rgba, pad=0):
    bbox = rgba.getchannel("A").point(lambda v: 255 if v > 127 else 0).getbbox()
    if not bbox:
        return rgba
    x0, y0, x1, y1 = bbox
    return rgba.crop((max(0, x0 - pad), max(0, y0 - pad), min(rgba.width, x1 + pad), min(rgba.height, y1 + pad)))


def keep_largest(rgba, rel_gap=0.04):
    """Оставляет в вырезке только самый крупный объект (с мелочью в пределах rel_gap от него):
    для ячейки листа, куда модель нарисовала два предмета вместо одного."""
    a = np.asarray(rgba.getchannel("A")) > 127
    if not a.any():
        return rgba
    r = max(1, int(rel_gap * max(a.shape)))
    lab, n = ndi.label(ndi.binary_dilation(a, iterations=r))
    if n <= 1:
        return rgba
    sizes = ndi.sum(a, lab, index=list(range(1, n + 1)))
    m = (lab == int(np.argmax(sizes)) + 1) & a
    arr = np.asarray(rgba.convert("RGBA")).copy()
    arr[~m, 3] = 0
    ys, xs = np.nonzero(m)
    return Image.fromarray(arr[ys.min():ys.max() + 1, xs.min():xs.max() + 1], "RGBA")


def touches_edge(rgba, margin=2):
    a = np.asarray(rgba.getchannel("A")) > 127
    return {"top": bool(a[:margin].any()), "bottom": bool(a[-margin:].any()),
            "left": bool(a[:, :margin].any()), "right": bool(a[:, -margin:].any())}


# ---------------------------------------------------------------- уменьшение и палитра
def premult_resize(rgba, size, resample=Image.BOX):
    a = np.asarray(rgba, dtype=np.float32) / 255.0
    pm = a.copy()
    pm[..., :3] *= pm[..., 3:4]
    chans = [Image.fromarray(pm[..., i]).resize(size, resample) for i in range(4)]
    out = np.stack([np.asarray(c, dtype=np.float32) for c in chans], axis=-1)
    al = np.clip(out[..., 3:4], 1e-6, 1)
    rgb = np.clip(out[..., :3] / al, 0, 1)
    res = np.concatenate([rgb, np.clip(out[..., 3:4], 0, 1)], axis=-1)
    return Image.fromarray((res * 255 + 0.5).astype(np.uint8), "RGBA")


def enhance(img, sat=1.15, con=1.08, sharp=0.0):
    rgb = img.convert("RGB")
    if sat != 1:
        rgb = ImageEnhance.Color(rgb).enhance(sat)
    if con != 1:
        rgb = ImageEnhance.Contrast(rgb).enhance(con)
    if sharp:
        rgb = rgb.filter(ImageFilter.UnsharpMask(radius=1, percent=int(sharp * 100), threshold=2))
    if img.mode == "RGBA":
        rgb = rgb.convert("RGBA")
        rgb.putalpha(img.getchannel("A"))
    return rgb


def pal_map(rgb_arr, dither=0.0, bayer_n=4):
    """numpy RGB (H,W,3 float 0..255) -> индексы палитры. dither — сила упорядоченного дизеринга."""
    x = rgb_arr.astype(np.float32)
    if dither > 0:
        B = bayer(bayer_n)
        H, W = x.shape[:2]
        t = np.tile(B, (H // bayer_n + 1, W // bayer_n + 1))[:H, :W]
        x = x + (t[..., None] - 0.5) * dither
    w = np.array([0.30, 0.59, 0.11], np.float32)
    best = np.zeros(x.shape[:2], np.int32)
    bd = np.full(x.shape[:2], np.inf, np.float32)
    for i, c in enumerate(PAL):
        d = (((x - c) ** 2) * w).sum(-1)
        m = d < bd
        bd[m] = d[m]
        best[m] = i
    return best


def bayer(n):
    """Матрица Байера n×n с порогами в (0,1)."""
    M = np.array([[0, 2], [3, 1]], np.float32)
    while M.shape[0] < n:
        M = np.block([[4 * M, 4 * M + 2], [4 * M + 3, 4 * M + 1]])
    return (M + 0.5) / (n * n)


def quantize_rgba(rgba, dither=False):
    """Палитра через tools/palette.py (quantize_image), альфа бинарная."""
    return palette.quantize_image(rgba, dither=dither)


def add_outline(rgba, color=OUTLINE, diagonal=False):
    a = np.asarray(rgba).copy()
    op = a[..., 3] > 127
    if diagonal:
        st = np.ones((3, 3), bool)
    else:
        st = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], bool)
    ring = ndi.binary_dilation(op, structure=st) & ~op
    a[ring, :3] = color
    a[ring, 3] = 255
    a[~op & ~ring] = 0
    return Image.fromarray(a, "RGBA")


def binarize_alpha(rgba, thr=128):
    a = np.asarray(rgba).copy()
    op = a[..., 3] >= thr
    a[..., 3] = np.where(op, 255, 0)
    a[~op, :3] = 0
    return Image.fromarray(a, "RGBA")


def mode_downscale(cut, cw, ch, sat=1.18, con=1.10, dark_bias=1.35, alpha_min=0.45):
    """Уменьшение «по большинству»: исходник сначала приводится к палитре (tools/palette.py,
    quantize_image без дизеринга), затем каждый пиксель результата берёт самый частый цвет своего
    блока (тёмные цвета немного весомее — сохраняются линии). Даёт чистые плоские пятна цвета
    вместо каши от усреднения."""
    W, H = cut.size
    # предварительно ужимаем до ×6 цели (Lanczos) — убирает шум генерации и ускоряет подсчёт
    k = 6
    if W > cw * k and H > ch * k:
        cut = premult_resize(cut, (cw * k, ch * k), Image.LANCZOS)
        W, H = cut.size
    rgb = enhance(cut, sat=sat, con=con)
    q = quantize_rgba(rgb.convert("RGBA"), dither=False)
    qa = np.asarray(q)
    alpha = np.asarray(cut.getchannel("A")) > 127
    # индексы палитры
    lut = {tuple(c): n for n, c in enumerate(palette.RGB)}
    flat = qa[..., :3].reshape(-1, 3)
    keys = flat[:, 0].astype(np.int64) * 65536 + flat[:, 1].astype(np.int64) * 256 + flat[:, 2]
    pk = np.array([c[0] * 65536 + c[1] * 256 + c[2] for c in palette.RGB], np.int64)
    order = np.argsort(pk)
    pos = np.searchsorted(pk[order], keys)
    pos = np.clip(pos, 0, len(pk) - 1)
    idx = order[pos].reshape(H, W)
    lum = PAL @ np.array([0.30, 0.59, 0.11], np.float32)
    weight = np.where(lum < 60, dark_bias, 1.0).astype(np.float32)
    xs = np.linspace(0, W, cw + 1).astype(int)
    ys = np.linspace(0, H, ch + 1).astype(int)
    out = np.zeros((ch, cw, 4), np.uint8)
    npal = len(palette.RGB)
    for y in range(ch):
        for x in range(cw):
            ba = alpha[ys[y]:ys[y + 1], xs[x]:xs[x + 1]]
            if ba.size == 0 or ba.mean() < alpha_min:
                continue
            blk = idx[ys[y]:ys[y + 1], xs[x]:xs[x + 1]][ba]
            cnt = np.bincount(blk, minlength=npal).astype(np.float32) * weight
            c = int(cnt.argmax())
            out[y, x, :3] = palette.RGB[c]
            out[y, x, 3] = 255
    return Image.fromarray(out, "RGBA")


def sprite_from_cutout(cut, target_h=None, box=None, margin=0, sat=1.18, con=1.10, method="mode"):
    """Вырезка (RGBA, кадрированная) -> маленький спрайт в палитре с обводкой.
    target_h: итоговая высота холста (с обводкой). box: вписать в квадрат box×box (с обводкой и полем margin)."""
    W, H = cut.size
    if target_h:
        ch = max(4, target_h - 2)
        cw = max(1, round(W * ch / H))
    else:
        inner = box - 2 - 2 * margin
        s = inner / max(W, H)
        cw, ch = max(1, round(W * s)), max(1, round(H * s))
    if method == "mode":
        q = mode_downscale(cut, cw, ch, sat=sat, con=con)
    else:
        # двухступенчатое уменьшение: ×4 Lanczos, потом BOX (усреднение по площади)
        mid = cut
        if W > cw * 4 and H > ch * 4:
            mid = premult_resize(cut, (cw * 4, ch * 4), Image.LANCZOS)
        small = premult_resize(mid, (cw, ch), Image.BOX)
        small = enhance(small, sat=sat, con=con)
        small = binarize_alpha(small, 110)
        q = quantize_rgba(small, dither=False)
    # холст с местом под обводку
    if target_h:
        canvas = Image.new("RGBA", (cw + 2, target_h), (0, 0, 0, 0))
        canvas.paste(q, (1, target_h - 1 - ch))
    else:
        canvas = Image.new("RGBA", (box, box), (0, 0, 0, 0))
        canvas.paste(q, ((box - cw) // 2, (box - ch) // 2))
    out = add_outline(canvas)
    return out


def src_image(cut, max_side=512):
    W, H = cut.size
    s = min(1.0, max_side / max(W, H))
    if s < 1:
        cut = premult_resize(cut, (max(1, round(W * s)), max(1, round(H * s))), Image.LANCZOS)
    a = np.asarray(cut).copy()
    a[a[..., 3] < 8] = 0
    return Image.fromarray(a, "RGBA")


# ---------------------------------------------------------------- текстуры
def seam_error(arr):
    a = arr.astype(np.float32)
    lr = np.abs(a[:, 0] - a[:, -1]).mean()
    tb = np.abs(a[0] - a[-1]).mean()
    inner = (np.abs(a[:, 1:] - a[:, :-1]).mean() + np.abs(a[1:] - a[:-1]).mean()) / 2
    return float(max(lr, tb) / (inner + 1e-3))


def make_seamless(arr):
    """Смешивание с половинно-сдвинутой копией: швы уходят в центр, где их закрывает оригинал."""
    H, W = arr.shape[:2]
    S = np.roll(arr, (H // 2, W // 2), axis=(0, 1)).astype(np.float32)
    T = arr.astype(np.float32)
    yy = np.minimum(np.arange(H), H - 1 - np.arange(H)) / (H / 2)
    xx = np.minimum(np.arange(W), W - 1 - np.arange(W)) / (W / 2)
    w = np.clip(np.minimum(yy[:, None], xx[None, :]) * 2.2, 0, 1)[..., None]
    return T * w + S * (1 - w)


def process_tex(img, size=64):
    rgb = img.convert("RGB")
    W, H = rgb.size
    s = min(W, H)
    rgb = rgb.crop(((W - s) // 2, (H - s) // 2, (W - s) // 2 + s, (H - s) // 2 + s))
    hi = np.asarray(rgb, dtype=np.float32)
    info = {"seam_raw": round(seam_error(hi), 2)}
    if info["seam_raw"] > 1.6:
        hi = make_seamless(hi)
        info["seam_fixed"] = True
    small = Image.fromarray(np.clip(hi, 0, 255).astype(np.uint8)).resize((size, size), Image.BOX)
    small = enhance(small, sat=1.12, con=1.08)
    idx = pal_map(np.asarray(small, dtype=np.float32), dither=0)
    out = Image.fromarray(PAL[idx].astype(np.uint8), "RGB")
    info["seam_final"] = round(seam_error(np.asarray(out)), 2)
    return out, info


# ---------------------------------------------------------------- фоны и сцены
def fit_cover(rgb, w, h, anchor_y=0.5):
    W, H = rgb.size
    s = max(w / W, h / H)
    nw, nh = max(w, round(W * s)), max(h, round(H * s))
    r = rgb.resize((nw, nh), Image.LANCZOS)
    x0 = (nw - w) // 2
    y0 = int(round((nh - h) * anchor_y))
    return r.crop((x0, y0, x0 + w, y0 + h))


def process_bg(img, w, h, dither=24.0):
    rgb = fit_cover(img.convert("RGB"), w, h)
    rgb = enhance(rgb, sat=1.12, con=1.06)
    idx = pal_map(np.asarray(rgb, dtype=np.float32), dither=dither)
    return Image.fromarray(PAL[idx].astype(np.uint8), "RGB")


def key_white(img, tol=40.0):
    """Ключ по белому (слой силуэтов просили на белом): всё не-белое — силуэт, связанное с краем белое — фон."""
    rgb = img.convert("RGB")
    a = np.asarray(rgb, dtype=np.float32)
    d = np.sqrt(((a - 255.0) ** 2).sum(2))
    bgl = d < tol
    lab, n = ndi.label(bgl)
    H, W = bgl.shape
    edge = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
    flood = np.isin(lab, list(edge))
    fg = clean_mask(~flood, min_rel=0.002)
    rgba = rgb.convert("RGBA")
    rgba.putalpha(Image.fromarray((fg * 255).astype(np.uint8)))
    return rgba, {"method": "key-white", "fg_frac": round(float(fg.mean()), 4)}


def process_bg_mid(img, w, h):
    # если просили белый фон и он есть (много почти белых пикселей) — ключ по белому, иначе rembg+ключ
    a = np.asarray(img.convert("RGB"), dtype=np.float32)
    white_frac = float((np.sqrt(((a - 255.0) ** 2).sum(2)) < 40).mean())
    if white_frac > 0.25:
        rgba, info = key_white(img)
        info["white_frac"] = round(white_frac, 3)
    else:
        rgba, info = remove_bg(img, model="isnet-general-use", tol=36.0)
    # слой привязан к низу: масштабируем по ширине, прижимаем к нижнему краю
    W, H = rgba.size
    s = w / W
    nh = round(H * s)
    r = premult_resize(rgba, (w, nh), Image.LANCZOS)
    canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if nh >= h:
        r = r.crop((0, nh - h, w, nh))
        canvas.paste(r, (0, 0))
    else:
        canvas.paste(r, (0, h - nh))
    canvas = enhance(canvas, sat=1.1, con=1.05)
    canvas = binarize_alpha(canvas, 128)
    a = np.asarray(canvas)
    idx = pal_map(a[..., :3].astype(np.float32), dither=0)
    rgb = PAL[idx].astype(np.uint8)
    out = np.concatenate([rgb, a[..., 3:4]], axis=-1)
    out[a[..., 3] == 0] = 0
    return Image.fromarray(out, "RGBA"), info


def process_scene(img, w, h, dither=20.0):
    return process_bg(img, w, h, dither=dither)


# ---------------------------------------------------------------- иконка приложения
def process_appicon(img):
    """-> (icon 512 opaque, fg 432 transparent, bg 432 solid, info)"""
    rgb = img.convert("RGB")
    s = min(rgb.size)
    rgb = rgb.crop(((rgb.width - s) // 2, (rgb.height - s) // 2, (rgb.width - s) // 2 + s, (rgb.height - s) // 2 + s))
    # пиксельная версия: 128×128 в палитре, затем ×4 ближайшим соседом
    small = enhance(rgb.resize((128, 128), Image.BOX), sat=1.15, con=1.08)
    idx = pal_map(np.asarray(small, dtype=np.float32), dither=0)
    icon = Image.fromarray(PAL[idx].astype(np.uint8), "RGB").resize((512, 512), Image.NEAREST)
    # передний план: вырезка, вписанная в круг 264 px в центре холста 432
    cut, info = remove_bg(rgb, model="isnet-general-use")
    cut = crop_alpha(cut)
    a = np.asarray(cut.getchannel("A")) > 127
    ys, xs = np.nonzero(a)
    cy, cx = (a.shape[0] - 1) / 2, (a.shape[1] - 1) / 2
    rmax = np.sqrt((ys - cy) ** 2 + (xs - cx) ** 2).max() + 1
    scale = 132.0 / rmax
    nw, nh = max(1, int(cut.width * scale)), max(1, int(cut.height * scale))
    # пикселизация переднего плана с шагом 4 px (108×108 сетка)
    g = 4
    sw, sh = max(1, nw // g), max(1, nh // g)
    sm = premult_resize(cut, (sw, sh), Image.BOX)
    sm = binarize_alpha(enhance(sm, sat=1.15, con=1.08), 128)
    sm = quantize_rgba(sm, dither=False)
    sm = add_outline(sm)
    big = sm.resize((sm.width * g, sm.height * g), Image.NEAREST)
    fg = Image.new("RGBA", (432, 432), (0, 0, 0, 0))
    fg.paste(big, ((432 - big.width) // 2, (432 - big.height) // 2))
    # проверка круга безопасной зоны (с обводкой может выйти на 1 клетку — ужмём при необходимости)
    fa = np.asarray(fg.getchannel("A")) > 127
    ys, xs = np.nonzero(fa)
    r = np.sqrt((ys - 215.5) ** 2 + (xs - 215.5) ** 2).max() if len(ys) else 0
    if r > 132:
        k = 132.0 / r
        big2 = big.resize((max(1, int(big.width * k)), max(1, int(big.height * k))), Image.NEAREST)
        fg = Image.new("RGBA", (432, 432), (0, 0, 0, 0))
        fg.paste(big2, ((432 - big2.width) // 2, (432 - big2.height) // 2))
    info["fg_radius"] = float(r)
    # фон: цвет рамки исходника, приведённый к палитре
    bgc, _ = border_stats(rgb)
    bi = pal_map(np.array([[bgc]], np.float32))[0, 0]
    bg = Image.new("RGB", (432, 432), tuple(int(v) for v in PAL[bi]))
    info["bg_color"] = palette.HEX[bi]
    return icon, fg, bg, info


# ---------------------------------------------------------------- проверка палитры
def palette_ok(img):
    im = img.convert("RGBA")
    a = np.asarray(im)
    op = a[..., 3] > 0
    if not op.any():
        return True
    if not np.all((a[..., 3] == 0) | (a[..., 3] == 255)):
        return False
    cols = np.unique(a[op][:, :3].reshape(-1, 3), axis=0)
    return all(tuple(int(v) for v in c) in PAL_SET for c in cols)


# ---------------------------------------------------------------- листы (несколько предметов на одной картинке)
def _row_sizes(rows, cols, n_items):
    sizes = []
    left = n_items
    for _ in range(rows):
        if left <= 0:
            break
        sizes.append(min(cols, left))
        left -= cols
    return sizes


def slice_sheet(img, rows, cols, n_items, tol=40.0, hole_max=0.0):
    """Режет лист rows×cols на предметы: маска (rembg+ключ) -> связные компоненты (части одного
    предмета склеиваются небольшим расширением) -> крупные группы («предметы») и мелочь (искры, тени,
    отколовшиеся части — приклеиваются к ближайшему предмету или выбрасываются) -> раскладка:
    1) если крупных групп ровно n — порядок чтения: строки по разрывам по y, размеры строк должны
       совпасть с ожидаемыми (например, 4/4/4/4 или 2/2/2/1), внутри строки — по x;
    2) иначе — сетка по центрам масс в пределах общего прямоугольника всех предметов.
    Возвращает ({индекс_предмета: (RGBA-вырезка, {parts, oversize, multi})}, info)."""
    rgba, info = remove_bg(img, model="isnet-general-use", tol=tol, hole_max=0)
    a = np.asarray(rgba.getchannel("A")) > 127
    H, W = a.shape
    rgbf = np.asarray(img.convert("RGB"), dtype=np.float32)
    bgl = np.sqrt(((rgbf - np.array(info.get("bg", [255, 255, 255]), dtype=np.float32)) ** 2).sum(2)) < tol
    r = max(2, int(0.010 * max(H, W)))
    merged = ndi.binary_dilation(a, iterations=r)
    lab, n = ndi.label(merged)
    groups = []
    for li, sl in enumerate(ndi.find_objects(lab), start=1):
        if sl is None:
            continue
        comp = (lab[sl] == li) & a[sl]
        area = int(comp.sum())
        if area < 0.0003 * H * W:
            continue
        ys, xs = np.nonzero(comp)
        groups.append(dict(label=li, area=area, cy=float(ys.mean() + sl[0].start), cx=float(xs.mean() + sl[1].start),
                           y0=sl[0].start, y1=sl[0].stop, x0=sl[1].start, x1=sl[1].stop, parts=[li]))
    chh, cww = H / rows, W / cols
    groups.sort(key=lambda g: -g["area"])
    if groups:
        top = [g["area"] for g in groups[:n_items]]
        ref = float(np.median(top))
    else:
        ref = 1.0
    major = [g for g in groups if g["area"] >= 0.12 * ref]
    minor = [g for g in groups if g["area"] < 0.12 * ref]
    # мелочь — к ближайшему предмету, если рядом (зазор < четверти ячейки)
    for g in minor:
        best, bd = None, 1e9
        for m in major:
            dx = max(0, max(m["x0"], g["x0"]) - min(m["x1"], g["x1"]))
            dy = max(0, max(m["y0"], g["y0"]) - min(m["y1"], g["y1"]))
            d = max(dx, dy)
            if d < bd:
                best, bd = m, d
        if best is not None and bd < 0.25 * min(chh, cww):
            best["parts"].append(g["label"])
            best["y0"], best["y1"] = min(best["y0"], g["y0"]), max(best["y1"], g["y1"])
            best["x0"], best["x1"] = min(best["x0"], g["x0"]), max(best["x1"], g["x1"])
    assign, method = {}, "grid"
    want = _row_sizes(rows, cols, n_items)
    if len(major) == n_items and len(want) > 0:
        gs = sorted(major, key=lambda g: g["cy"])
        ys = [g["cy"] for g in gs]
        k = len(want) - 1
        cuts = sorted(sorted(range(1, len(ys)), key=lambda j: -(ys[j] - ys[j - 1]))[:k])
        rows_l, prev = [], 0
        for c in cuts + [len(gs)]:
            rows_l.append(sorted(gs[prev:c], key=lambda g: g["cx"]))
            prev = c
        if [len(x) for x in rows_l] == want:
            flat = [g for row in rows_l for g in row]
            assign = {j: [g] for j, g in enumerate(flat)}
            method = "reading-order"
    if not assign and major:
        # сетка в пределах общего прямоугольника предметов (поля листа бывают неравными)
        X0 = min(g["x0"] for g in major); X1 = max(g["x1"] for g in major)
        Y0 = min(g["y0"] for g in major); Y1 = max(g["y1"] for g in major)
        gw, gh = max(1.0, (X1 - X0) / cols), max(1.0, (Y1 - Y0) / rows)
        cells = {}
        for g in major:
            rr = min(rows - 1, max(0, int((g["cy"] - Y0) // gh)))
            cc = min(cols - 1, max(0, int((g["cx"] - X0) // gw)))
            cells.setdefault(rr * cols + cc, []).append(g)
        for idx in range(min(n_items, rows * cols)):
            gs = sorted(cells.get(idx, []), key=lambda g: -g["area"])
            if gs:
                assign[idx] = gs[:1] + [g for g in gs[1:] if g["area"] >= 0.6 * gs[0]["area"]]
        info["extra"] = sum(len(v) for kk, v in cells.items() if kk >= n_items)
    out = {}
    arr0 = np.asarray(rgba)
    for idx, gs in assign.items():
        mask = np.zeros_like(a)
        for g in gs:
            sl = (slice(g["y0"], g["y1"]), slice(g["x0"], g["x1"]))
            mask[sl] |= np.isin(lab[sl], g["parts"])
        mask &= a
        if not mask.any():
            continue
        if hole_max and hole_max > 0:
            mask, _ = fill_mask_holes(mask, bgl, hole_max if light_color(info.get("bg", [255, 255, 255])) else 0.0)
        ys, xs = np.nonzero(mask)
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        arr = arr0.copy()
        arr[..., 3] = 255
        arr[~mask, 3] = 0
        cut = Image.fromarray(arr[y0:y1, x0:x1], "RGBA")
        # предмет, вылезающий далеко за размер ячейки, — подозрителен (слипшиеся предметы)
        over = max(0, (x1 - x0) - 1.35 * cww) + max(0, (y1 - y0) - 1.35 * chh)
        out[idx] = (cut, {"parts": sum(len(g["parts"]) for g in gs), "oversize": bool(over > 0), "multi": len(gs) > 1})
    info.update(found=len(out), groups=len(groups), major=len(major), method=method)
    info.setdefault("extra", max(0, len(major) - n_items))
    return out, info


def sprite_fit(cut, bw, bh, sat=1.18, con=1.10):
    """Вписывает вырезку в рамку bw×bh (вместе с обводкой); холст — впритык."""
    W, H = cut.size
    s = min((bw - 2) / W, (bh - 2) / H)
    cw, ch = max(1, round(W * s)), max(1, round(H * s))
    q = mode_downscale(cut, cw, ch, sat=sat, con=con)
    canvas = Image.new("RGBA", (cw + 2, ch + 2), (0, 0, 0, 0))
    canvas.paste(q, (1, 1))
    return add_outline(canvas)
