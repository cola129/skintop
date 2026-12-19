#!/usr/bin/env python3
"""SkinTop: дописывает лучшую цену дня каждого предмета в site/hist.json.

Формат: {"dates": ["2026-12-19", ...], "cs2": {key: [цена или null по датам]}, "dota": {...}}.
Хранит последние 90 дней. Повторный запуск в тот же день перезаписывает этот день.
"""
import json, datetime, pathlib

SITE = pathlib.Path(__file__).resolve().parent.parent / "docs"
KEEP = 90
prices = json.loads((SITE / "prices.json").read_text())
f = SITE / "hist.json"
hist = json.loads(f.read_text()) if f.exists() else {"dates": [], "cs2": {}, "dota": {}}
day = (prices.get("updated") or datetime.datetime.utcnow().isoformat())[:10]
if hist["dates"] and hist["dates"][-1] == day:
    idx = len(hist["dates"]) - 1
else:
    hist["dates"].append(day)
    idx = len(hist["dates"]) - 1
    for g in ("cs2", "dota"):
        for k in hist[g]:
            hist[g][k].append(None)
for g in ("cs2", "dota"):
    for k, row in prices.get(g, {}).items():
        best = min((v for v in row if v), default=None)
        if best is None:
            continue
        h = hist[g].setdefault(k, [None] * len(hist["dates"]))
        h += [None] * (len(hist["dates"]) - len(h))
        h[idx] = round(best, 2)
# обрезаем старые дни и предметы, у которых не осталось ни одной цены
cut = max(0, len(hist["dates"]) - KEEP)
hist["dates"] = hist["dates"][cut:]
for g in ("cs2", "dota"):
    hist[g] = {k: v[cut:] for k, v in hist[g].items() if any(x is not None for x in v[cut:])}
f.write_text(json.dumps(hist, ensure_ascii=False, separators=(",", ":")))
print(f"история: {len(hist['dates'])} дн., CS2 {len(hist['cs2'])}, Dota {len(hist['dota'])}, {f.stat().st_size // 1024} КБ")
