#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tbh.city/items sayfasindan tum item katalogunu cekip data/items.json'a yazar.

Kullanim:
    python tools/fetch_items.py              # bulk + tradeable check (tam)
    python tools/fetch_items.py --fast       # bulk only, tradeable YOK (hizli)
    python tools/fetch_items.py --threads 32 # paralel thread sayisi (varsayilan 24)

Cikti: data/items.json
  [{"id":..., "name":..., "grade":..., "type":..., "tradeable": true|false}, ...]

Tradeable belirleme sirasi:
  1) Bulk payload'da "tradeable" field varsa kullan
  2) Yoksa /items/{id} sayfasindan "Not Market-tradable" / "Tradable on Market" bak
     (paralel, ~2-4 dk 5000+ item icin)
"""
import re
import json
import time
import argparse
import urllib.request
import urllib.error
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

URL  = "https://tbh.city/items"
OUT  = Path(__file__).resolve().parent.parent / "data" / "items.json"
UA   = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/126.0 Safari/537.36"

# Bulk payload: id, name, grade, type
BULK_PAT = re.compile(
    r'"id":(\d+),"name":\{"en":"([^"]*)"\},"icon":"[^"]*","grade":"([^"]*)","type":"([^"]*)"'
    r'(?:.*?"tradeable":(true|false))?',
    re.DOTALL,
)

NOT_TRADEABLE_RE = re.compile(r'Not Market-tradable', re.IGNORECASE)
TRADEABLE_RE     = re.compile(r'Tradable on Market',  re.IGNORECASE)


def _get(url, timeout=12):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def fetch_bulk():
    html = _get(URL, timeout=30)
    flat = html.replace('\\"', '"')
    items = []
    for m in BULK_PAT.finditer(flat):
        a, b, c, d, tr = m.group(1), m.group(2), m.group(3), m.group(4), m.group(5)
        tradeable = None if tr is None else (tr == "true")
        items.append({"id": int(a), "name": b, "grade": c, "type": d, "tradeable": tradeable})
    return items


def check_tradeable(item_id):
    """Bireysel item sayfasindan tradeable durumu dondurur. None = belirlenemedi."""
    try:
        html = _get(f"{URL}/{item_id}", timeout=10)
        if NOT_TRADEABLE_RE.search(html):
            return False
        if TRADEABLE_RE.search(html):
            return True
    except Exception:
        pass
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fast",    action="store_true", help="Sadece bulk, tradeable check yok")
    ap.add_argument("--threads", type=int, default=24, help="Paralel thread sayisi")
    args = ap.parse_args()

    print("[*] Bulk item listesi cekiliyor...")
    items = fetch_bulk()
    if not items:
        raise SystemExit("[x] Hic item bulunamadi - sayfa yapisi degismis olabilir.")
    print(f"[+] {len(items)} item bulundu.")

    # Bulk payload'da tradeable varsa kac tanesi dolu?
    has_bulk_trade = sum(1 for i in items if i["tradeable"] is not None)
    print(f"[*] Bulk payload'da tradeable field: {has_bulk_trade}/{len(items)}")

    if args.fast or has_bulk_trade == len(items):
        # Bilinmeyenler icin tip bazli fallback
        for it in items:
            if it["tradeable"] is None:
                it["tradeable"] = (it["type"] == "MATERIAL")
        tag = "bulk" if has_bulk_trade == len(items) else "fallback(type)"
        _write(items, tag)
        return

    # Tradeable bilinmeyenler icin paralel scrape
    unknown = [it for it in items if it["tradeable"] is None]
    if unknown:
        print(f"[*] {len(unknown)} item icin bireysel sayfa kontrol ediliyor "
              f"({args.threads} thread)...")
        idx = {it["id"]: it for it in unknown}
        done = 0
        t0 = time.monotonic()
        with ThreadPoolExecutor(max_workers=args.threads) as ex:
            futs = {ex.submit(check_tradeable, iid): iid for iid in idx}
            for f in as_completed(futs):
                iid = futs[f]
                result = f.result()
                if result is not None:
                    idx[iid]["tradeable"] = result
                else:
                    # Sayfa 404/timeout: tip fallback
                    idx[iid]["tradeable"] = (idx[iid]["type"] == "MATERIAL")
                done += 1
                if done % 250 == 0:
                    elapsed = time.monotonic() - t0
                    eta = elapsed / done * (len(unknown) - done)
                    print(f"    {done}/{len(unknown)}  (~{int(eta)}sn kaldi)")
        print(f"    {len(unknown)}/{len(unknown)} tamam  ({time.monotonic()-t0:.0f}sn)")

    _write(items, "scraped")


def _write(items, tag):
    OUT.parent.mkdir(exist_ok=True)
    json.dump(items, open(OUT, "w", encoding="utf-8"), ensure_ascii=False)
    trade  = sum(1 for i in items if i["tradeable"])
    ntrade = sum(1 for i in items if not i["tradeable"])
    unk    = sum(1 for i in items if i["tradeable"] is None)
    print(f"[+] {len(items)} item yazildi ({tag}): {OUT}")
    print(f"    Tradeable={trade}  Non-tradeable={ntrade}  Belirsiz={unk}")


if __name__ == "__main__":
    main()
