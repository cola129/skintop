#!/usr/bin/env python3
"""SkinTop: иконки предметов Dota 2.

Ссылки на картинки берёт из Waxpeer (поле img, это Steam CDN), качает иконки
предметов, у которых есть цена на сайте, и собирает листы site/img/d0.webp...
Номер картинки пишется пятым полем в site/dota.json, а site/img/dmeta.json
говорит странице, что картинки есть.
"""
import json, pathlib, re, sys, time
from concurrent.futures import ThreadPoolExecutor
import requests
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent
SITE = ROOT.parent / "docs"
W, H, COLS, PER = 96, 64, 16, 256
PREFIX = re.compile(r"^(Inscribed|Exalted|Corrupted|Genuine|Autographed|Heroic|Frozen|Cursed|Elder|Unusual|Auspicious|Infused|Ascendant|Legacy)\s+", re.I)

wax = requests.get("https://api.waxpeer.com/v1/prices?game=dota2&minified=0", timeout=60).json()["items"]
url = {}
for it in wax:
    if it.get("img"):
        url.setdefault(it["name"], it["img"])
        url.setdefault(PREFIX.sub("", it["name"]), it["img"])  # для базовой версии предмета
dota = json.loads((SITE / "dota.json").read_text())
prices = json.loads((SITE / "prices.json").read_text())["dota"]

# одна картинка на одинаковый URL
order, idx = [], {}
for row in dota:
    while len(row) < 5:
        row.append(-1)
    u = url.get(row[0]) or url.get(PREFIX.sub("", row[0]))
    if not u or row[0] not in prices:
        row[4] = -1
        continue
    if u not in idx:
        idx[u] = len(order); order.append(u)
    row[4] = idx[u]
print(f"картинок нужно {len(order)}")

cache = ROOT / "dimg_cache"; cache.mkdir(exist_ok=True)
names = {u: re.sub(r"[^A-Za-z0-9_-]", "", u.rsplit("/", 1)[-1])[-60:] or str(i) for i, u in enumerate(order)}


def fetch(i):
    u = order[i]; f = cache / f"{abs(hash(u)) % 10**12}_{i}.png"
    for old in cache.glob(f"*_{i}.png"):
        if old != f:
            old.unlink()
    if f.exists():
        return f
    for attempt in range(3):
        try:
            r = requests.get(u + "/192fx128f", timeout=30)
            if r.status_code == 429:
                time.sleep(3 * (attempt + 1)); continue
            r.raise_for_status(); f.write_bytes(r.content); return f
        except Exception as e:
            err = e
    print(f"  нет картинки {i}: {err}", file=sys.stderr)
    return None


with ThreadPoolExecutor(8) as ex:
    files = list(ex.map(fetch, range(len(order))))
print(f"скачано {sum(1 for f in files if f)} из {len(order)}")

out = SITE / "img"; out.mkdir(exist_ok=True)
for old in out.glob("d*.webp"):
    old.unlink()
sheets = (len(order) + PER - 1) // PER
for s in range(sheets):
    sheet = Image.new("RGBA", (W * COLS, H * (PER // COLS)), (0, 0, 0, 0))
    for j in range(PER):
        i = s * PER + j
        if i >= len(order) or not files[i]:
            continue
        try:
            im = Image.open(files[i]).convert("RGBA"); im.thumbnail((W, H), Image.LANCZOS)
            sheet.paste(im, ((j % COLS) * W + (W - im.width) // 2, (j // COLS) * H + (H - im.height) // 2), im)
        except Exception as e:
            print(f"  битая картинка {i}: {e}", file=sys.stderr)
    sheet.save(out / f"d{s}.webp", "WEBP", quality=80, method=4)
(out / "dmeta.json").write_text(json.dumps({"w": W, "h": H, "cols": COLS, "per": PER, "sheets": sheets, "count": len(order)}))
(SITE / "dota.json").write_text(json.dumps(dota, ensure_ascii=False, separators=(",", ":")))
print(f"готово: {sheets} листов d*.webp")
