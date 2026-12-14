#!/usr/bin/env python3
"""Ручные решения ревью -> tools/art/overrides.json (пайплайн подхватывает на лету).

  review.py status                         сводка по записям
  review.py show <id>                      попытки записи
  review.py reject <id> <seed>[,<seed>] [--more N] [--note "..."]
  review.py choose <id> <seed>             выбрать вариант вручную
  review.py accept <id> [<id> ...]         отметить как проверенное
  review.py more <id> N                    догенерировать ещё N вариантов
  review.py prompt <id> "<text>" [--more N]   заменить основу промпта (суффиксы добавятся)
  review.py prompt_raw <id> "<text>"       точный промпт
  review.py neg <id> "<text>"              точный негатив
  review.py model <id> "<model>"
  review.py size <id> W H
  review.py flip <id> [0|1]                зеркалить по горизонтали (смотреть вправо) + переобработка
  review.py rembg <id> <model>             модель удаления фона + переобработка
  review.py set <id> key=json ...          произвольные поля override
  review.py note <id> "<text>"
  review.py reprocess <id> [<id> ...]      переобработать уже скачанные картинки
  review.py manual <id> <file>             добавить картинку вручную (например, из Gemini)
"""
import json, os, sys, fcntl, shutil

HERE = os.path.dirname(os.path.abspath(__file__))
OVR = f"{HERE}/overrides.json"
STATE = f"{HERE}/state.json"
R = os.path.abspath(HERE + "/../..")


class Ovr:
    def __enter__(self):
        self.lk = open(OVR + ".lock", "w")
        fcntl.flock(self.lk, fcntl.LOCK_EX)
        try:
            self.d = json.load(open(OVR))
        except (FileNotFoundError, json.JSONDecodeError):
            self.d = {}
        return self.d

    def __exit__(self, *a):
        tmp = OVR + ".tmp"
        json.dump(self.d, open(tmp, "w"), ensure_ascii=False, indent=1, sort_keys=True)
        os.replace(tmp, OVR)
        fcntl.flock(self.lk, fcntl.LOCK_UN)


def state():
    return json.load(open(STATE))


def opt(args, name, default=None, conv=str):
    if name in args:
        k = args.index(name)
        v = conv(args[k + 1])
        del args[k:k + 2]
        return v
    return default


def bump(o):
    o["reprocess"] = int(o.get("reprocess", 0)) + 1


def main():
    a = sys.argv[1:]
    if not a:
        print(__doc__)
        return
    cmd = a.pop(0)
    if cmd == "status":
        st = state()
        from collections import Counter
        c = Counter()
        man = {e["id"]: e for e in json.load(open(f"{R}/assets/art_manifest.json"))}
        try:
            ovr = json.load(open(OVR))
        except FileNotFoundError:
            ovr = {}
        for i, ent in st["entries"].items():
            at = ent["attempts"]
            live = any(x["status"] in ("new", "submitted", "downloaded") for x in at)
            if ent.get("chosen") is not None:
                c["accepted" if ovr.get(i, {}).get("accept") else "done"] += 1
            elif live:
                c["generating"] += 1
            elif at:
                c["failed/pending"] += 1
            else:
                c["pending"] += 1
        print(dict(c), "requests in flight:", len(st["requests"]))
        return
    if cmd == "show":
        st = state()
        ent = st["entries"][a[0]]
        print("chosen:", ent.get("chosen"), ent.get("chosen_by"))
        for x in ent["attempts"]:
            print(x["k"], x["seed"], x["status"], x.get("flags"), x.get("err", ""), x.get("model"), x.get("worker"))
        return
    with Ovr() as d:
        if cmd == "reject":
            i = a.pop(0)
            more = opt(a, "--more", None, int)
            note = opt(a, "--note")
            seeds = [int(s) for s in a[0].split(",")] if a else []
            o = d.setdefault(i, {})
            rj = set(o.get("reject", [])) | set(seeds)
            o["reject"] = sorted(rj)
            if more:
                o["more"] = int(o.get("more", 0)) + more
            if note:
                o["note"] = note
            if o.get("choose") in seeds:
                o.pop("choose")
            o.pop("accept", None)
        elif cmd == "choose":
            d.setdefault(a[0], {})["choose"] = int(a[1])
        elif cmd == "accept":
            # принятие закрепляет текущий выбор, чтобы поздние попытки его не перебили
            try:
                stt = json.load(open(os.path.join(HERE, "state.json")))
            except Exception:  # noqa
                stt = {"entries": {}}
            for i in a:
                o = d.setdefault(i, {})
                o["accept"] = True
                ch = stt["entries"].get(i, {}).get("chosen")
                if ch is not None and o.get("choose") is None:
                    o["choose"] = int(ch)
        elif cmd == "more":
            o = d.setdefault(a[0], {})
            o["more"] = int(o.get("more", 0)) + int(a[1])
        elif cmd in ("prompt", "prompt_raw"):
            i = a.pop(0)
            more = opt(a, "--more", None, int)
            o = d.setdefault(i, {})
            o[cmd] = a[0]
            if more:
                o["more"] = int(o.get("more", 0)) + more
        elif cmd == "neg":
            d.setdefault(a[0], {})["negative_raw"] = a[1]
        elif cmd == "model":
            d.setdefault(a[0], {})["model"] = a[1]
        elif cmd == "size":
            d.setdefault(a[0], {})["size"] = [int(a[1]), int(a[2])]
        elif cmd == "flip":
            o = d.setdefault(a[0], {})
            o["flip"] = bool(int(a[1])) if len(a) > 1 else not o.get("flip", False)
            bump(o)
        elif cmd == "rembg":
            o = d.setdefault(a[0], {})
            o["rembg"] = a[1]
            bump(o)
        elif cmd == "set":
            o = d.setdefault(a.pop(0), {})
            for kv in a:
                k, v = kv.split("=", 1)
                o[k] = json.loads(v)
            if any(kv.split("=")[0] in ("flip", "rembg", "key_tol", "seed_flip", "hole_max", "crop", "map", "lift", "largest") for kv in a):
                bump(o)
        elif cmd == "reprocess":
            for i in a:
                bump(d.setdefault(i, {}))
        elif cmd == "note":
            d.setdefault(a[0], {})["note"] = a[1]
        elif cmd == "manual":
            i, f = a[0], a[1]
            dst = f"{R}/tools/cache/raw/{i}__manual_{len(d.get(i, {}).get('manual', []))}{os.path.splitext(f)[1]}"
            shutil.copyfile(f, dst)
            o = d.setdefault(i, {})
            o.setdefault("manual", []).append(os.path.relpath(dst, R))
        else:
            print("unknown command", cmd)
            print(__doc__)
            return
    print("ok")


if __name__ == "__main__":
    main()
