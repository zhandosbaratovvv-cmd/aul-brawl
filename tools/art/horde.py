"""Минимальный клиент AI Horde (анонимный ключ 0000000000).

POST /v2/generate/async -> id; GET /v2/generate/check/{id} (лёгкий опрос);
GET /v2/generate/status/{id} один раз после done -> generations[].img (webp, ссылка живёт ~30 мин).
Python urllib с дефолтным User-Agent получает 403 от Cloudflare, поэтому используем requests
с обычным User-Agent и заголовком Client-Agent.
"""
import time
import requests

API = "https://aihorde.net/api/v2"
APIKEY = "0000000000"
HEADERS = {
    "apikey": APIKEY,
    "Client-Agent": "nauryz-assets:1.0:anon",
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) nauryz-assets/1.0",
    "Accept": "application/json",
}

# Параметры по моделям (из AI-Horde-image-model-reference: requirements)
MODEL_PARAMS = {
    "AlbedoBase XL (SDXL)": dict(steps=30, cfg_scale=6.0, sampler_name="k_dpmpp_2m", karras=True),
    "AlbedoBase XL 3.1": dict(steps=30, cfg_scale=6.0, sampler_name="k_dpmpp_2m", karras=True),
    "Juggernaut XL": dict(steps=30, cfg_scale=6.0, sampler_name="k_dpmpp_2m", karras=True),
    "DreamShaper XL": dict(steps=6, cfg_scale=2.0, sampler_name="k_dpmpp_sde", karras=True),
    "Nova Flat XL": dict(steps=28, cfg_scale=6.0, sampler_name="k_euler_a", karras=False),
    "Pixel Illustrious": dict(steps=28, cfg_scale=6.0, sampler_name="k_euler_a", karras=False),
    "SDXL 1.0": dict(steps=30, cfg_scale=7.0, sampler_name="k_dpmpp_2m", karras=True),
    "Z-Image-Turbo": dict(steps=9, cfg_scale=1.0, sampler_name="k_euler", scheduler="simple"),
    "Qwen-Image_fp8": dict(steps=24, cfg_scale=2.5, sampler_name="k_euler", scheduler="simple"),
    "Flux.1-Schnell fp8 (Compact)": dict(steps=6, cfg_scale=1.0, sampler_name="k_euler", karras=True),
    "stable_diffusion": dict(steps=30, cfg_scale=7.0, sampler_name="k_dpmpp_2m", karras=True),
}


class HordeError(Exception):
    def __init__(self, msg, status=None, rc=None, retry=False):
        super().__init__(msg)
        self.status = status
        self.rc = rc
        self.retry = retry


def _req(method, path, **kw):
    url = API + path
    try:
        r = requests.request(method, url, headers=HEADERS, timeout=kw.pop("timeout", 60), **kw)
    except requests.RequestException as e:
        raise HordeError(f"network: {e}", retry=True)
    if r.status_code >= 400:
        try:
            j = r.json()
            msg = j.get("message", r.text[:300])
            rc = j.get("rc")
            if j.get("errors"):
                msg += " " + str(j.get("errors"))[:300]
        except Exception:
            msg, rc = r.text[:300], None
        retry = r.status_code in (429, 500, 502, 503, 504, 520, 521, 522, 524)
        raise HordeError(f"HTTP {r.status_code}: {msg}", status=r.status_code, rc=rc, retry=retry)
    try:
        return r.json()
    except ValueError:
        raise HordeError(f"bad json: {r.text[:200]}", retry=True)


def build_params(model, width, height, seed, extra=None):
    p = dict(MODEL_PARAMS.get(model, MODEL_PARAMS["AlbedoBase XL (SDXL)"]))
    p.update(width=int(width), height=int(height), seed=str(seed), n=1)
    if extra:
        p.update(extra)
    return p


def submit(prompt, negative, model, params, nsfw=False):
    """Возвращает (id, warnings)."""
    full = prompt
    # отрицательный промпт в AI Horde передаётся после '###'
    if negative:
        full = f"{prompt} ### {negative}"
    payload = {
        "prompt": full,
        "params": params,
        "models": [model],
        "nsfw": nsfw,
        "censor_nsfw": not nsfw,
        "trusted_workers": False,
        "slow_workers": True,
        "r2": True,
        "shared": False,
        "replacement_filter": True,
    }
    j = _req("POST", "/generate/async", json=payload)
    if "id" not in j:
        raise HordeError(f"no id: {j}")
    return j["id"], j.get("warnings", [])


def check(job_id):
    return _req("GET", f"/generate/check/{job_id}", timeout=30)


def status(job_id):
    return _req("GET", f"/generate/status/{job_id}", timeout=60)


def cancel(job_id):
    try:
        return _req("DELETE", f"/generate/status/{job_id}", timeout=30)
    except HordeError:
        return None


def download(url, path, tries=4):
    last = None
    for i in range(tries):
        try:
            r = requests.get(url, headers={"User-Agent": HEADERS["User-Agent"]}, timeout=120)
            if r.status_code == 200 and len(r.content) > 500:
                with open(path, "wb") as f:
                    f.write(r.content)
                return path
            last = f"HTTP {r.status_code} len={len(r.content)}"
        except requests.RequestException as e:
            last = str(e)
        time.sleep(3 + 4 * i)
    raise HordeError(f"download failed: {last}", retry=True)


def models_status():
    return _req("GET", "/status/models?type=image", timeout=60)


def heartbeat():
    return _req("GET", "/status/heartbeat", timeout=30)
