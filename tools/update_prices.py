#!/usr/bin/env python3
"""SkinTop: собирает самые низкие цены с 5 маркетов для CS2 и Dota 2.

Пишет site/prices.json, а для Доты дописывает в site/dota.json предметы,
которые есть на маркетах, но нет в каталоге. Каждый маркет грузится отдельно:
если один упал, остальные всё равно попадут в файл, а в отчёте будет причина.
"""
import json, re, sys, time, datetime, pathlib
import requests

SITE = pathlib.Path(__file__).resolve().parent.parent / "docs"
CACHE = pathlib.Path(__file__).resolve().parent.parent / "cache"
CACHE.mkdir(exist_ok=True)
UA = {"User-Agent": "SkinTop/1.0", "Accept": "application/json", "Accept-Encoding": "br, gzip"}
MIN = {"cs2": 1.0, "dota": 1.0}
ORDER = {"cs2": ["skinport", "dmarket", "csfloat", "lis", "waxpeer"],
         "dota": ["dmarket", "marketcsgo", "lis", "skinport", "waxpeer"]}
NAME_KEYS = ("market_hash_name", "MarketHashName", "marketHashName", "name", "title", "Title", "full_name")
PHASE_KEYS = ("phase", "Phase", "doppler_phase")


def get(url, **kw):
    for attempt in range(4):
        r = requests.get(url, headers=UA, timeout=90, **kw)
        if r.status_code == 429:
            time.sleep(5 * (attempt + 1)); continue
        r.raise_for_status()
        return r.json()
    r.raise_for_status()


def dicts(obj):
    """Все словари с названием предмета внутри ответа, на любой глубине."""
    if isinstance(obj, dict):
        if any(k in obj for k in NAME_KEYS):
            yield obj
        else:
            for v in obj.values():
                yield from dicts(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from dicts(v)


def num(v):
    if isinstance(v, dict):
        for k in ("USD", "usd", "amount", "value", "BestPrice", "price"):
            if k in v:
                return num(v[k])
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def collect(data, price_keys, div=1.0):
    out = {}
    for d in dicts(data):
        name = next((d[k] for k in NAME_KEYS if isinstance(d.get(k), str)), None)
        price = None
        for k in price_keys:
            cur = d
            for part in k.split("."):
                cur = cur.get(part) if isinstance(cur, dict) else None
            price = num(cur)
            if price:
                break
        if not name or not price:
            continue
        price = round(price / div, 2)
        phase = next((d[k] for k in PHASE_KEYS if isinstance(d.get(k), str) and d[k]), None)
        key = f"{name} | {phase}" if phase else name
        if key not in out or price < out[key]:
            out[key] = price
        if phase and (name not in out or price < out[name]):
            out[name] = price  # строка «любая фаза»
    return out


# ---------- маркеты ----------
def skinport(game):
    app = 730 if game == "cs2" else 570
    data = get(f"https://api.skinport.com/v1/items?app_id={app}&currency=USD&tradable=0")
    return collect(data, ("min_price",))


def marketcsgo(game):
    host = "market.csgo.com" if game == "cs2" else "market.dota2.net"
    data = get(f"https://{host}/api/v2/prices/USD.json")
    return collect(data, ("price",))


def csfloat(game):
    if game != "cs2":
        return {}
    data = get("https://csfloat.com/api/v1/listings/price-list")
    return collect(data, ("min_price",), div=100.0)  # цены в центах


def waxpeer(game):
    g = "csgo" if game == "cs2" else "dota2"
    data = get(f"https://api.waxpeer.com/v1/prices?game={g}&minified=0")
    return collect(data, ("min",), div=1000.0)  # цены в тысячных долях доллара


PHASES = {415: "Ruby", 416: "Sapphire", 417: "Black Pearl", 418: "Phase 1", 419: "Phase 2", 420: "Phase 3", 421: "Phase 4",
          568: "Emerald", 569: "Phase 1", 570: "Phase 2", 571: "Phase 3", 572: "Phase 4",
          617: "Black Pearl", 618: "Phase 2", 619: "Sapphire", 852: "Phase 1", 853: "Phase 2", 854: "Phase 3", 855: "Phase 4"}


def lis(game):
    """Выгрузка LIS-SKINS весит больше гигабайта: качаем на диск и читаем потоком."""
    import ijson
    g = "csgo" if game == "cs2" else "dota2"
    f = CACHE / f"lis_{g}.json"
    with requests.get(f"https://lis-skins.com/market_export_json/api_{g}_full.json", headers=UA, stream=True, timeout=600) as r:
        r.raise_for_status()
        with open(f, "wb") as out:
            for chunk in r.iter_content(1 << 20):
                out.write(chunk)
    res = {}
    with open(f, "rb") as fh:
        for it in ijson.items(fh, "items.item"):
            name, price = it.get("name"), it.get("price")
            if not name or not price:
                continue
            price = float(price)
            if name not in res or price < res[name]:
                res[name] = price
            ph = PHASES.get(int(it.get("item_paint_index") or 0)) if "Doppler" in name else None
            if ph:
                k = f"{name} | {ph}"
                if k not in res or price < res[k]:
                    res[k] = price
    f.unlink()
    return {k: round(v, 2) for k, v in res.items()}


def dmarket(game, titles):
    gid = "a8db" if game == "cs2" else "9a92"
    out, titles = {}, sorted(set(titles))
    for i in range(0, len(titles), 100):
        body = {"filter": {"game": gid, "titles": titles[i:i + 100]}, "limit": "100"}
        for attempt in range(4):
            r = requests.post("https://api.dmarket.com/marketplace-api/v1/aggregated-prices", json=body, headers=UA, timeout=60)
            if r.status_code == 429:
                time.sleep(3 * (attempt + 1)); continue
            break
        if not r.ok:
            if i == 0:
                r.raise_for_status()
            continue
        for a in r.json().get("aggregatedPrices", []):
            amt = num((a.get("offerBestPrice") or {}).get("Amount"))
            if a.get("title") and amt and int(a.get("offerCount") or 0) > 0:
                out[a["title"]] = round(amt / 100, 2)
        time.sleep(0.15)
    return out


def refs(game):
    """Справочная цена: suggested_price со Skinport, иначе цена Steam из Waxpeer."""
    app, g = (730, "csgo") if game == "cs2" else (570, "dota2")
    ref = {}
    try:
        for it in get(f"https://api.waxpeer.com/v1/prices?game={g}&minified=0").get("items", []):
            if it.get("steam_price"):
                ref[it["name"]] = it["steam_price"] / 1000
    except Exception as e:
        print("  refs waxpeer:", e, file=sys.stderr)
    try:
        for it in get(f"https://api.skinport.com/v1/items?app_id={app}&currency=USD&tradable=0"):
            if it.get("suggested_price"):
                ref[it["market_hash_name"]] = it["suggested_price"]
    except Exception as e:
        print("  refs skinport:", e, file=sys.stderr)
    return ref


def clean(row, ref, base=None):
    """Убирает тролль-лоты: цены в разы выше справочной или чужие единичные лоты.
    base — цена того же ножа без учёта фазы: камни (Ruby, Black Pearl...) дороже обычных фаз
    в 2–10 раз, а не в 50."""
    vals = [v for v in row if v]
    if not vals:
        return row
    if base and not ref:
        return [v if v and v <= 12 * base else None for v in row]
    if ref:
        return [v if v and 0.2 * ref <= v <= 3 * ref else None for v in row]
    lo = min(vals)
    if len(vals) == 1:
        return row if lo < 300 else [None] * len(row)
    return [v if v and v <= 3 * lo else None for v in row]


JUNK = re.compile(r"Ticket|Sticker|Pin:|Gem|Treasure|Trove|Spectator|Autograph:|Offering|Season|Pack|Pass|League|Emoticon|Player Card|Charm|Recipe|Key|Bundle|Chest|Cache|Crate|Tome|Kinetic|Rune|Ethereal|Prismatic|Inscribed .* Kills", re.I)


PH_RE = re.compile(r"^(.*\| (?:Gamma )?Doppler) (Phase \d|Ruby|Sapphire|Black Pearl|Emerald) (\(.*\))$")
SFX_RE = re.compile(r"^(.*) \| (Phase \d|Ruby|Sapphire|Black Pearl|Emerald)$")


def norm(k):
    """«★ Karambit | Doppler Ruby (Factory New)» -> «★ Karambit | Doppler (Factory New) | Ruby»."""
    m = SFX_RE.match(k)
    if m and PH_RE.match(m.group(1)):
        k = m.group(1)  # LIS: фаза и в названии, и в суффиксе
    m = PH_RE.match(k)
    return f"{m.group(1)} {m.group(3)} | {m.group(2)}" if m else k


def normalize(d):
    out = {}
    for k, v in d.items():
        k = norm(k)
        if k not in out or v < out[k]:
            out[k] = v
    return out


# ---------- сборка ----------
DOTA_PREFIX = re.compile(r"^(Inscribed|Exalted|Corrupted|Genuine|Autographed|Heroic|Frozen|Cursed|Elder|Unusual|Auspicious|Infused|Ascendant|Legacy)\s+", re.I)


def main():
    cs = json.loads((SITE / "cs2.json").read_text())
    dota = json.loads((SITE / "dota.json").read_text())
    cs_titles = sorted({r[0] for r in cs})
    dota_names = {r[0] for r in dota}
    prices, report = {"cs2": {}, "dota": {}}, {}
    for game in ("cs2", "dota"):
        got = {}
        for m in ORDER[game]:
            t = time.time()
            cf = CACHE / f"{game}_{m}.json"
            if cf.exists() and time.time() - cf.stat().st_mtime < 3 * 3600:
                got[m] = json.loads(cf.read_text())
                report[f"{game}/{m}"] = f"ok, {len(got[m])} предметов (из кэша)"
                print(game, m, report[f"{game}/{m}"], flush=True); continue
            try:
                if m == "dmarket":
                    titles = cs_titles if game == "cs2" else sorted(dota_names)
                    got[m] = dmarket(game, titles)
                else:
                    got[m] = globals()[m](game)
                report[f"{game}/{m}"] = f"ok, {len(got[m])} предметов, {time.time() - t:.0f} c"
                if got[m]:
                    cf.write_text(json.dumps(got[m], ensure_ascii=False))
            except Exception as e:
                got[m] = {}
                report[f"{game}/{m}"] = f"ошибка: {type(e).__name__}: {str(e)[:200]}"
            print(game, m, report[f"{game}/{m}"], flush=True)
        if game == "cs2":  # цены фаз Doppler с CSFloat, которые пользователь собрал своим скриптом
            pf = SITE / "csfloat_phases.json"
            if pf.exists():
                try:
                    ph = json.loads(pf.read_text())
                    age = (datetime.datetime.now(datetime.timezone.utc) - datetime.datetime.fromisoformat(ph["updated"])).days
                    if age <= 14:
                        got["csfloat"] = {**got.get("csfloat", {}), **ph["prices"]}
                        report["cs2/csfloat_phases"] = f"ok, {len(ph['prices'])} фаз, {age} дн."
                    else:
                        report["cs2/csfloat_phases"] = f"устарели ({age} дн.), не используются"
                except Exception as e:
                    report["cs2/csfloat_phases"] = f"ошибка: {e}"
        ref = normalize(refs(game))
        got = {m: normalize(v) for m, v in got.items()}
        keys = set().union(*got.values())
        for k in keys:
            bk = k.rsplit(" | ", 1)[0] if k.count(" | ") >= 2 and k.rsplit(" | ", 1)[1] in ("Ruby", "Sapphire", "Black Pearl", "Emerald") or k.rsplit(" | ", 1)[-1].startswith("Phase ") else None
            base = min((got[m][bk] for m in got if bk and got[m].get(bk)), default=None)
            row = clean([got[m].get(k) for m in ORDER[game]], ref.get(k), base)
            best = min((v for v in row if v), default=None)
            if best and best >= MIN[game]:
                prices[game][k] = row
    # Дота: предметы с маркетов, которых нет в каталоге, дописываем
    base = {r[0]: r for r in dota}
    added = 0
    for k in prices["dota"]:
        if k in dota_names:
            continue
        b = base.get(DOTA_PREFIX.sub("", k).split(" - ")[0])
        if not b or JUNK.search(k):
            continue
        dota.append([k, b[1], b[2], b[3]])
        dota_names.add(k); added += 1
    (SITE / "dota.json").write_text(json.dumps(dota, ensure_ascii=False, separators=(",", ":")))
    out = {"updated": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
           "markets": ORDER, "report": report, **prices}
    (SITE / "prices.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
    print(f"готово: CS2 {len(prices['cs2'])} цен от ${MIN['cs2']:.0f}, Dota {len(prices['dota'])} цен от $1, в Доту добавлено {added}")


if __name__ == "__main__":
    main()
