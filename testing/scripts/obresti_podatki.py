"""Podatki za analizo odziva kripta na odločitve Fed-a (načrt: testing/predreg_obresti.md).

    python testing/scripts/obresti_podatki.py dogodki      # K2 seznam dogodkov
    python testing/scripts/obresti_podatki.py presenecenja # K3 baza SF Fed
    python testing/scripts/obresti_podatki.py cene         # K4 cene (Binance 1s, Bybit 1m za HYPE)

Vse se zamrzne v testing/data/obresti/. Obstoječe datoteke se ne prenašajo znova.

Dogodki: vse strani "Federal Reserve issues FOMC statement" s koledarjev FOMC
2017-2026. Ura objave je prebrana iz same izjave ("For release at 2:00 p.m.
EDT"), ne predpostavljena. Sprememba mere je iz tabele Fed-a
(monetarypolicy/openmarket.htm), ki navaja datum začetka veljave; odločitev je
izjava v 3 dneh pred tem datumom.
"""
from __future__ import annotations

import io
import re
import sys
import time
import zipfile
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "testing" / "data" / "obresti"
OUT.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (research script)"}
FED = "https://www.federalreserve.gov"
NY = ZoneInfo("America/New_York")


def get(url: str, **kw) -> requests.Response:
    for i in range(5):
        try:
            r = requests.get(url, headers=UA, timeout=60, **kw)
            if r.status_code == 200:
                return r
            if r.status_code == 404:
                return r
        except requests.RequestException:
            pass
        time.sleep(2 + 3 * i)
    raise RuntimeError(f"ni uspelo: {url}")


# ── K2 dogodki ────────────────────────────────────────────────────────────────
def spremembe() -> pd.DataFrame:
    h = re.sub(r"\s+", " ", get(f"{FED}/monetarypolicy/openmarket.htm").text)
    rows = []
    for blk in re.split(r"<h4[^>]*>", h):
        m = re.match(r"\s*(\d{4})", blk)
        if not m:
            continue
        leto = int(m.group(1))
        for r in re.findall(r"<tr>(.*?)</tr>", blk):
            c = [re.sub("<[^>]+>", "", x).strip() for x in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", r)]
            if len(c) >= 4 and c[0] and c[0][0].isalpha() and c[0] != "Date":
                dat = pd.to_datetime(f"{c[0].replace('*', '')} {leto}", format="%B %d %Y")
                num = lambda v: float(v) if re.fullmatch(r"[0-9.]+", v or "") and v.strip(".") else 0.0
                up, dn = num(c[1]), num(c[2])
                rows.append({"velja_od": dat.date(), "sprememba_bt": up - dn, "razpon": c[3]})
    return pd.DataFrame(rows)


def izjave() -> list[str]:
    strani = [f"{FED}/monetarypolicy/fomccalendars.htm"] + [f"{FED}/monetarypolicy/fomchistorical{y}.htm" for y in range(2017, 2021)]
    urls = set()
    for s in strani:
        t = get(s).text
        urls |= set(re.findall(r"/newsevents/pressreleases/monetary(20\d{6})a\.htm", t))
        time.sleep(0.5)
    return sorted(u for u in urls if "20170101" <= u <= "20261231")


def dogodki() -> pd.DataFrame:
    p = OUT / "dogodki.csv"
    if p.exists():
        print("  dogodki.csv že obstaja")
        return pd.read_csv(p)
    sp = spremembe()
    rows = []
    for d in izjave():
        url = f"{FED}/newsevents/pressreleases/monetary{d}a.htm"
        t = get(url).text
        naslov = re.search(r"<title>([^<]*)", t)
        naslov = naslov.group(1).strip() if naslov else ""
        ura = re.search(r"For release at\s*([0-9]{1,2}):([0-9]{2})\s*([ap])\.m\.\s*(E[SD]T)", t, re.I)
        if "FOMC statement" not in naslov or not ura:
            rows.append({"datum": f"{d[:4]}-{d[4:6]}-{d[6:]}", "url": url, "naslov": naslov, "opomba": "ni izjava FOMC ali ni ure"})
            continue
        hh, mm, ap = int(ura.group(1)), int(ura.group(2)), ura.group(3).lower()
        hh = hh % 12 + (12 if ap == "p" else 0)
        lok = pd.Timestamp(f"{d[:4]}-{d[4:6]}-{d[6:]} {hh:02d}:{mm:02d}").tz_localize(NY)
        rows.append({"datum": f"{d[:4]}-{d[4:6]}-{d[6:]}", "t0_et": lok.strftime("%H:%M %Z"),
                     "t0_utc": lok.tz_convert("UTC").isoformat(), "url": url, "naslov": naslov,
                     "notation_vote": "notation" in t.lower()[:20000]})
        time.sleep(0.4)
    df = pd.DataFrame(rows)
    ok = df["t0_utc"].notna()
    df["sprememba_bt"] = 0.0
    df["razpon"] = ""
    for _, c in sp.iterrows():
        e = pd.Timestamp(c["velja_od"])
        kand = df[ok & (pd.to_datetime(df["datum"]) <= e) & (pd.to_datetime(df["datum"]) >= e - pd.Timedelta(days=3))]
        if len(kand) == 0:
            if e.year >= 2017:
                print("   sprememba brez izjave:", c.to_dict())
            continue
        i = kand.index[-1]
        df.loc[i, "sprememba_bt"] = c["sprememba_bt"] * 100 if abs(c["sprememba_bt"]) < 5 else c["sprememba_bt"]
        df.loc[i, "razpon"] = c["razpon"]
    t0 = pd.to_datetime(df["t0_utc"], utc=True)
    et = t0.dt.tz_convert(NY)
    df["izredno"] = ok & ~((et.dt.hour == 14) & (et.dt.minute == 0))
    def primer(x):
        b = x["sprememba_bt"]
        if b >= 50: return "D50+"
        if b > 0: return "D25"
        if b <= -50: return "Z50+"
        if b < 0: return "Z25"
        return "0"
    df["primer"] = df.apply(primer, axis=1)
    df.to_csv(p, index=False)
    print(df[ok][["datum", "t0_et", "t0_utc", "sprememba_bt", "primer", "izredno"]].to_string())
    print(df[~ok][["datum", "naslov", "opomba"]].to_string())
    return df


# ── K3 presenečenja ───────────────────────────────────────────────────────────
def presenecenja() -> None:
    for ime, url in (("USMPD.xlsx", "https://www.frbsf.org/wp-content/uploads/USMPD.xlsx"),
                     ("monetary-policy-surprises.zip", "https://www.frbsf.org/wp-content/uploads/monetary-policy-surprises.zip")):
        p = OUT / "sffed" / ime
        p.parent.mkdir(exist_ok=True)
        if p.exists():
            print("  ", ime, "že obstaja")
            continue
        r = get(url)
        p.write_bytes(r.content)
        print("  ", ime, len(r.content), "B")


# ── K4 cene ───────────────────────────────────────────────────────────────────
BINANCE = {"BTC": "BTCUSDT", "ETH": "ETHUSDT", "BNB": "BNBUSDT", "SOL": "SOLUSDT", "LINK": "LINKUSDT"}


def binance_1s(sym: str, dan: str) -> pd.DataFrame | None:
    url = f"https://data.binance.vision/data/spot/daily/klines/{sym}/1s/{sym}-1s-{dan}.zip"
    r = get(url)
    if r.status_code == 404:
        return None
    z = zipfile.ZipFile(io.BytesIO(r.content))
    df = pd.read_csv(z.open(z.namelist()[0]), header=None, usecols=[0, 1, 2, 3, 4, 5],
                     dtype={1: "float32", 2: "float32", 3: "float32", 4: "float32", 5: "float32"})
    df.columns = ["t", "open", "high", "low", "close", "volume"]
    enota = "us" if df["t"].iloc[0] > 1e14 else "ms"           # od 2025 mikrosekunde
    df.index = pd.to_datetime(df["t"], unit=enota, utc=True)
    return df.drop(columns="t")


def bybit_1m(od: pd.Timestamp, do: pd.Timestamp) -> pd.DataFrame:
    rows, t = {}, od
    while t < do:
        t2 = min(t + pd.Timedelta(minutes=999), do)
        j = get("https://api.bybit.com/v5/market/kline", params={"category": "linear", "symbol": "HYPEUSDT", "interval": "1",
                                                                  "start": int(t.timestamp() * 1000), "end": int(t2.timestamp() * 1000), "limit": 1000}).json()
        for x in j.get("result", {}).get("list", []):
            rows[int(x[0])] = [float(v) for v in x[1:6]]
        t = t2 + pd.Timedelta(minutes=1)
        time.sleep(0.15)
    df = pd.DataFrame.from_dict(rows, orient="index", columns=["open", "high", "low", "close", "volume"]).sort_index()
    df.index = pd.to_datetime(df.index, unit="ms", utc=True)
    return df


def binance_1m(sym: str, od: pd.Timestamp, do: pd.Timestamp) -> pd.DataFrame:
    rows, t = [], int(od.timestamp() * 1000)
    end = int(do.timestamp() * 1000)
    while t < end:
        j = get("https://api.binance.com/api/v3/klines", params={"symbol": sym, "interval": "1m", "startTime": t, "endTime": end, "limit": 1000}).json()
        if not j:
            break
        rows += j
        t = j[-1][0] + 60_000
        time.sleep(0.1)
    df = pd.DataFrame(rows, columns=list(range(12)))[[0, 1, 2, 3, 4, 5]]
    df.columns = ["t", "open", "high", "low", "close", "volume"]
    df = df.astype(float)
    df.index = pd.to_datetime(df["t"].astype("int64"), unit="ms", utc=True)
    return df.drop(columns="t")


def binance_1m_mesec(sym: str, leto: int, mesec: int) -> pd.DataFrame | None:
    url = f"https://data.binance.vision/data/spot/monthly/klines/{sym}/1m/{sym}-1m-{leto}-{mesec:02d}.zip"
    r = get(url)
    if r.status_code == 404:
        return None
    z = zipfile.ZipFile(io.BytesIO(r.content))
    df = pd.read_csv(z.open(z.namelist()[0]), header=None, usecols=[0, 1, 2, 3, 4, 5])
    df.columns = ["t", "open", "high", "low", "close", "volume"]
    enota = "us" if df["t"].iloc[0] > 1e14 else "ms"
    df.index = pd.to_datetime(df["t"], unit=enota, utc=True)
    return df.drop(columns="t").astype("float64")


def coinbase_1m(prod: str, od: pd.Timestamp, do: pd.Timestamp) -> pd.DataFrame:
    rows, t = {}, od
    while t < do:
        t2 = min(t + pd.Timedelta(minutes=300), do)
        j = get(f"https://api.exchange.coinbase.com/products/{prod}/candles",
                params={"granularity": 60, "start": t.isoformat(), "end": t2.isoformat()}).json()
        for x in j:
            rows[int(x[0])] = [x[3], x[2], x[1], x[4], x[5]]          # o, h, l, c, v
        t = t2
        time.sleep(0.12)
    df = pd.DataFrame.from_dict(rows, orient="index", columns=["open", "high", "low", "close", "volume"]).sort_index()
    df.index = pd.to_datetime(df.index, unit="s", utc=True)
    return df


def bitstamp_1m(od: pd.Timestamp, do: pd.Timestamp) -> pd.DataFrame:
    rows, t = {}, int(od.timestamp())
    end = int(do.timestamp())
    while t < end:
        j = get("https://www.bitstamp.net/api/v2/ohlc/btcusd/", params={"step": 60, "limit": 1000, "start": t}).json()
        lst = j.get("data", {}).get("ohlc", [])
        if not lst:
            break
        for x in lst:
            rows[int(x["timestamp"])] = [float(x[k]) for k in ("open", "high", "low", "close", "volume")]
        nxt = int(lst[-1]["timestamp"]) + 60
        if nxt <= t:
            break
        t = nxt
        time.sleep(0.1)
    df = pd.DataFrame.from_dict(rows, orient="index", columns=["open", "high", "low", "close", "volume"]).sort_index()
    df.index = pd.to_datetime(df.index, unit="s", utc=True)
    return df[(df.index >= od) & (df.index < do)]


ZACETEK = {"BTC": (2017, 8), "ETH": (2017, 8), "BNB": (2017, 11), "LINK": (2019, 1), "SOL": (2020, 8)}
KONEC = pd.Timestamp("2026-11-25", tz="UTC")


def _pisec(path: Path):
    import pyarrow as pa
    import pyarrow.parquet as pq
    shema = pa.schema([("t", pa.timestamp("ns", tz="UTC"))] + [(c, pa.float32()) for c in ("open", "high", "low", "close", "volume")])
    w = pq.ParquetWriter(path.with_suffix(".tmp"), shema)

    def pisi(df: pd.DataFrame) -> None:
        if df is None or not len(df):
            return
        d = df[["open", "high", "low", "close", "volume"]].astype("float32")
        tbl = pa.Table.from_pandas(d.assign(t=pd.DatetimeIndex(d.index).as_unit("ns")).reset_index(drop=True)[["t", "open", "high", "low", "close", "volume"]],
                                   schema=shema, preserve_index=False)
        w.write_table(tbl)

    def zapri() -> None:
        w.close()
        path.with_suffix(".tmp").replace(path)
    return pisi, zapri


def preberi_1m(path: Path, stolpci=("close",)) -> pd.DataFrame:
    """Prebere minutne cene; podpira oba zapisa (indeks ali stolpec t)."""
    import pyarrow.parquet as pq
    imena = pq.ParquetFile(path).schema_arrow.names
    if "t" in imena:
        df = pd.read_parquet(path, columns=["t", *stolpci])
        return df.set_index("t")
    return pd.read_parquet(path, columns=list(stolpci))




def cene_minute() -> None:
    """Minutna zgodovina; vsak mesec se sproti zapiše, v pomnilniku je le en mesec."""
    for c, sym in BINANCE.items():
        p = OUT / f"{c}_1m.parquet"
        if p.exists():
            continue
        pisi, zapri = _pisec(p)
        y, m = ZACETEK[c]
        n = 0
        while (y, m) <= (2026, 10):
            df = binance_1m_mesec(sym, y, m)
            pisi(df)
            n += 0 if df is None else len(df)
            m += 1
            if m == 13:
                y, m = y + 1, 1
        df = binance_1m(sym, pd.Timestamp("2026-11-01", tz="UTC"), KONEC)
        pisi(df)
        zapri()
        print(f"   {c} 1m: {n + len(df)} min", flush=True)
    # pred Binance (2017-08-17): BTC z Bitstampa (9x hitreje), ETH s Coinbase (Bitstamp ETH šele od 2017-08)
    for c, prod in (("BTC", "BITSTAMP"), ("ETH", "ETH-USD")):
        p = OUT / f"{c}_1m_2017.parquet"
        if not p.exists():
            kos_dir = OUT / "cb2017"
            kos_dir.mkdir(exist_ok=True)
            od = pd.Timestamp("2016-12-20", tz="UTC")
            kosi = []
            while od < pd.Timestamp("2017-09-30", tz="UTC"):
                do = min(od + pd.Timedelta(days=14), pd.Timestamp("2017-09-30", tz="UTC"))
                kp = kos_dir / f"{c}_{od:%Y%m%d}.parquet"
                if prod == "BITSTAMP":
                    kp = kos_dir / f"{c}_bitstamp_{od:%Y%m%d}.parquet"
                if not kp.exists():
                    (bitstamp_1m(od, do) if prod == "BITSTAMP" else coinbase_1m(prod, od, do)).astype("float32").to_parquet(kp)
                    print(f"   {c} coinbase kos {od.date()}", flush=True)
                kosi.append(kp)
                od = do
            pisi, zapri = _pisec(p)
            for kp in kosi:
                pisi(pd.read_parquet(kp))
            zapri()
            print(f"   {c} 1m 2017 ok ({'Bitstamp' if prod == 'BITSTAMP' else 'Coinbase'})", flush=True)
    p = OUT / "HYPE_1m.parquet"
    if not p.exists():
        pisi, zapri = _pisec(p)
        od = pd.Timestamp("2024-12-02", tz="UTC")
        while od < KONEC:
            do = min(od + pd.Timedelta(days=30), KONEC)
            pisi(bybit_1m(od, do))
            od = do
        zapri()
        print("   HYPE 1m (Bybit perp) ok", flush=True)


def cene_sekunde(leto: int) -> None:
    ev = pd.read_csv(OUT / "dogodki.csv")
    ev = ev[ev["t0_utc"].notna() & ev["datum"].str.startswith(str(leto))]
    d1s = OUT / "s1"
    d1s.mkdir(exist_ok=True)
    for _, e in ev.iterrows():
        t0 = pd.Timestamp(e["t0_utc"])
        dnevi = sorted({(t0 - pd.Timedelta(hours=3)).strftime("%Y-%m-%d"), (t0 + pd.Timedelta(hours=3)).strftime("%Y-%m-%d")})
        for c, sym in BINANCE.items():
            p = d1s / f"{c}_{e['datum']}.parquet"
            if p.exists():
                continue
            deli = []
            for d in dnevi:
                x = binance_1s(sym, d)
                if x is not None:
                    deli.append(x[(x.index >= t0 - pd.Timedelta(hours=3)) & (x.index < t0 + pd.Timedelta(hours=3))])
                del x
            if deli:
                df = pd.concat(deli)
                if len(df):
                    df.astype({"open": "float32", "high": "float32", "low": "float32", "close": "float32", "volume": "float32"}).to_parquet(p)
        print("   1s", e["datum"], flush=True)


def cene() -> None:
    cene_minute()
    for y in range(2017, 2027):
        cene_sekunde(y)


if __name__ == "__main__":
    kaj = sys.argv[1] if len(sys.argv) > 1 else "dogodki"
    if kaj == "sekunde":
        cene_sekunde(int(sys.argv[2]))
    else:
        {"dogodki": dogodki, "presenecenja": presenecenja, "cene": cene, "minute": cene_minute}[kaj]()
