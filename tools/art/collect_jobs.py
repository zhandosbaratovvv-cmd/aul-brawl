"""Дожидается уже отправленных заданий Horde и скачивает результат: collect_jobs.py <id>=<path> ..."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import horde
jobs = dict(a.split("=", 1) for a in sys.argv[1:])
while jobs:
    for jid, path in list(jobs.items()):
        try:
            c = horde.check(jid)
        except horde.HordeError as e:
            print(time.strftime("%H:%M:%S"), jid, "check err", e, flush=True)
            if e.status == 404:
                jobs.pop(jid)
            continue
        if c.get("done"):
            st = horde.status(jid)
            for g in st.get("generations", []):
                horde.download(g["img"], path)
                print(time.strftime("%H:%M:%S"), "DONE", path, g.get("worker_name"), "censored=", g.get("censored"), flush=True)
            jobs.pop(jid)
        elif c.get("faulted") or not c.get("is_possible", True):
            print(time.strftime("%H:%M:%S"), "FAIL", jid, c, flush=True)
            horde.cancel(jid)
            jobs.pop(jid)
        time.sleep(1)
    time.sleep(20)
print("collector finished", flush=True)
