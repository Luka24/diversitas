"""Dodatni izračuni k analizi obresti (opisni, niso v predreg).

    python testing/scripts/obresti_dodatno.py

A  faze obrestne mere (dvigovanje / pavza / zniževanje / ničla) in uspešnost Lean
   na BTC in na knjigi (BTC 50 %, alti po 10 %) proti držanju
B  Powellovi govori v Jackson Holu (iz seznama govorov Fed-a), 10:00 ET,
   kontrola ure iz največjega minutnega premika
C  japonska centralna banka, julij in avgust 2024: dnevni potek
D  pričakovano nihanje iz opcij (Deribit DVOL, urno) okoli izjav FOMC od 2021
"""
from __future__ import annotations

import json
import re
import sys
import time
import warnings
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import requests

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "lean"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
from testing.scripts.obresti_analiza import D, DAY, M, cena, dogodki, minutni, r  # noqa: E402
from testing.scripts.alti_parametri2 import sortino  # noqa: E402

UA = {"User-Agent": "Mozilla/5.0 (research script)"}
NY = ZoneInfo("America/New_York")
res: dict = {}


def get(url, **kw):
    for i in range(4):
        try:
            x = requests.get(url, headers=UA, timeout=40, **kw)
            if x.status_code == 200:
                return x
        except requests.RequestException:
            pass
        time.sleep(2 + 2 * i)
    raise RuntimeError(url)


# ── A faze ────────────────────────────────────────────────────────────────────
def faze(ev: pd.DataFrame) -> pd.DataFrame:
    """Dnevna oznaka faze iz zaporedja sprememb mere."""
    ch = ev[ev["sprememba_bt"] != 0][["t0", "sprememba_bt", "razpon"]].reset_index(drop=True)
    dni = pd.date_range("2017-01-01", "2026-11-21", freq="D", tz="UTC")
    lab = pd.Series("pavza", index=dni)
    # pred prvo spremembo 2017: cikel dvigov (zadnji dvig 2016-12-14)
    zad_smer, zad_t = 1, pd.Timestamp("2016-12-15", tz="UTC")
    for i, c in ch.iterrows():
        smer = np.sign(c["sprememba_bt"])
        t = c["t0"].normalize()
        if smer == zad_smer and (t - zad_t).days <= 120:
            lab[(lab.index > zad_t) & (lab.index <= t)] = "dvigovanje" if smer > 0 else "zniževanje"
        zad_smer, zad_t = smer, t
    nicla_od, nicla_do = pd.Timestamp("2020-03-16", tz="UTC"), pd.Timestamp("2022-03-16", tz="UTC")
    lab[(lab.index >= nicla_od) & (lab.index < nicla_do)] = "ničla"
    # 2017 do prvega dviga 2017-03-15 je del cikla dvigov
    lab[lab.index <= pd.Timestamp("2017-03-15", tz="UTC")] = "dvigovanje"
    return lab


def del_a(ev):
    print("A  faze obrestne mere in Lean")
    from diversitas.config import LeanConfig
    from diversitas.strategy import position, run_strategy, traded_fraction
    from shared.warmup import trim_warmup
    from testing.scripts import alti_po_btc_signalu as ab
    lab = faze(ev)
    # strnjena obdobja
    seg = (lab != lab.shift()).cumsum()
    obd = [(g.index[0].date(), g.index[-1].date(), g.iloc[0]) for _, g in lab.groupby(seg)]
    print("   obdobja:", [(str(a), str(b), f) for a, b, f in obd])
    cfg = LeanConfig()
    px = ab.cene()
    btc = px["BTC"].copy()
    btc.index = pd.DatetimeIndex(pd.to_datetime(btc.index, utc=True)).as_unit("ns").normalize()
    df = trim_warmup(run_strategy(btc, config=cfg).df)
    pos, tf = position(df, cfg), traded_fraction(df, cfg).fillna(0.0)
    ret = df["close"].pct_change().fillna(0.0)
    lean = pos * ret - tf * 0.003
    var, tr = ab.poti(px)
    idx = tr["BTC"].index
    idx = idx[idx >= tr["ETH"].index[0]]
    A, _ = ab.knjiga(var["A"], px, ab.UTEZI, idx)
    hold = {s: (pd.Series(1.0, index=tr[s].index), pd.Series(0.0, index=tr[s].index), tr[s]) for s in ab.UTEZI}
    H, _ = ab.knjiga(hold, px, ab.UTEZI, idx)
    for x in (A, H):
        x.index = pd.DatetimeIndex(x.index).as_unit("ns").normalize()
    rows = []
    for f in ("dvigovanje", "pavza", "zniževanje", "ničla"):
        dd = lab[lab == f].index
        def st(x):
            x = x.reindex(dd).dropna()
            e = (1 + x).prod()
            return round(float(e ** (365 / len(x)) - 1) * 100, 1), round(sortino(x.to_numpy()), 2), len(x)
        a, b, k, h = st(lean), st(ret), st(A), st(H)
        rows.append({"faza": f, "dni": a[2], "BTC_lean_letno_%": a[0], "BTC_drzanje_letno_%": b[0], "BTC_lean_sortino": a[1],
                     "BTC_drzanje_sortino": b[1], "v_trgu_%": round(float((pos.reindex(dd) > .5).mean() * 100), 1),
                     "knjiga_lean_letno_%": k[0], "knjiga_drzanje_letno_%": h[0]})
    df_ = pd.DataFrame(rows)
    print(df_.to_string(index=False))
    res["A"] = {"obdobja": [(str(a), str(b), f) for a, b, f in obd], "tabela": rows}


# ── B Jackson Hole ────────────────────────────────────────────────────────────
def del_b(ev):
    print("\nB  Powell v Jackson Holu")
    govori = []
    for y in range(2018, 2027):
        t = get(f"https://www.federalreserve.gov/newsevents/speech/{y}-speeches.htm").text
        for d in sorted(set(re.findall(rf"speech/powell({y}0[78]\d\d)a\.htm", t))):
            h = get(f"https://www.federalreserve.gov/newsevents/speech/powell{d}a.htm").text
            if re.search(r"Jackson Hole|Economic Policy Symposium", h):
                govori.append(d)
            time.sleep(0.3)
    print("   govori:", govori)
    vsi = list(ev["t0"])
    rows = []
    for c in ("BTC", "ETH", "SOL"):
        s = minutni(c)
        for d in govori:
            ura = (9, 10) if d == "20200827" else (10, 0)        # 2020 virtualno ob 9:10 ET
            t0 = pd.Timestamp(f"{d[:4]}-{d[4:6]}-{d[6:]} {ura[0]:02d}:{ura[1]:02d}").tz_localize(NY).tz_convert("UTC")
            if t0 < s.index[0] + 30 * DAY:
                continue
            idx = pd.date_range(t0 - 60 * M, t0 + 60 * M, freq="min", tz="UTC")
            lr = np.abs(np.log(s.reindex(idx).ffill()).diff())
            tmax = int((lr.idxmax() - t0).total_seconds() // 60)
            rec = {"kovanec": c, "datum": d, "t_max_min": tmax, "H60": r(s, t0, t0 + 60 * M, 2 * M),
                   "DAN": r(s, t0, t0.normalize() + DAY, 2 * M), "D7": r(s, t0, t0 + 7 * DAY, 2 * M)}
            pl = []
            for k in (-4, -3, -2, -1, 1, 2, 3, 4):
                sh = pd.Timedelta(weeks=k)
                if any(abs(t0 + sh - x) < 3 * DAY for x in vsi):
                    continue
                pl.append(abs(r(s, t0 + sh, t0 + sh + 60 * M, 2 * M)))
            rec["razmerje_H60"] = round(abs(rec["H60"]) / float(np.nanmedian(pl)), 2) if pl else None
            rows.append(rec)
    df = pd.DataFrame(rows)
    print(df.round(2).to_string(index=False))
    res["B"] = df.to_dict("records")


# ── C japonska 2024 ───────────────────────────────────────────────────────────
def del_c():
    print("\nC  Japonska centralna banka, 31. 7. 2024 (dvig), dnevne zaključne cene")
    out = {}
    for c in ("BTC", "ETH", "SOL"):
        px = pd.read_parquet(ROOT / "testing" / "data" / "lead_lag" / f"{c}_1d.parquet")["close"]
        px.index = pd.DatetimeIndex(pd.to_datetime(px.index, utc=True)).as_unit("ns").normalize()
        w = px["2024-07-26":"2024-08-12"]
        base = float(w.loc["2024-07-30"])
        out[c] = {str(k.date()): round((float(v) / base - 1) * 100, 1) for k, v in w.items()}
    spx = pd.read_parquet(ROOT / "testing" / "data" / "SPX.parquet").iloc[:, 0]
    spx.index = pd.DatetimeIndex(pd.to_datetime(spx.index, utc=True)).as_unit("ns").normalize()
    w = spx["2024-07-26":"2024-08-12"]
    base = float(w.loc["2024-07-30"])
    out["SPX"] = {str(k.date()): round((float(v) / base - 1) * 100, 1) for k, v in w.items()}
    print(pd.DataFrame(out).to_string())
    res["C"] = out


# ── D DVOL ────────────────────────────────────────────────────────────────────
def dvol(cur: str) -> pd.Series:
    p = D / f"dvol_{cur}.parquet"
    if p.exists():
        return pd.read_parquet(p)["dvol"]
    rows = {}
    t = int(pd.Timestamp("2021-03-24", tz="UTC").timestamp() * 1000)
    end = int(pd.Timestamp("2026-11-25", tz="UTC").timestamp() * 1000)
    while t < end:
        t2 = min(t + 1000 * 3600 * 1000, end)
        j = get("https://www.deribit.com/api/v2/public/get_volatility_index_data",
                params={"currency": cur, "start_timestamp": t, "end_timestamp": t2, "resolution": 3600}).json()
        for x in j.get("result", {}).get("data", []):
            rows[int(x[0])] = float(x[4])
        t = t2
        time.sleep(0.2)
    s = pd.Series(rows).sort_index()
    s.index = pd.to_datetime(s.index, unit="ms", utc=True)
    s.rename("dvol").to_frame().to_parquet(p)
    return s


def del_d(ev):
    print("\nD  pričakovano nihanje iz opcij (DVOL) okoli izjav FOMC")
    out = {}
    for cur in ("BTC", "ETH"):
        s = dvol(cur)
        # vrednost ob uri t = zaključek urne sveče, ki se začne ob t-1 h
        s.index = s.index + pd.Timedelta(hours=1)
        e = ev[ev["t0"] >= s.index[0] + 2 * DAY]
        rows = []
        for _, x in e.iterrows():
            t0 = x["t0"].floor("h")
            v = {k: cena(s, t0 + pd.Timedelta(hours=h), pd.Timedelta(hours=2)) for k, h in
                 (("m24", -24), ("m1", 0), ("p2", 2), ("p24", 24))}
            rows.append({"datum": x["datum"], **v, "H60": r(minutni(cur) if cur == "BTC" else _eth(), x["t0"], x["t0"] + 60 * M, 2 * M)})
        df = pd.DataFrame(rows).dropna()
        df["pred_sprem"] = df["m1"] - df["m24"]
        df["po_sprem"] = df["p2"] - df["m1"]
        df["po24_sprem"] = df["p24"] - df["m1"]
        # pričakovani 1-urni premik iz DVOL ob objavi: dvol% / sqrt(24*365)
        df["pricak_1h_%"] = df["m1"] / np.sqrt(24 * 365)
        out[cur] = {"n": len(df), "pred_24h_tocke_med": round(float(df.pred_sprem.median()), 2),
                    "po_2h_tocke_med": round(float(df.po_sprem.median()), 2), "po_24h_tocke_med": round(float(df.po24_sprem.median()), 2),
                    "delez_padca_po_2h": round(float((df.po_sprem < 0).mean()), 2),
                    "pricak_1h_med_%": round(float(df["pricak_1h_%"].median()), 2),
                    "dejanski_abs_1h_med_%": round(float(df["H60"].abs().median()), 2)}
        print(f"   {cur}: {out[cur]}")
    res["D"] = out


def _eth():
    return minutni("ETH")


def main() -> int:
    ev = dogodki()
    del_a(ev)
    del_b(ev)
    del_c()
    del_d(ev)
    (ROOT / "testing" / "data" / "obresti_dodatno.json").write_text(json.dumps(res, indent=1, default=str, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
