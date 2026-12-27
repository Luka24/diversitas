"""Četrtletja in pričakovani padci: BTC v trendu 75 % proti MIX in danes (vse V90), produkcijske funkcije.
Izhod: testing/data/cetrtletja.json"""
import json
from dataclasses import replace

import numpy as np
import pandas as pd

import preverba_zgodnji_vstop as P
from diversitas.config import LeanConfig
from diversitas.strategy import position, run_strategy, traded_fraction
from hedged_motor import ROOT, ab
from shared.warmup import trim_warmup
from zadnjih5 import DO, UTEZI, T, knjiga

L = replace(LeanConfig(), alt_btc_mix=True, use_vol_sizing=True)      # MIX+V90, do 2026-12-27 privzeto
C = {"MIX": L, "A75": replace(L, alt_btc_mix=False, alt_btc_hedged=True, hedged_pct=75.0, hedged_max_days=40, hedged_stop_pct=0.0),
     "danes": replace(P.B, use_vol_sizing=True)}
px = ab.cene(); R = {}
for k, c in C.items():
    rk = {}
    for s, d in px.items():
        df = trim_warmup(run_strategy(d, btc_daily=None if s == "BTC" else px["BTC"], config=c).df)
        rk[s] = (position(df, c), traded_fraction(df, c).fillna(0.), df)
    # vsako okno začne s ciljnimi utežmi, kot v vseh prejšnjih tabelah
    R[k] = {o: knjiga(rk, px, UTEZI, od, DO)[0] for o, od in {"2017": T("2017-01-01"), "5l": P.OD5}.items()}
res = {}
D = pd.DataFrame({k: R[k]["2017"] for k in C})
q = D.groupby([D.index.year, D.index.quarter]).apply(lambda x: ((1 + x).prod() - 1) * 100)
q["A-MIX"] = q["A75"] - q["MIX"]; q["A-danes"] = q["A75"] - q["danes"]
print(q.round(1).to_string())
for nm, z in (("vse", q), ("od 2022", q[q.index.get_level_values(0) >= 2022])):
    print(nm, "n", len(z))
    for c in ("A-MIX", "A-danes"):
        x = z[c]
        print("  ", c, "boljši", int((x > .05).sum()), "slabši", int((x < -.05).sum()), "enako", int((x.abs() <= .05).sum()), "povp", round(x.mean(), 2), "med", round(x.median(), 2), "brez 2 najboljših", round(np.sort(x)[:-2].mean(), 2), "min/max", round(x.min(), 1), round(x.max(), 1))
    print("   negativnih četrtletij", {k: int((z[k] < 0).sum()) for k in C}, "najslabše", {k: round(z[k].min(), 1) for k in C})

def padci(r, n=6):
    eq = (1 + r).cumprod(); vrh = eq.cummax(); dd = eq / vrh - 1; out = []
    for _, g in dd.groupby((dd == 0).cumsum()):
        if g.min() < -.05:
            out.append((round(g.min() * 100, 1), str(g.index[0].date()), str(g.idxmin().date()), str(g.index[-1].date()), len(g) - 1))
    return sorted(out)[:n]
for k in C:
    print("\nPADCI", k); [print("  ", x) for x in padci(R[k]["2017"])]
    r = R[k]["2017"]; dd = (1 + r).cumprod() / (1 + r).cumprod().cummax() - 1; d5 = dd[dd.index >= P.OD5]
    print("   zadnjih 5 let: dni pod vrhom >10 %:", round(100 * (d5 < -.1).mean()), "%, >15 %:", round(100 * (d5 < -.15).mean()), "%; trenutni", round(dd.iloc[-1] * 100, 1))

rng = np.random.default_rng(5)
def boot(X, h, n=4000, b=60):
    m = len(X); k = int(np.ceil(h / b)); out = []
    for _ in range(n):
        i = ((rng.integers(0, m, k)[:, None] + np.arange(b)) % m).ravel()[:h]
        eq = np.cumprod(1 + X[i], axis=0); vr = np.maximum(np.maximum.accumulate(eq, axis=0), 1)
        out.append(np.r_[(eq / vr - 1).min(axis=0) * 100, (eq[-1] ** (365 / h) - 1) * 100])
    return np.array(out)
ks = list(C)
for vzorec, X in (("zadnjih 5 let", np.column_stack([R[k]["5l"] for k in ks])), ("od 2018", D[D.index >= T("2018-01-01")][ks].to_numpy())):
    for h in (365, 1095, 1825):
        Z = boot(X, h); print(f"\nBOOT {vzorec}, {h // 365} let")
        for j, k in enumerate(ks):
            dd, c = Z[:, j], Z[:, 3 + j]
            v = {"DD med": np.median(dd), "DD slab 10%": np.percentile(dd, 10), "DD zelo slab 5%": np.percentile(dd, 5), "P DD>20": 100 * (dd < -20).mean(), "P DD>25": 100 * (dd < -25).mean(), "P DD>30": 100 * (dd < -30).mean(), "P izguba": 100 * (c < 0).mean(), "CAGR med": np.median(c)}
            res[f"{vzorec} {h} {k}"] = {a: round(float(b), 1) for a, b in v.items()}; print("  ", k, res[f"{vzorec} {h} {k}"])
        d = Z[:, 4] - Z[:, 3]; print("   A75 − MIX CAGR: P>0", round(100 * (d > 0).mean()), "% interval", np.percentile(d, [2.5, 50, 97.5]).round(1))
q.index = [f"{a} Q{b}" for a, b in q.index]
(ROOT / "testing/data/cetrtletja.json").write_text(json.dumps({"q": q.round(2).to_dict("index"), "boot": res}, ensure_ascii=False, indent=1), encoding="utf-8")
