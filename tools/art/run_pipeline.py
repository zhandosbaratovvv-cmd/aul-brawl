#!/usr/bin/env python3
"""Арт-пайплайн «Наурыз: Жеті дәм»: манифест -> AI Horde -> обработка -> assets/.

Возобновляемый: всё состояние в tools/art/state.json (id заданий Horde, сиды, статусы),
его можно убить и запустить снова в любой момент:
    nohup python3 tools/art/run_pipeline.py > /dev/null 2>&1 &
Лог: tools/cache/pipeline.log. Ручные решения ревью: tools/art/overrides.json (через review.py).
"""
import json, os, sys, time, signal, traceback, shutil, fcntl

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import config as C  # noqa: E402
import horde  # noqa: E402

R = C.R
MANIFEST = f"{R}/assets/art_manifest.json"
STATE = f"{HERE}/state.json"
OVR = f"{HERE}/overrides.json"
PROMPTS = f"{R}/assets/prompts.json"
CACHE = f"{R}/tools/cache"
LOGF = f"{CACHE}/pipeline.log"
PIDF = f"{CACHE}/pipeline.pid"
RAW, PROC, CUT = f"{CACHE}/raw", f"{CACHE}/proc", f"{CACHE}/cut"
SRC = f"{R}/assets/_src"
GEMINI = f"{R}/docs/GEMINI_PROMPTS.md"
for d in (CACHE, RAW, PROC, CUT, SRC):
    os.makedirs(d, exist_ok=True)

MAX_INFLIGHT = int(os.environ.get("ART_MAX_INFLIGHT", "6"))
POLL_S = 20
# доля площади объекта, до которой замкнутые области цвета фона считаются частью объекта (белое на белом)
HOLE_MAX = {"char": 0.2, "enemy": 0.2, "boss": 0.2, "portrait": 0.2, "prop": 0.15, "icon": 0.3, "proj": 0.9}
SLOW_MODELS = {"Z-Image-Turbo", "Flux.1-Schnell fp8 (Compact)", "Qwen-Image_fp8"}
MAX_SLOW = int(os.environ.get("ART_MAX_SLOW", "3"))
REQ_TIMEOUT_S = 100 * 60
OUTAGE_S = 30 * 60
SPRITE_KINDS = ("char", "enemy", "boss", "prop", "portrait", "icon")

_stop = False


def log(*a):
    s = time.strftime("%Y-%m-%d %H:%M:%S ") + " ".join(str(x) for x in a)
    with open(LOGF, "a") as f:
        f.write(s + "\n")
    if os.isatty(1):
        print(s, flush=True)


def rel(p):
    return os.path.relpath(p, R) if p else p


def ab(p):
    return p if (p is None or os.path.isabs(p)) else f"{R}/{p}"


def atomic_json(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def load_json(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return default


class Pipeline:
    def __init__(self):
        self.manifest = json.load(open(MANIFEST))
        self.man = {e["id"]: e for e in self.manifest}
        self.order = C.priority_groups(self.manifest)
        base_ids = sorted(self.man, key=lambda i: self.order[i][1])
        # листы (несколько предметов на одной картинке) — псевдозаписи перед первым своим предметом
        self.sheets = {sh["id"]: sh for sh in C.build_sheets(self.manifest, self.order)}
        self.sheet_of = {}
        first = {}
        for sid, sh in self.sheets.items():
            self.man[sid] = dict(sh, out=None, prompt="", negative=C.SHEET_NEG)
            self.order[sid] = self.order[sh["items"][0]]
            # у нескольких листов может быть общий первый предмет (лист снарядов и его замены)
            first.setdefault(sh["items"][0], []).append(sid)
            for it in sh["items"]:
                self.sheet_of[it] = sid
        self.ids = []
        for i in base_ids:
            self.ids.extend(first.get(i, []))
            self.ids.append(i)
        self.state = load_json(STATE, {"version": 1, "entries": {}, "requests": {}, "meta": {}})
        self.state.setdefault("meta", {})
        for i in self.ids:
            self.state["entries"].setdefault(i, {"attempts": [], "chosen": None, "chosen_by": None, "exported": None})
        self.ovr, self.ovr_mtime = {}, 0
        self.dirty = True
        self.last_ok = time.time()
        self.backoff_until = 0
        self.last_prompts_export = 0
        self.model_status = {}
        self.model_status_t = 0
        self.proc_mod = None

    # ------------------------------------------------------------ overrides
    def reload_ovr(self):
        try:
            m = os.path.getmtime(OVR)
        except FileNotFoundError:
            return
        if m != self.ovr_mtime:
            self.ovr = load_json(OVR, {})
            self.ovr_mtime = m
            log("overrides reloaded:", len(self.ovr), "entries")
            for i in self.ids:
                ent = self.state["entries"][i]
                o = self.ov(i)
                # переобработка (смена flip / rembg / допуска ключа)
                tok = int(o.get("reprocess", 0))
                if tok != int(ent.get("reprocess", 0)):
                    for a in ent["attempts"]:
                        if a.get("sheet"):
                            # предмет с листа переобрабатывается вместе со своим листом (режется заново)
                            for sa in self.state["entries"].get(a["sheet"], {}).get("attempts", []):
                                if f"{a['sheet']}:{sa['seed']}" == a.get("sheet_key") and sa["status"] == "processed":
                                    sa["status"] = "downloaded"
                            continue
                        if a["status"] == "processed" or (a["status"] == "invalid" and str(a.get("err", "")).startswith("process")):
                            a["status"] = "downloaded"
                    ent["reprocess"] = tok
                    self.dirty = True
                    log(f"reprocess {i} (token {tok})")
                # ещё не отправленные попытки получают актуальные модель/промпт/размер
                cf = self.conf(i)
                for a in ent["attempts"]:
                    if a["status"] == "new":
                        for key in ("model", "prompt", "negative", "w", "h", "extra"):
                            if a.get(key) != cf[key]:
                                a[key] = cf[key]
                                self.dirty = True
                # картинки, добавленные вручную (например, из Gemini)
                have = {a.get("raw") for a in ent["attempts"]}
                for path in o.get("manual", []):
                    if path not in have:
                        k = len(ent["attempts"])
                        ent["attempts"].append(dict(k=k, seed=-(k + 1), model="manual", prompt="", negative="", w=0, h=0,
                                                    extra={}, status="downloaded", req=None, tries=0, raw=path))
                        self.dirty = True
                        log(f"manual image registered {i}: {path}")
                # ручной выбор мог поменяться
                self.choose(i)

    def ov(self, i):
        return self.ovr.get(i, {})

    # ------------------------------------------------------------ конфигурация записи
    def conf(self, i):
        e = self.man[i]
        o = self.ov(i)
        kind = e["kind"]
        if kind == "sheet":
            more = int(o.get("more", 0))
            w, h = o.get("size") or (e["w"], e["h"])
            return dict(model=o.get("model") or C.SHEET_MODEL, prompt=o.get("prompt_raw") or C.sheet_prompt(e, self.man),
                        negative=o.get("negative_raw") or C.SHEET_NEG, w=w, h=h, extra=dict(o.get("params", {})),
                        variants=1, target=1 + more, cap=3 + more)
        model = o.get("model") or C.KIND_MODEL.get(kind, C.DEFAULT_MODEL)
        base = dict(e)
        if o.get("prompt"):
            base["prompt"] = o["prompt"]
        if o.get("negative"):
            base["negative"] = o["negative"]
        prompt, neg = C.build_prompt(base, model)
        if o.get("prompt_raw"):
            prompt = o["prompt_raw"]
        if o.get("negative_raw") is not None and o.get("negative_raw") != "":
            neg = o["negative_raw"]
        w, h = o.get("size") or C.GEN_SIZE[kind]
        extra = {}
        if kind == "tex" and model not in ("Z-Image-Turbo", "Flux.1-Schnell fp8 (Compact)", "Qwen-Image_fp8"):
            extra["tiling"] = True
        extra.update(o.get("params", {}))
        variants = int(e.get("variants", 1))
        if i == "hero":
            variants = max(variants, 4)
        return dict(model=model, prompt=prompt, negative=neg, w=w, h=h, extra=extra, variants=variants,
                    target=variants + int(o.get("more", 0)), cap=C.MAX_ATTEMPTS + int(o.get("more", 0)))

    # ------------------------------------------------------------ учёт попыток
    @staticmethod
    def is_live(a):
        return a["status"] in ("new", "submitted", "downloaded")

    @staticmethod
    def is_done(a):
        return a["status"] == "processed"

    def rejected(self, i):
        return set(int(s) for s in self.ov(i).get("reject", []))

    def good(self, i):
        ent = self.state["entries"][i]
        rj = self.rejected(i)
        return [a for a in ent["attempts"] if self.is_done(a) and a["seed"] not in rj and not a.get("hard")]

    def candidates(self, i):
        ent = self.state["entries"][i]
        rj = self.rejected(i)
        return [a for a in ent["attempts"] if self.is_done(a) and a["seed"] not in rj]

    def plan(self):
        """Создаёт новые попытки там, где их не хватает."""
        for i in self.ids:
            ent = self.state["entries"][i]
            at = ent["attempts"]
            # принятое вручную — больше ничего не генерируем
            if self.ov(i).get("accept") and ent.get("chosen") is not None:
                for a in at:
                    if a["status"] == "new":
                        a["status"] = "skipped"
                        self.dirty = True
                continue
            # предмет листа ждёт свой лист
            if i in self.sheet_of and self.sheet_pending(self.sheet_of[i]):
                for a in at:
                    if a["status"] == "new":
                        a["status"] = "skipped"
                        self.dirty = True
                continue
            cf = self.conf(i)
            live = [a for a in at if self.is_live(a)]
            done = [a for a in at if self.is_done(a)]
            tech = [a for a in at if a["status"] in ("invalid", "failed")]
            if len(tech) >= C.MAX_TECH_FAILS:
                continue
            produced = len(done) + len(live)
            want = 0
            if produced < cf["target"]:
                want = cf["target"] - produced
            elif not live and not self.good(i) and produced < cf["cap"]:
                want = 1
            want = min(want, max(0, cf["cap"] - produced))
            for _ in range(want):
                k = len(at)
                seed = C.seed_for(i) + k
                at.append(dict(k=k, seed=seed, model=cf["model"], prompt=cf["prompt"], negative=cf["negative"],
                               w=cf["w"], h=cf["h"], extra=cf["extra"], status="new", req=None, tries=0))
                self.dirty = True

    def sheet_pending(self, sid):
        """Лист ещё в работе (или ещё не пробовался)."""
        at = self.state["entries"][sid]["attempts"]
        if any(self.is_live(a) for a in at):
            return True
        if not any(self.is_done(a) for a in at):
            tech = [a for a in at if a["status"] in ("invalid", "failed")]
            return len(tech) < C.MAX_TECH_FAILS
        return False

    # ------------------------------------------------------------ Horde
    def inflight(self):
        return len(self.state["requests"])

    def refresh_models(self):
        if time.time() - self.model_status_t < 600:
            return
        try:
            ms = horde.models_status()
            self.model_status = {m["name"]: m for m in ms}
            self.model_status_t = time.time()
            self.last_ok = time.time()
        except horde.HordeError as ex:
            log("models status error:", ex)
            self.model_status_t = time.time() - 480

    def pick_model(self, model):
        """Если у модели нет воркеров — запасная."""
        if not self.model_status:
            return model
        chain = [model] + C.FALLBACK.get(model, [])
        for m in chain:
            st = self.model_status.get(m)
            if st and st.get("count", 0) > 0:
                return m
        return model

    def submit_some(self):
        if time.time() < self.backoff_until:
            return
        for i in self.ids:
            if self.inflight() >= MAX_INFLIGHT:
                return
            ent = self.state["entries"][i]
            new = [a for a in ent["attempts"] if a["status"] == "new"]
            if not new:
                continue
            # предмет ждёт свой лист (в т.ч. лист-исправление) — поштучно не отправляем
            if i in self.sheet_of and self.sheet_pending(self.sheet_of[i]):
                for a in new:
                    a["status"] = "skipped"
                self.dirty = True
                continue
            # принятое вручную — тоже не отправляем
            if self.ov(i).get("accept") and ent.get("chosen") is not None:
                for a in new:
                    a["status"] = "skipped"
                self.dirty = True
                continue
            # медленные модели (длинная очередь) не должны занимать все слоты
            if new[0]["model"] in SLOW_MODELS:
                slow = sum(1 for r in self.state["requests"].values() if r.get("model") in SLOW_MODELS)
                if slow >= MAX_SLOW:
                    continue
            # группируем последовательные сиды в один запрос
            group = [new[0]]
            nper = int(self.ov(i).get("n_per_request", C.N_PER_REQUEST))
            for a in new[1:]:
                if len(group) >= nper:
                    break
                if a["seed"] == group[-1]["seed"] + 1 and a["model"] == group[0]["model"] and a["prompt"] == group[0]["prompt"]:
                    group.append(a)
            a0 = group[0]
            model = self.pick_model(a0["model"])
            if model != a0["model"]:
                log(f"model fallback {i}: {a0['model']} -> {model}")
                for a in group:
                    a["model"] = model
            # AI Horde: при n>1 сиды картинок = base+1 … base+n (при n=1 — сам base),
            # поэтому для группы передаём base = первый сид − 1, и сиды совпадают с нашими
            base_seed = a0["seed"] - 1 if len(group) > 1 else a0["seed"]
            params = horde.build_params(model, a0["w"], a0["h"], base_seed, a0.get("extra"))
            params["n"] = len(group)
            if len(group) > 1:
                params["seed_variation"] = 1
            try:
                jid, warns = horde.submit(a0["prompt"], a0["negative"], model, params)
            except horde.HordeError as ex:
                log(f"submit error {i} k={a0['k']}: {ex}")
                if ex.retry or ex.status in (429,):
                    self.backoff_until = time.time() + 90
                    return
                for a in group:
                    a["tries"] += 1
                    if a["tries"] >= 3:
                        a["status"] = "failed"
                        a["err"] = str(ex)[:300]
                self.dirty = True
                continue
            self.last_ok = time.time()
            now = time.time()
            self.state["requests"][jid] = dict(entry=i, ks=[a["k"] for a in group], model=model, t_sub=now,
                                               t_check=now, impossible=0, last={})
            for a in group:
                a["status"] = "submitted"
                a["req"] = jid
                a["t_sub"] = now
            log(f"submitted {i} seeds={[a['seed'] for a in group]} model={model} job={jid} warn={[w.get('code') for w in warns]}")
            self.dirty = True
            time.sleep(1.5)

    def requeue(self, jid, why, tech=True, new_model=None):
        rq = self.state["requests"].pop(jid, None)
        if not rq:
            return
        ent = self.state["entries"][rq["entry"]]
        for k in rq["ks"]:
            a = ent["attempts"][k]
            if a["status"] != "submitted":
                continue
            if tech:
                a["tries"] += 1
            if new_model:
                a["model"] = new_model
            if a["tries"] >= 3:
                a["status"] = "failed"
                a["err"] = why
            else:
                a["status"] = "new"
                a["req"] = None
        log(f"requeue {rq['entry']} job={jid}: {why}")
        self.dirty = True

    def poll(self):
        now = time.time()
        for jid in list(self.state["requests"]):
            rq = self.state["requests"].get(jid)
            if not rq:
                continue
            wait = rq.get("last", {}).get("wait_time", 0) or 0
            interval = POLL_S if wait < 600 else 40
            if now - rq["t_check"] < interval:
                continue
            rq["t_check"] = now
            try:
                c = horde.check(jid)
                self.last_ok = time.time()
            except horde.HordeError as ex:
                if ex.status == 404:
                    self.requeue(jid, "404 vanished")
                else:
                    log(f"check error {rq['entry']} {jid}: {ex}")
                    if ex.status == 429:
                        self.backoff_until = time.time() + 60
                        return
                continue
            rq["last"] = {k: c.get(k) for k in ("waiting", "processing", "finished", "done", "wait_time", "queue_position", "eligible_workers")}
            if c.get("faulted"):
                self.requeue(jid, "faulted")
                continue
            if not c.get("is_possible", True):
                rq["impossible"] = rq.get("impossible", 0) + 1
                if rq["impossible"] >= 4:
                    horde.cancel(jid)
                    fb = C.FALLBACK.get(rq["model"], [C.DEFAULT_MODEL])
                    nm = next((m for m in fb if m != rq["model"]), C.DEFAULT_MODEL)
                    self.requeue(jid, f"impossible on {rq['model']}", tech=False, new_model=nm)
                continue
            rq["impossible"] = 0
            if c.get("done"):
                self.collect(jid)
                continue
            if now - rq["t_sub"] > REQ_TIMEOUT_S and not c.get("processing"):
                horde.cancel(jid)
                self.requeue(jid, "timeout")
            time.sleep(0.4)
        self.dirty = True

    def collect(self, jid):
        rq = self.state["requests"][jid]
        i = rq["entry"]
        ent = self.state["entries"][i]
        try:
            st = horde.status(jid)
        except horde.HordeError as ex:
            log(f"status error {i} {jid}: {ex}")
            if ex.status == 404:
                self.requeue(jid, "status 404")
            return
        gens = st.get("generations", [])
        got = 0
        # сопоставляем картинки попыткам по сиду (порядок в ответе произвольный)
        free = list(rq["ks"])
        pairs = []
        for g in gens:
            try:
                gs = int(g.get("seed"))
            except (TypeError, ValueError):
                gs = None
            k = next((k for k in free if ent["attempts"][k]["seed"] == gs), None)
            if k is not None:
                free.remove(k)
                pairs.append((k, g))
        for g in gens:
            if any(g is pg for _, pg in pairs):
                continue
            if free:
                pairs.append((free.pop(0), g))
        for k, g in pairs:
            a = ent["attempts"][k]
            a["worker"] = g.get("worker_name")
            a["gen_seed"] = g.get("seed")
            a["model_used"] = g.get("model")
            a["t_done"] = time.time()
            if g.get("censored"):
                a["status"] = "invalid"
                a["err"] = "censored"
                log(f"censored {i} seed={a['seed']}")
                got += 1
                continue
            path = f"{RAW}/{i}__{a['seed']}.webp"
            try:
                horde.download(g["img"], path)
            except horde.HordeError as ex:
                a["status"] = "invalid"
                a["err"] = f"download: {ex}"
                log(f"download failed {i} seed={a['seed']}: {ex}")
                got += 1
                continue
            a["raw"] = rel(path)
            a["status"] = "downloaded"
            got += 1
            log(f"done {i} seed={a['seed']} worker={a['worker']} in {a['t_done'] - a.get('t_sub', a['t_done']):.0f}s")
        # недополученные — снова в очередь
        for k in free:
            a = ent["attempts"][k]
            if a["status"] == "submitted":
                a["status"] = "new"
                a["req"] = None
                a["tries"] += 1
        self.state["requests"].pop(jid, None)
        self.dirty = True

    # ------------------------------------------------------------ обработка
    def P(self):
        if self.proc_mod is None:
            import process
            self.proc_mod = process
        return self.proc_mod

    def process_pending(self, limit=4):
        n = 0
        for i in self.ids:
            ent = self.state["entries"][i]
            for a in ent["attempts"]:
                if a["status"] == "downloaded" and a.get("sheet"):
                    continue  # такие попытки обрабатывает только их лист
                if a["status"] == "downloaded":
                    try:
                        self.process_attempt(i, a)
                    except Exception as ex:  # noqa
                        a["status"] = "invalid"
                        a["err"] = f"process: {ex}"
                        log(f"process error {i} seed={a['seed']}: {ex}\n{traceback.format_exc()}")
                    self.dirty = True
                    self.choose(i)
                    n += 1
                    if n >= limit:
                        return

    def process_attempt(self, i, a):
        from PIL import Image
        P = self.P()
        e = self.man[i]
        kind = e["kind"]
        img = Image.open(ab(a["raw"]))
        img.load()
        img = img.convert("RGB")
        # ручное кадрирование конкретной картинки (доли ширины/высоты), например один предмет из нескольких
        crop = (self.ov(i).get("crop") or {}).get(str(a["seed"]))
        if crop:
            W0, H0 = img.size
            img = img.crop((int(crop[0] * W0), int(crop[1] * H0), int(crop[2] * W0), int(crop[3] * H0)))
        if self.ov(i).get("flip"):
            img = img.transpose(Image.FLIP_LEFT_RIGHT)
        br = P.blank_reason(img)
        if br:
            a["status"] = "invalid"
            a["err"] = br
            log(f"blank {i} seed={a['seed']}: {br}")
            return
        base = f"{i}__{a['seed']}"
        flags, info, hard = [], {}, False
        if kind == "sheet":
            return self.process_sheet(i, a, img)
        if kind == "proj":
            rgba, info = P.remove_bg(img, model="isnet-general-use",
                                     hole_max=float(self.ov(i).get("hole_max", HOLE_MAX["proj"])))
            cut = P.crop_alpha(rgba)
            out = P.sprite_fit(cut, int(e["box_w"]), int(e["box_h"]))
            src = P.src_image(cut)
            cp = f"{CUT}/{base}.png"
            src.save(cp)
            a["cut"] = rel(cp)
            a["cut_size"] = list(src.size)
        elif kind in SPRITE_KINDS:
            model = "isnet-general-use"
            ovm = self.ov(i).get("rembg")
            if ovm:
                model = ovm
            rgba, info = P.remove_bg(img, model=model, tol=float(self.ov(i).get("key_tol", 42)),
                                     hole_max=float(self.ov(i).get("hole_max", HOLE_MAX.get(kind, 0.2))))
            edges = P.touches_edge(rgba, margin=3)
            cut = P.crop_alpha(rgba)
            # слишком тёмный спрайт (вспышка попадания — умножение цвета): уровни + гамма
            lf = self.ov(i).get("lift")
            if lf:
                cut, li = P.lift_levels(cut, **(lf if isinstance(lf, dict) else {}))
                info.update(li)
            ncomp, second = P.components_info(cut)
            info.update(ncomp=ncomp, second=round(second, 3))
            fgf = info.get("fg_frac", 0)
            ed = [k for k, v in edges.items() if v and not (kind == "portrait" and k != "top")]
            if ed:
                flags.append("edge:" + "".join(x[0] for x in ed))
                if any(x != "bottom" for x in ed):
                    hard = True
            if second > 0.30:
                flags.append("multi")
                hard = True
            if fgf < 0.015:
                flags.append("tiny")
                hard = True
            if fgf > 0.80:
                flags.append("nobg")
                hard = True
            if info.get("border_uniform", 1) < 0.8:
                flags.append("busybg")
            if kind in ("icon", "portrait"):
                margin = 1 if kind == "icon" else 0
                out = P.sprite_from_cutout(cut, box=int(e["target"]), margin=margin)
            else:
                out = P.sprite_from_cutout(cut, target_h=int(e["target_h"]))
            src = P.src_image(cut)
            cp = f"{CUT}/{base}.png"
            src.save(cp)
            a["cut"] = rel(cp)
            a["cut_size"] = list(src.size)
            if kind == "char":
                ar = cut.height / max(1, cut.width)
                if ar < 1.2:
                    flags.append("wide")
        elif kind == "tex":
            out, info = P.process_tex(img, int(e["target"]))
            if info.get("seam_final", 0) > 2.5:
                flags.append("seam")
        elif kind == "bg":
            out = P.process_bg(img, int(e["w"]), int(e["h"]))
        elif kind == "bg_mid":
            out, info = P.process_bg_mid(img, int(e["w"]), int(e["h"]))
            fgf = info.get("fg_frac", 0)
            if fgf < 0.05 or fgf > 0.85:
                flags.append("mask")
                hard = True
        elif kind == "scene":
            out = P.process_scene(img, int(e["w"]), int(e["h"]))
        elif kind == "appicon":
            icon, fg, bgc, info = P.process_appicon(img)
            fgp, bgp = f"{PROC}/{base}_fg.png", f"{PROC}/{base}_bg.png"
            fg.save(fgp)
            bgc.save(bgp)
            a["proc_fg"], a["proc_bg"] = rel(fgp), rel(bgp)
            out = icon
            cut = None
        else:
            raise ValueError(f"unknown kind {kind}")
        if not P.palette_ok(out):
            raise ValueError("palette check failed")
        pp = f"{PROC}/{base}.png"
        out.save(pp)
        a["proc"] = rel(pp)
        a["size"] = list(out.size)
        a["flags"] = flags
        a["hard"] = hard
        a["info"] = {k: v for k, v in info.items() if k in ("method", "fg_frac", "border_uniform", "ncomp", "second", "seam_raw", "seam_fixed", "seam_final", "bg_color", "rembg", "lift")}
        score = 1.0 - (0.6 if hard else 0) - 0.15 * len([f for f in flags if f in ("busybg", "wide", "seam", "edge:b")])
        a["score"] = round(score, 3)
        a["status"] = "processed"
        a["t_proc"] = round(time.time(), 3)
        log(f"processed {i} seed={a['seed']} size={out.size} flags={flags}")

    def process_sheet(self, sid, a, img):
        P = self.P()
        sh = self.man[sid]
        items = sh["items"]
        cuts, info = P.slice_sheet(img, sh["rows"], sh["cols"], len(items), hole_max=0.0)
        sbg = info.get("bg", [255, 255, 255])
        prev = img.copy()
        prev.thumbnail((768, 768))
        pp = f"{PROC}/{sid}__{a['seed']}.png"
        prev.save(pp)
        a["proc"] = rel(pp)
        a["size"] = list(img.size)
        key = f"{sid}:{a['seed']}"
        # ручная раскладка после ревью: map[seed] = [id предмета или null для каждой ячейки по порядку чтения]
        mp = (self.ov(sid).get("map") or {}).get(str(a["seed"]))
        assigned = set()
        for idx, (cut, cinfo) in cuts.items():
            if mp is not None:
                it = mp[idx] if idx < len(mp) else None
            else:
                it = items[idx] if idx < len(items) else None
            if not it or it not in self.man:
                continue
            assigned.add(it)
            ie = self.man[it]
            ient = self.state["entries"][it]
            ia = next((x for x in ient["attempts"] if x.get("sheet_key") == key), None)
            if ia is None:
                ia = dict(k=len(ient["attempts"]), seed=a["seed"] * 100 + idx, model=a["model"], prompt=a["prompt"],
                          negative=a["negative"], w=a["w"], h=a["h"], extra=a.get("extra", {}), req=None, tries=0,
                          sheet=sid, sheet_key=key, cell=idx, raw=a["raw"], gen_seed=a.get("gen_seed"), worker=a.get("worker"),
                          t_done=a.get("t_done"))
                ient["attempts"].append(ia)
            else:
                ia.update(seed=a["seed"] * 100 + idx, cell=idx)
            if self.ov(it).get("flip"):
                from PIL import Image
                cut = cut.transpose(Image.FLIP_LEFT_RIGHT)
            if self.ov(it).get("largest"):
                # в ячейке два предмета — берём только самый крупный
                cut = P.keep_largest(cut)
                cinfo = dict(cinfo, multi=False)
            fl = []
            if cinfo.get("oversize"):
                fl.append("oversize")
            if cinfo.get("multi"):
                fl.append("multi")
            # дырки (белое на белом) — по правилам самого предмета
            hm = float(self.ov(it).get("hole_max", self.ov(sid).get("hole_max", HOLE_MAX.get(ie["kind"], 0.2))))
            cut, nfill = P.refill_cut(cut, sbg, hm)
            lf = self.ov(it).get("lift")
            if lf:
                cut, _ = P.lift_levels(cut, **(lf if isinstance(lf, dict) else {}))
            if ie["kind"] == "proj":
                out = P.sprite_fit(cut, int(ie["box_w"]), int(ie["box_h"]))
            elif ie.get("target_h"):
                out = P.sprite_from_cutout(cut, target_h=int(ie["target_h"]))
            else:
                out = P.sprite_from_cutout(cut, box=int(ie["target"]), margin=1)
            if not P.palette_ok(out):
                raise ValueError(f"palette check failed for {it}")
            base = f"{it}__{ia['seed']}"
            op, cp = f"{PROC}/{base}.png", f"{CUT}/{base}.png"
            out.save(op)
            src = P.src_image(cut)
            src.save(cp)
            ia.update(status="processed", proc=rel(op), cut=rel(cp), cut_size=list(src.size), size=list(out.size),
                      flags=fl, hard=False, score=round(1.0 - 0.15 * len(fl), 3), info={"parts": cinfo.get("parts")},
                      t_proc=round(time.time(), 3))
            self.choose(it)
        # предметы листа, которым в этом варианте не досталось ячейки: их попытки из этого листа недействительны
        for it in items:
            if it in assigned:
                continue
            for x in self.state["entries"][it]["attempts"]:
                if x.get("sheet_key") == key and x["status"] != "invalid":
                    x["status"] = "invalid"
                    x["err"] = "sheet: no cell"
                    self.choose(it)
        found = len(assigned) if mp is not None else info.get("found", 0)
        a["flags"] = [f"found:{found}/{len(items)}"] + ([f"extra:{info['extra']}"] if info.get("extra") else [])
        a["hard"] = found < len(items) / 2
        a["info"] = {k: v for k, v in info.items() if k in ("method", "found", "groups", "major", "extra", "fg_frac")}
        a["score"] = round(found / len(items), 3)
        a["status"] = "processed"
        log(f"processed sheet {sid} seed={a['seed']} found={found}/{len(items)} method={info.get('method')} groups={info.get('groups')} major={info.get('major')}")

    # ------------------------------------------------------------ выбор и экспорт
    def choose(self, i):
        if self.man[i]["kind"] == "sheet":
            return
        # hold: новые варианты не экспортируются автоматически, пока не выбран вручную (текущий файл остаётся)
        if self.ov(i).get("hold") and self.ov(i).get("choose") is None:
            return
        ent = self.state["entries"][i]
        cands = self.candidates(i)
        if not cands:
            if ent.get("chosen") is not None:
                ent["chosen"] = None
                ent["chosen_by"] = None
                self.dirty = True
            return
        o = self.ov(i)
        pick, by = None, "auto"
        if o.get("choose") is not None:
            pick = next((a for a in cands if a["seed"] == int(o["choose"])), None)
            by = "manual"
        if pick is None:
            pick = max(cands, key=lambda a: (a.get("score", 0), -a["k"]))
            by = "auto"
        # переобработанная картинка (тот же сид, новая обработка) тоже выгружается заново
        if (ent.get("chosen") != pick["seed"] or ent.get("exported") != pick["seed"] or ent.get("chosen_by") != by
                or ent.get("exported_t") != pick.get("t_proc")):
            ent["chosen"] = pick["seed"]
            ent["chosen_by"] = by
            self.export(i, pick)
            ent["exported"] = pick["seed"]
            ent["exported_t"] = pick.get("t_proc")
            self.dirty = True

    def export(self, i, a):
        e = self.man[i]
        out = f"{R}/{e['out']}"
        os.makedirs(os.path.dirname(out), exist_ok=True)
        shutil.copyfile(ab(a["proc"]), out)
        if e["kind"] == "appicon":
            d = os.path.dirname(out)
            shutil.copyfile(ab(a["proc_fg"]), f"{d}/icon_fg.png")
            shutil.copyfile(ab(a["proc_bg"]), f"{d}/icon_bg.png")
        if a.get("cut"):
            shutil.copyfile(ab(a["cut"]), f"{SRC}/{i}.png")
        log(f"exported {i} seed={a['seed']} -> {e['out']}")

    # ------------------------------------------------------------ отчёты
    def entry_status(self, i):
        ent = self.state["entries"][i]
        at = ent["attempts"]
        if ent.get("chosen") is not None:
            if self.ov(i).get("accept"):
                return "accepted"
            if any(self.is_live(a) for a in at):
                return "done+generating"
            return "done"
        if any(self.is_live(a) for a in at):
            return "generating"
        tech = [a for a in at if a["status"] in ("invalid", "failed")]
        if len(tech) >= C.MAX_TECH_FAILS or len([a for a in at if self.is_done(a)]) >= self.conf(i)["cap"]:
            return "failed"
        return "pending"

    def export_prompts(self, force=False):
        if not force and time.time() - self.last_prompts_export < 30:
            return
        out = []
        for i in self.ids:
            e = self.man[i]
            ent = self.state["entries"][i]
            cf = self.conf(i)
            at = ent["attempts"]
            o = self.ov(i)
            ch = next((a for a in at if a["seed"] == ent.get("chosen")), None)
            src = ch or (at[-1] if at else None)
            rec = dict(id=i, kind=e["kind"], out=e.get("out"), group=self.order[i][0],
                       prompt=(src or cf)["prompt"], negative=(src or cf)["negative"],
                       model=(src or cf)["model"],
                       params=horde.build_params((src or cf)["model"], (src or cf)["w"], (src or cf)["h"], (src or {}).get("seed", C.seed_for(i)), (src or cf).get("extra")),
                       base_seed=C.seed_for(i), variants=cf["variants"],
                       seeds=[dict(seed=a["seed"], gen_seed=a.get("gen_seed"), model=a.get("model"), status=a["status"], flags=a.get("flags", []), err=a.get("err"),
                                   rejected=a["seed"] in self.rejected(i), worker=a.get("worker")) for a in at],
                       chosen=ent.get("chosen"), chosen_by=ent.get("chosen_by"), status=self.entry_status(i))
            if e["kind"] == "sheet":
                rec["items"] = e["items"]
                rec["grid"] = [e["rows"], e["cols"]]
            if ch and ch.get("sheet"):
                rec["from_sheet"] = ch["sheet"]
                rec["sheet_seed"] = ch["seed"] // 100
                rec["cell"] = ch.get("cell")
            if ch and ch.get("cut"):
                rec["src"] = f"assets/_src/{i}.png"
                rec["src_size"] = ch.get("cut_size")
            if ch:
                rec["size"] = ch.get("size")
            if o.get("note"):
                rec["note"] = o["note"]
            out.append(rec)
        atomic_json(PROMPTS, out)
        self.last_prompts_export = time.time()

    def write_gemini(self):
        rem = [i for i in self.ids if self.state["entries"][i].get("chosen") is None]
        lines = ["# Промпты для Gemini (резерв, если AI Horde недоступен)", "",
                 "AI Horde был недоступен больше 30 минут, поэтому ниже собраны промпты картинок, которые ещё "
                 "не сгенерированы. Их можно вставить в Gemini (или другой бесплатный генератор) по одному: "
                 "скопируйте английский промпт, сгенерируйте картинку и сохраните её как `tools/cache/raw/<id>__manual.png`; "
                 "пайплайн (`tools/art/run_pipeline.py`) сам обработает её в пиксель-арт нужного размера "
                 "(команда `python3 tools/art/review.py manual <id> <файл>`).", "",
                 f"Обновлено: {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())}. Осталось: {len(rem)}.", ""]
        for i in rem:
            e = self.man[i]
            cf = self.conf(i)
            size = f"{e.get('target_h') and ('height ' + str(e['target_h']) + ' px') or ''}{e.get('target') and (str(e['target']) + '×' + str(e['target']) + ' px') or ''}{e.get('w') and (str(e['w']) + '×' + str(e['h']) + ' px') or ''}"
            lines += [f"## {i}", f"- target file: `{e['out']}` (final size: {size}; generate ~{cf['w']}×{cf['h']})",
                      f"- prompt: {cf['prompt']}", f"- avoid: {cf['negative']}", ""]
        with open(GEMINI, "w") as f:
            f.write("\n".join(lines))
        log(f"wrote {rel(GEMINI)} with {len(rem)} prompts")

    def save(self):
        if self.dirty:
            atomic_json(STATE, self.state)
            self.dirty = False

    def all_done(self):
        if self.state["requests"]:
            return False
        for i in self.ids:
            at = self.state["entries"][i]["attempts"]
            if any(self.is_live(a) for a in at):
                return False
        return True

    # ------------------------------------------------------------ главный цикл
    def run(self):
        log(f"pipeline start: {len(self.ids)} entries, inflight={self.inflight()}")
        # незавершённые попытки после рестарта
        for i in self.ids:
            for a in self.state["entries"][i]["attempts"]:
                if a["status"] == "submitted" and a.get("req") not in self.state["requests"]:
                    a["status"] = "new"
                    a["req"] = None
        idle_since = None
        gemini_written = 0
        while not _stop:
            try:
                self.reload_ovr()
                self.refresh_models()
                self.plan()
                self.poll()
                self.submit_some()
                self.process_pending()
                self.save()
                self.export_prompts()
                if time.time() - self.last_ok > OUTAGE_S and time.time() - gemini_written > 3600:
                    log("AI Horde unavailable > 30 min")
                    self.write_gemini()
                    gemini_written = time.time()
                if self.all_done():
                    if idle_since is None:
                        idle_since = time.time()
                        self.export_prompts(force=True)
                        log("all entries settled; idle (waiting for overrides)")
                    if time.time() - idle_since > float(os.environ.get("ART_IDLE_EXIT_S", "5400")):
                        log("idle timeout, exit")
                        break
                else:
                    idle_since = None
            except Exception as ex:  # noqa
                log("LOOP ERROR", ex, traceback.format_exc())
                time.sleep(20)
            time.sleep(3)
        self.save()
        self.export_prompts(force=True)
        log("pipeline stop")


def _sig(*_):
    global _stop
    _stop = True


def main():
    # один экземпляр
    lockf = open(PIDF + ".lock", "w")
    try:
        fcntl.flock(lockf, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("pipeline already running", file=sys.stderr)
        sys.exit(1)
    with open(PIDF, "w") as f:
        f.write(str(os.getpid()))
    signal.signal(signal.SIGTERM, _sig)
    signal.signal(signal.SIGINT, _sig)
    Pipeline().run()


if __name__ == "__main__":
    main()
