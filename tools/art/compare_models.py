"""Сравнение моделей AI Horde на 4 типовых ассетах (герой, враг, иконка, фон).
Результаты: tools/cache/compare/<subject>__<model>.webp + log.txt.
Запуск: python3 tools/art/compare_models.py [model ...]"""
import json, os, sys, time, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import horde

R = os.path.abspath(os.path.dirname(os.path.abspath(__file__)) + "/../..")
OUT = f"{R}/tools/cache/compare"
os.makedirs(OUT, exist_ok=True)
LOG = open(f"{OUT}/log.txt", "a")


def log(*a):
    s = time.strftime("%H:%M:%S ") + " ".join(str(x) for x in a)
    print(s, flush=True)
    LOG.write(s + "\n"); LOG.flush()


man = {e["id"]: e for e in json.load(open(f"{R}/assets/art_manifest.json"))}
icon_id = next(k for k in man if k.startswith("weapons_"))
SUBJ = [("hero", 832, 1216), ("qarpyq", 1024, 1024), (icon_id, 1024, 1024), ("far_bulaq", 1536, 576)]
MODELS = sys.argv[1:] or ["AlbedoBase XL (SDXL)", "Z-Image-Turbo", "Qwen-Image_fp8", "Flux.1-Schnell fp8 (Compact)"]

jobs = []
for sid, w, h in SUBJ:
    for m in MODELS:
        slug = re.sub(r"[^a-z0-9]+", "_", m.lower()).strip("_")
        path = f"{OUT}/{sid}__{slug}.webp"
        if os.path.exists(path):
            continue
        jobs.append(dict(sid=sid, model=m, w=w, h=h, path=path, id=None, t0=None, tries=0))

MAXF = 6
pending = list(jobs)
inflight = []
while pending or inflight:
    while pending and len(inflight) < MAXF:
        j = pending.pop(0)
        e = man[j["sid"]]
        params = horde.build_params(j["model"], j["w"], j["h"], 1234567)
        try:
            j["id"], warn = horde.submit(e["prompt"], e["negative"], j["model"], params)
            j["t0"] = time.time()
            log("submitted", j["sid"], j["model"], j["id"], warn)
            inflight.append(j)
        except horde.HordeError as ex:
            log("submit error", j["sid"], j["model"], ex)
            j["tries"] += 1
            if j["tries"] < 3:
                pending.append(j)
            time.sleep(10)
        time.sleep(2)
    time.sleep(12)
    for j in list(inflight):
        try:
            c = horde.check(j["id"])
        except horde.HordeError as ex:
            log("check error", j["sid"], j["model"], ex)
            if ex.status == 404:
                inflight.remove(j); j["tries"] += 1
                if j["tries"] < 3: pending.append(j)
            continue
        if not c.get("is_possible", True):
            log("IMPOSSIBLE", j["sid"], j["model"], c)
            horde.cancel(j["id"]); inflight.remove(j); continue
        if c.get("faulted"):
            log("FAULTED", j["sid"], j["model"]); inflight.remove(j); continue
        if c.get("done"):
            st = horde.status(j["id"])
            for g in st.get("generations", []):
                horde.download(g["img"], j["path"])
                log("DONE", j["sid"], j["model"], f"{time.time()-j['t0']:.0f}s", "worker=", g.get("worker_name"), "censored=", g.get("censored"), "seed=", g.get("seed"))
            inflight.remove(j)
        time.sleep(1)
log("ALL DONE")
