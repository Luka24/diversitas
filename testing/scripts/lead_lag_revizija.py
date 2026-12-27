"""Revizija lead_lag.py in alti_po_btc_signalu.py: kar se z branjem ne da preveriti.

    python testing/scripts/lead_lag_revizija.py

 R1  makro: macro.parquet je ze zamaknjen za 1 dan (macro_data.py:92), lead_lag.py
     ga je zamaknil se enkrat -> test je meril zamik 2 dni. Tu pravilno, in s
     kontrolo poravnave (korelacija istega dne mora biti ociten vrh).
 R2  dnevni Granger z navadnim F (statsmodels), kot neodvisna kontrola HAC
 R3  vir/poravnava: lag-1 korelacija na cene_alti proti dnevnim iz urnih Binance
 R4  nelinearno: prelivanje volatilnosti |r|, ekstremni dnevi BTC, rezim
 R5  5-minutne svece: kje zamik zares je
 R6  urno pravilo: t-statistika bruto donosa, in z Binance provizijo 0,10 %
 R7  pogled v prihodnost v BTC signalu: signal na odrezanih podatkih
 R8  knjiga B-A: obcutljivost na dolzino bloka; skupni test cez vse alte
"""
from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import requests
import statsmodels.api as sm
from statsmodels.tsa.stattools import grangercausalitytests

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "lean"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from diversitas.config import LeanConfig  # noqa: E402
from diversitas.strategy import run_strategy  # noqa: E402
from shared.warmup import trim_warmup  # noqa: E402
from testing.scripts.lead_lag import COINS, DESIGN_END, bh, cene_alti, granger, nw_lags  # noqa: E402
from testing.scripts import alti_po_btc_signalu as ab  # noqa: E402

D = ROOT / "testing" / "data"
ALTS = COINS[1:]
res: dict = {}


def hac(y, X):
    Z = pd.concat([y.rename("y"), X], axis=1).dropna()
    m = sm.OLS(Z["y"], sm.add_constant(Z.drop(columns="y"))).fit(
        cov_type="HAC", cov_kwds={"maxlags": nw_lags(len(Z))})
    return m, len(Z)


def r1(r):
    print("=" * 78, "\nR1  MAKRO, pravilna poravnava\n")
    spx = pd.read_parquet(D / "SPX.parquet").iloc[:, 0]
    spx.index = pd.to_datetime(spx.index, utc=True).normalize()
    mac = pd.read_parquet(D / "macro.parquet")
    mac.index = pd.to_datetime(mac.index, utc=True).normalize() - pd.Timedelta(days=1)  # razveljavi shift
    mac = mac[mac.index.dayofweek < 5]
    preds = {"SPX": np.log(spx).diff(), "DXY": np.log(mac["dxy"]).diff(),
             "VIX": mac["vix"].diff(), "HYG": np.log(mac["hyg"]).diff(),
             "kredit": mac["credit"].diff()}
    # kontrola poravnave: korelacija napovednika na dan d z BTC na dan d+k
    print("  kontrola poravnave, corr(x_d, BTC_{d+k}):")
    for ime, x in preds.items():
        x = x.dropna()
        x = x[x != 0]
        row = {}
        for k in (-1, 0, 1, 2):
            xx = x.copy()
            xx.index = xx.index + pd.Timedelta(days=k)
            z = pd.concat([xx, r["BTC"]], axis=1).dropna()
            row[k] = round(float(z.iloc[:, 0].corr(z.iloc[:, 1])), 3)
        print(f"     {ime:7s} " + "  ".join(f"k={k:+d}:{v:+.3f}" for k, v in row.items()))
    rows = []
    for ime, x in preds.items():
        x = x.dropna()
        x = x[x != 0]
        x.index = x.index + pd.Timedelta(days=1)
        for tgt in COINS:
            for okno, sl in (("vse", slice(None)), ("nacrt", slice(None, DESIGN_END)),
                             ("holdout", slice(DESIGN_END + pd.Timedelta(days=1), None))):
                X = pd.concat({"x": x, "y1": r[tgt].shift(1)}, axis=1)
                Z = pd.concat([r[tgt].rename("y"), X], axis=1).dropna().loc[sl]
                if len(Z) < 100:
                    continue
                m, n = hac(Z["y"], Z[["x", "y1"]])
                rows.append({"x": ime, "cilj": tgt, "okno": okno, "n": n,
                             "t": float(m.tvalues["x"]), "p": float(m.pvalues["x"])})
    df = pd.DataFrame(rows)
    df["q"] = np.nan
    for _, g in df.groupby("okno"):
        df.loc[g.index, "q"] = bh(g["p"].to_numpy())
    for okno in ("vse", "nacrt", "holdout"):
        g = df[df.okno == okno]
        print(f"\n  {okno}: q<0,10 {int((g.q < .10).sum())}/{len(g)}; t-statistike:")
        print(g.pivot(index="x", columns="cilj", values="t")[[c for c in COINS if c in set(g.cilj)]].round(2).to_string())
    res["R1"] = df.to_dict("records")


def r2(r):
    print("=" * 78, "\nR2  NAVADNI F-TEST (kontrola HAC), BTC -> alt\n")
    out = {}
    for alt in ALTS:
        z = r[[alt, "BTC"]].dropna()
        g = grangercausalitytests(z[[alt, "BTC"]], maxlag=[1, 5], verbose=False)
        out[alt] = {L: float(g[L][0]["ssr_ftest"][1]) for L in (1, 5)}
        hh = {L: granger(z[alt], z["BTC"], L)["p"] for L in (1, 5)}
        print(f"   {alt:5s} F p(L=1)={out[alt][1]:.3f} p(L=5)={out[alt][5]:.3f}"
              f"   |  HAC p(L=1)={hh[1]:.3f} p(L=5)={hh[5]:.3f}")
    res["R2"] = out


def r3(r):
    print("=" * 78, "\nR3  VIR: lag-1 korelacija, cene_alti proti urnim (Binance, HYPE Hyperliquid)\n")
    h = pd.DataFrame({s: pd.read_parquet(D / "lead_lag" / f"{s}_1h.parquet")["close"] for s in COINS})
    dB = np.log(h.resample("1D").last()).diff()
    a, b = r.index.intersection(dB.index)[1], r.index[-1]
    for alt in ALTS:
        x = r.loc[a:b, [alt, "BTC"]].dropna()
        y = dB.loc[a:b, [alt, "BTC"]].dropna()
        print(f"   {alt:5s} cene_alti: isti dan {x[alt].corr(x.BTC):+.3f}, lag1 {x[alt].corr(x.BTC.shift(1)):+.3f}"
              f"   urni: isti dan {y[alt].corr(y.BTC):+.3f}, lag1 {y[alt].corr(y.BTC.shift(1)):+.3f}"
              f"   n={len(x)}/{len(y)}")


def r4(r, btc_close):
    print("=" * 78, "\nR4  NELINEARNO\n")
    out = {"vol": [], "ekstremi": [], "rezim": []}
    a = r.abs()
    print("  (a) prelivanje volatilnosti |r|: Granger BTC -> alt in obratno, HAC, L=1")
    for alt in ALTS:
        g1 = granger(a[alt], a["BTC"], 1)
        g2 = granger(a["BTC"], a[alt], 1)
        out["vol"].append({"alt": alt, "btc->alt_t": g1["t1"], "btc->alt_p": g1["p"],
                           "alt->btc_t": g2["t1"], "alt->btc_p": g2["p"]})
        print(f"     {alt:5s} BTC->alt t={g1['t1']:+.2f} p={g1['p']:.3f}   alt->BTC t={g2['t1']:+.2f} p={g2['p']:.3f}")

    print("\n  (b) po ekstremnem dnevu BTC (zgornjih/spodnjih 5 % po 365-dnevnem oknu):"
          "\n      alt naslednji dan minus beta*BTC naslednji dan (ostanek), bp, t")
    for alt in ALTS:
        z = r[[alt, "BTC"]].dropna()
        beta = (z[alt].rolling(90).cov(z.BTC) / z.BTC.rolling(90).var()).shift(1)
        e_next = (z[alt] - beta * z.BTC).shift(-1)
        r_next = z[alt].shift(-1)
        hi_q = z.BTC.rolling(365, min_periods=180).quantile(0.95).shift(1)
        lo_q = z.BTC.rolling(365, min_periods=180).quantile(0.05).shift(1)
        for ime, m in (("dvig", z.BTC > hi_q), ("padec", z.BTC < lo_q)):
            for kaj, s in (("ostanek", e_next), ("donos", r_next)):
                v = s[m].dropna()
                if len(v) < 20:
                    continue
                t = v.mean() / (v.std(ddof=1) / np.sqrt(len(v)))
                out["ekstremi"].append({"alt": alt, "dan": ime, "kaj": kaj, "n": len(v),
                                        "bp": float(v.mean() * 1e4), "t": float(t)})
                print(f"     {alt:5s} po {ime:5s} {kaj:7s} {v.mean()*1e4:+7.1f} bp  t={t:+.2f}  n={len(v)}")

    print("\n  (c) rezim: BTC -> alt lag-1, ko je BTC nad / pod 200 SMA (vceraj)")
    up = (btc_close > btc_close.rolling(200).mean()).shift(1)
    lr = np.log(btc_close).diff()
    for alt in ALTS:
        for ime, m in (("nad", up == True), ("pod", up == False)):  # noqa: E712
            idx = m[m].index
            X = pd.concat({"x": lr.shift(1), "y1": r[alt].shift(1)}, axis=1).reindex(idx)
            Z = pd.concat([r[alt].reindex(idx).rename("y"), X], axis=1).dropna()
            if len(Z) < 100:
                continue
            mm, n = hac(Z["y"], Z[["x", "y1"]])
            out["rezim"].append({"alt": alt, "rezim": ime, "n": n, "b": float(mm.params["x"]),
                                 "t": float(mm.tvalues["x"])})
            print(f"     {alt:5s} {ime}: b={mm.params['x']:+.3f} t={mm.tvalues['x']:+.2f} n={n}")
    res["R4"] = out


def binance_5m(sym: str, dni: int = 30) -> pd.Series:
    p = D / "lead_lag" / f"{sym}_5m.parquet"
    if p.exists():
        return pd.read_parquet(p)["close"]
    end = int(pd.Timestamp.now(tz="UTC").floor("5min").timestamp() * 1000)
    start = end - dni * 86400 * 1000
    rows = []
    while start < end:
        q = requests.get("https://api.binance.com/api/v3/klines", timeout=20,
                         params={"symbol": f"{sym}USDT", "interval": "5m", "startTime": start, "limit": 1000})
        q.raise_for_status()
        page = q.json()
        if not page:
            break
        rows += page
        start = page[-1][0] + 300_000
    df = pd.DataFrame({"close": [float(x[4]) for x in rows]},
                      index=pd.to_datetime([x[0] for x in rows], unit="ms", utc=True))
    df = df[~df.index.duplicated()]
    df = df.iloc[:-1]                                    # zadnja je nezaprta
    df.to_parquet(p)
    return df["close"]


def r5():
    print("=" * 78, "\nR5  5-MINUTNE SVECE, zadnjih 30 dni (Binance)\n")
    P = pd.DataFrame({s: binance_5m(s) for s in ("BTC", "ETH", "SOL", "BNB", "LINK")})
    r = np.log(P).diff()
    print(f"   {P.index[0]} -> {P.index[-1]}, {len(P)} svec")
    out = {}
    for alt in ("ETH", "SOL", "BNB", "LINK"):
        xc = {k: float(r[alt].corr(r.BTC.shift(k))) for k in (-2, -1, 0, 1, 2, 3)}
        g = granger(r[alt], r.BTC, 1)
        g2 = granger(r.BTC, r[alt], 1)
        out[alt] = {"xcorr": xc, "btc->alt": g, "alt->btc": g2}
        print(f"   {alt:5s} " + " ".join(f"{k:+d}:{v:+.3f}" for k, v in xc.items()) +
              f"   BTC->alt b={g['b1']:+.3f} t={g['t1']:+.2f} | alt->BTC b={g2['b1']:+.3f} t={g2['t1']:+.2f}")
    res["R5"] = out


def r6():
    print("=" * 78, "\nR6  URNO PRAVILO: t bruto, in z provizijo Binance 0,10 %\n")
    h = pd.DataFrame({s: pd.read_parquet(D / "lead_lag" / f"{s}_1h.parquet")["close"] for s in COINS})
    rh = np.log(h).diff()
    out = []
    for alt in ALTS:
        z = rh[[alt, "BTC"]].dropna()
        sig = (z.BTC > z.BTC.rolling(24 * 30).quantile(0.99).shift(1)).astype(float)
        pos = sig.shift(1).fillna(0)
        g = (pos * (np.exp(z[alt]) - 1))[pos > 0]
        t = g.mean() / (g.std(ddof=1) / np.sqrt(len(g)))
        n_tr = int((pos.diff() > 0).sum())
        neto = g.sum() - 2 * n_tr * 0.0010
        out.append({"alt": alt, "ur_v_poziciji": len(g), "bp_na_uro": float(g.mean() * 1e4),
                    "t": float(t), "neto_binance_%": float(neto * 100)})
        print(f"   {alt:5s} ur v poziciji {len(g):4d}  {g.mean()*1e4:+6.1f} bp/uro  t={t:+.2f}"
              f"  neto pri 0,10 %/stran {neto*100:+7.1f} %")
    res["R6"] = out


def r7():
    print("=" * 78, "\nR7  POGLED V PRIHODNOST: BTC signal na odrezanih podatkih\n")
    px = ab.cene()["BTC"]
    cfg = LeanConfig()
    full = run_strategy(px, config=cfg).df["signal_state"]
    rng = np.random.default_rng(1)
    reze = sorted(rng.choice(np.arange(400, len(px) - 1), 40, replace=False))
    neuj = 0
    for k in reze:
        s = run_strategy(px.iloc[:k + 1], config=cfg).df["signal_state"].iloc[-1]
        neuj += int(s != full.iloc[k])
    print(f"   40 nakljucnih rezov: signal na zadnjem baru odrezanih podatkov se razlikuje v {neuj} primerih")
    res["R7"] = {"rezov": 40, "neujemanj": neuj}


def r8():
    print("=" * 78, "\nR8  KNJIGA B-A: dolzina bloka, in skupni test cez alte\n")
    px = ab.cene()
    var, tr = ab.poti(px)
    idx = tr["BTC"].index
    idx = idx[idx >= tr["ETH"].index[0]]
    A, _ = ab.knjiga(var["A"], px, ab.UTEZI, idx)
    B, _ = ab.knjiga(var["B"], px, ab.UTEZI, idx)
    out = {"blok": {}}
    for okno, ii in (("celo", idx), ("holdout", idx[idx >= ab.HOLDOUT])):
        for blok in (5, 20, 60):
            d, lo, hi = ab.ci(B.reindex(ii), A.reindex(ii), blok=blok)
            out["blok"][f"{okno}_{blok}"] = [d, lo, hi]
            print(f"   {okno:8s} blok {blok:3d}: d {d:+.3f} [{lo:+.3f}, {hi:+.3f}]")

    # skupni test: povprecje d Sortino cez ETH, SOL, BNB, LINK (vsi od 2021-06, ko obstaja SOL),
    # vzorceno z ISTIMI indeksi za vse, da korelacija med alti ostane
    print("\n   skupni test, povprecni d Sortino (BTC signal - lasten) cez ETH/SOL/BNB/LINK:")
    four = ["ETH", "SOL", "BNB", "LINK"]
    for okno in ("celo", "holdout"):
        ii = idx[idx >= max(tr[s].index[0] for s in four)]
        if okno == "holdout":
            ii = ii[ii >= ab.HOLDOUT]
        RA = np.column_stack([ab.knjiga(var["A"], px, {s: 1.0}, ii)[0].to_numpy() for s in four])
        RB = np.column_stack([ab.knjiga(var["B"], px, {s: 1.0}, ii)[0].to_numpy() for s in four])

        def stat(ix):
            return np.mean([ab.sortino(RB[ix, j]) - ab.sortino(RA[ix, j]) for j in range(4)])
        n = len(ii)
        d0 = stat(np.arange(n))
        rng = np.random.default_rng(7)
        bs = []
        for _ in range(2000):
            ix = np.empty(n, dtype=np.int64)
            i = 0
            while i < n:
                z0 = rng.integers(0, n)
                L = min(rng.geometric(1 / 20), n - i)
                ix[i:i + L] = (z0 + np.arange(L)) % n
                i += L
            bs.append(stat(ix))
        lo, hi = np.percentile(bs, [5, 95])
        p1 = float(np.mean(np.array(bs) <= 0))
        out[f"skupno_{okno}"] = [float(d0), float(lo), float(hi), p1, n]
        print(f"     {okno:8s} {ii[0].date()} -> {ii[-1].date()}: d {d0:+.3f} [{lo:+.3f}, {hi:+.3f}]"
              f"  delez bootstrapov <= 0: {p1:.3f}")
    res["R8"] = out


def main() -> int:
    raw = cene_alti()
    r = np.log(pd.DataFrame({s: raw[s]["close"] for s in COINS})).diff()
    r1(r)
    r2(r)
    r3(r)
    r4(r, raw["BTC"]["close"])
    r5()
    r6()
    r7()
    r8()
    (D / "lead_lag_revizija.json").write_text(json.dumps(res, indent=1, default=str))
    print("\nzapisano: testing/data/lead_lag_revizija.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
