#!/usr/bin/env python3
"""SkinTop: качает иконки скинов CS2 со Steam и собирает их в листы-спрайты.

Страница не может грузить картинки с чужих серверов, поэтому иконки лежат
в самом сайте: site/img/s0.webp, s1.webp, ... по 256 штук на лист (16x16),
каждая 96x72. site/img/meta.json говорит странице, что картинки есть.
"""
import io, json, pathlib, sys, time
from concurrent.futures import ThreadPoolExecutor
import requests
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent
SITE = ROOT.parent / "docs"
W, H, COLS, PER = 96, 72, 16, 256
urls = json.loads((ROOT / "cs_images.json").read_text())
cache = ROOT / "img_cache"; cache.mkdir(exist_ok=True)


def fetch(i):
    f = cache / f"{i}.png"
    if f.exists():
        return True
    for attempt in range(3):
        try:
            r = requests.get(urls[i] + "/192fx144f", timeout=30)
            if r.status_code == 429:
                time.sleep(3 * (attempt + 1)); continue
            r.raise_for_status()
            f.write_bytes(r.content)
            return True
        except Exception as e:
            err = e
    print(f"  нет картинки {i}: {err}", file=sys.stderr)
    return False


with ThreadPoolExecutor(8) as ex:
    ok = sum(ex.map(fetch, range(len(urls))))
print(f"скачано {ok} из {len(urls)}")
if ok == 0:
    sys.exit("ни одной картинки: сервер Steam, похоже, всё ещё закрыт")

out = SITE / "img"; out.mkdir(exist_ok=True)
sheets = (len(urls) + PER - 1) // PER
for s in range(sheets):
    sheet = Image.new("RGBA", (W * COLS, H * (PER // COLS)), (0, 0, 0, 0))
    for j in range(PER):
        i = s * PER + j
        f = cache / f"{i}.png"
        if i >= len(urls) or not f.exists():
            continue
        try:
            im = Image.open(f).convert("RGBA")
            im.thumbnail((W, H), Image.LANCZOS)
            sheet.paste(im, ((j % COLS) * W + (W - im.width) // 2, (j // COLS) * H + (H - im.height) // 2), im)
        except Exception as e:
            print(f"  битая картинка {i}: {e}", file=sys.stderr)
    sheet.save(out / f"s{s}.webp", "WEBP", quality=80, method=4)
(out / "meta.json").write_text(json.dumps({"w": W, "h": H, "cols": COLS, "per": PER, "sheets": sheets, "count": len(urls)}))
print(f"готово: {sheets} листов в site/img")
