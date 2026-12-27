"""Podatki za razsirjeno analizo vodenja (izvedeni instrumenti, objave v ZDA).

    python testing/scripts/celovita_podatki.py

Zamrzne v testing/data/celovita/. Ce datoteka obstaja, je ne prenasa znova.

  funding_{SYM}.parquet   Binance USDT perp, vsakih 8 h, od 2019
  oi_{SYM}.parquet        Bybit linear perp, dnevne odprte pozicije (Binance
                          javno da samo 30 dni, Bybit celo zgodovino)
  cb_{PROD}_1h.parquet    Coinbase BTC-USD in USDT-USD urno (za Coinbase premijo),
                          isto okno kot urni Binance v lead_lag/
  cb_USDT-USD_1d.parquet, bn_BTC_1d.parquet  dnevno, za dnevno premijo
  stable.parquet          DefiLlama, skupna kolicina stablecoinov v USD, dnevno
  fomc.csv                datumi odlocitev FOMC (federalreserve.gov), brez
                          "notation vote"

NI NA VOLJO: datumi objav inflacije (CPI; bls.gov zavrne avtomatski
dostop, zato jih ta skripta ne pridobiva), prilivi v BTC ETF-je (Farside in SoSoValue zavrneta avtomatski
dostop) in zgodovina likvidacij (brezplacno je ni). Za likvidacije se v analizi
uporabi priblizek: dan z ostrim padcem odprtih pozicij.
"""
from __future__ import annotations

import re
import sys
import time
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from shared.data_source import _binance_fetch, _coinbase_fetch  # noqa: E402

OUT = ROOT / "testing" / "data" / "celovita"
OUT.mkdir(parents=True, exist_ok=True)
SYMS = ("BTC", "ETH", "SOL", "BNB", "LINK")
UA = {"User-Agent": "Mozilla/5.0 (research script)"}
DANES = pd.Timestamp.now(tz="UTC").normalize()


def _get(url, **kw):
    for i in range(4):
        try:
            r = requests.get(url, headers=UA, timeout=40, **kw)
            if r.status_code == 200:
                return r
        except requests.RequestException:
            pass
        time.sleep(2 + 2 * i)
    raise RuntimeError(f"ni uspelo: {url}")


def funding(sym: str) -> pd.DataFrame:
    rows, start = {}, int(pd.Timestamp("2019-01-01", tz="UTC").timestamp() * 1000)
    while True:
        page = _get("https://fapi.binance.com/fapi/v1/fundingRate",
                    params={"symbol": f"{sym}USDT", "startTime": start, "limit": 1000}).json()
        if not page:
            break
        for x in page:
            rows[int(x["fundingTime"])] = float(x["fundingRate"])
        nxt = int(page[-1]["fundingTime"]) + 1
        if len(page) < 1000 or nxt <= start:
            break
        start = nxt
        time.sleep(0.25)
    s = pd.Series(rows).sort_index()
    s.index = pd.to_datetime(s.index, unit="ms", utc=True)
    return s.rename("rate").to_frame()


def oi_bybit(sym: str) -> pd.DataFrame:
    rows, end = {}, int(DANES.timestamp() * 1000)
    for _ in range(100):
        j = _get("https://api.bybit.com/v5/market/open-interest",
                 params={"category": "linear", "symbol": f"{sym}USDT", "intervalTime": "1d",
                         "endTime": end, "limit": 200}).json()
        lst = j.get("result", {}).get("list", [])
        if not lst:
            break
        for x in lst:
            rows[int(x["timestamp"])] = float(x["openInterest"])
        mn = min(int(x["timestamp"]) for x in lst)
        if mn >= end:
            break
        end = mn - 1
        time.sleep(0.25)
    s = pd.Series(rows).sort_index()
    s.index = pd.to_datetime(s.index, unit="ms", utc=True)
    s = s[s.index < DANES]
    return s.rename("oi").to_frame()       # v kovancih; vrednost = oi * cena


def stable() -> pd.DataFrame:
    j = _get("https://stablecoins.llama.fi/stablecoincharts/all").json()
    s = pd.Series({int(x["date"]): float(x["totalCirculatingUSD"].get("peggedUSD", 0.0)) for x in j})
    s.index = pd.to_datetime(s.index, unit="s", utc=True)
    s = s[s.index < DANES]
    return s.rename("usd").to_frame()


MES = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july",
                                    "august", "september", "october", "november", "december"], 1)}


def fomc() -> pd.DataFrame:
    h = _get("https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm").text
    out = []
    for blok in re.split(r'<h4><a id="\d+">', h)[1:]:
        m = re.match(r"(\d{4}) FOMC Meetings", blok)
        if not m:
            continue
        leto = int(m.group(1))
        pari = re.findall(r'fomc-meeting__month[^>]*><strong>([^<]+)</strong>.*?fomc-meeting__date[^>]*>([^<]+)<',
                          blok, re.S)
        for mesec, dan in pari:
            if "notation" in dan.lower() or "unscheduled" in dan.lower() or "cancel" in dan.lower():
                continue
            dd = re.findall(r"\d+", dan)
            if not dd:
                continue
            mm = mesec.strip().lower().split("/")[-1]
            if mm not in MES:
                continue
            out.append({"datum": pd.Timestamp(leto, MES[mm], int(dd[-1])).date(), "sep": "*" in dan})
    df = pd.DataFrame(out).drop_duplicates("datum").sort_values("datum")
    return df


def cb_1h(prod: str, od: pd.Timestamp, do: pd.Timestamp) -> pd.DataFrame:
    """Coinbase urno po kosih po 300 svec (shared._coinbase_fetch vrne le del)."""
    rows, t = {}, od
    while t < do:
        t2 = min(t + pd.Timedelta(hours=300), do + pd.Timedelta(hours=1))
        j = _get(f"https://api.exchange.coinbase.com/products/{prod}/candles",
                 params={"granularity": 3600, "start": t.isoformat(), "end": t2.isoformat()}).json()
        for x in j:
            rows[int(x[0])] = x[1:]
        t = t2
        time.sleep(0.2)
    df = pd.DataFrame.from_dict(rows, orient="index", columns=["low", "high", "open", "close", "volume"]).sort_index()
    df.index = pd.to_datetime(df.index, unit="s", utc=True)
    return df[["open", "high", "low", "close", "volume"]]


def main() -> int:
    for s in SYMS:
        p = OUT / f"funding_{s}.parquet"
        if not p.exists():
            df = funding(s); df.to_parquet(p); print("funding", s, len(df), df.index[0], df.index[-1])
        p = OUT / f"oi_{s}.parquet"
        if not p.exists():
            df = oi_bybit(s); df.to_parquet(p); print("oi", s, len(df), df.index[0], df.index[-1])
    h = pd.read_parquet(ROOT / "testing" / "data" / "lead_lag" / "BTC_1h.parquet")
    for prod in ("BTC-USD", "USDT-USD"):
        p = OUT / f"cb_{prod}_1h.parquet"
        if not p.exists():
            df = cb_1h(prod, h.index[0], h.index[-1])
            df = df[(df.index >= h.index[0]) & (df.index <= h.index[-1])]
            df.to_parquet(p); print("coinbase 1h", prod, len(df), df.index[0], df.index[-1])
    p = OUT / "cb_USDT-USD_1d.parquet"
    if not p.exists():
        df = _coinbase_fetch("USDT-USD", "1d", 2500); df = df[df.index < DANES]
        df.to_parquet(p); print("coinbase 1d USDT", len(df), df.index[0], df.index[-1])
    p = OUT / "bn_BTC_1d.parquet"
    if not p.exists():
        df = _binance_fetch("BTCUSDT", "1d", 3500); df = df[df.index < DANES]
        df.to_parquet(p); print("binance 1d BTC", len(df), df.index[0], df.index[-1])
    p = OUT / "stable.parquet"
    if not p.exists():
        df = stable(); df.to_parquet(p); print("stable", len(df), df.index[0], df.index[-1])
    p = OUT / "fomc.csv"
    if not p.exists():
        df = fomc(); df = df[pd.to_datetime(df.datum) < DANES.tz_localize(None)]
        df.to_csv(p, index=False); print("fomc", len(df), df.datum.min(), df.datum.max())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
