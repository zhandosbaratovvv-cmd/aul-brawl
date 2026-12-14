#!/usr/bin/env python3
"""Разбор лога tests/content_test.gd: какие предметы/враги дали ошибки скриптов или не прошли проверки.
Использование: python3 tools/content_check.py <лог>"""
import sys, re, collections
cur = "?"
errs = collections.OrderedDict()
fails = []
last_err = None
for line in open(sys.argv[1], encoding="utf-8", errors="replace"):
    line = line.rstrip("\n")
    if line.startswith("CONTENT_ITEM "):
        cur = line[len("CONTENT_ITEM "):]
    elif line.startswith("SCRIPT ERROR"):
        last_err = line
    elif last_err and line.strip().startswith("at:"):
        errs.setdefault(cur, collections.Counter())[last_err + " " + line.strip()] += 1
        last_err = None
    elif line.startswith("CONTENT_FAIL"):
        fails.append(line)
    elif line.startswith("CONTENT_DONE"):
        print(line)
print("Ошибки скриптов: %d предметов" % len(errs))
for k, c in errs.items():
    print(" ", k)
    for m, n in c.most_common(3):
        print("     %4d× %s" % (n, m))
print("Непройденные проверки: %d" % len(fails))
for f in fails:
    print(" ", f)
