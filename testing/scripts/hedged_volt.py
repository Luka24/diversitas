"""Ciljanje volatilnosti na danasnji knjigi, zdaj ko delne pozicije niso vec izkljucene.

    python testing/scripts/hedged_volt.py

Ponovitev dela 1d/1e iz porocila o altih na svezih podatkih in na danasnji
knjigi (BTC 50 %, alti po 10 %, fiksni rokavi), z istim motorjem kot test HEDGED.

    p = signal * min(1, X / sigma60)          sigma60 = 60-dnevna, do vceraj
    dno 5 % ostane, ko je signal BEAR

Posel se izvede ob spremembi signala in ko se ciljna pozicija od drzane razlikuje
za vec kot 10 odstotnih tock (Carverjev pas proti prometu, standard iz literature,
ne izbran po rezultatu).

Razlicice: po sredstvu X = 50, 70, 90 %. Vzvoda ni.
Primerjava: H0 in H0, pomnozen tako, da ima enako izpostavljenost (le za donos in padec,
Sortino je neodvisen od obsega).

Izhod: testing/data/hedged_volt.json
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from hedged_motor import (FLOOR, HOLDOUT, ROOT, S_BULL, SVEZE, VAL, ab, metrike, nalozi,
                          neto, pot)

OUT = ROOT / "testing" / "data" / "hedged_volt.json"
PAS = 0.10


def pot_vol(df: pd.DataFrame, X: float):
    lr = np.log(df["close"]).diff()
    sig = (lr.rolling(60).std() * np.sqrt(365)).shift(1).to_numpy()
    bull = (df["prev_signal_state"] == S_BULL).to_numpy()
    sk = np.where(np.isfinite(sig), np.minimum(1.0, X / sig), 1.0)   # brez zgodovine: brez skaliranja
    cilj = np.where(bull, sk, FLOOR)
    ret = df["close"].pct_change().fillna(0.0).to_numpy().copy()
    if "prev_close" in df.columns and pd.notna(df["prev_close"].iloc[0]):
        ret[0] = df["close"].iloc[0] / df["prev_close"].iloc[0] - 1.0
    n = len(df)
    held, traded = np.empty(n), np.zeros(n)
    va, vc = cilj[0], 1 - cilj[0]
    pb = bull[0]
    for i in range(n):
        tot = va + vc
        cur = va / tot
        if bull[i] != pb or abs(cilj[i] - cur) > PAS:
            traded[i] = abs(cilj[i] - cur)
            va, vc = cilj[i] * tot, (1 - cilj[i]) * tot
            pb = bull[i]
        held[i] = va / (va + vc)
        va *= 1 + ret[i]
    return pd.Series(held, index=df.index), pd.Series(traded, index=df.index)


def boot_dd(a: pd.Series, b: pd.Series, n_boot=2000, blok=20, seme=11):
    def mdd(x):
        eq = np.cumprod(1 + x)
        return (eq / np.maximum.accumulate(eq) - 1).min() * 100
    x, y = a.to_numpy(float), b.to_numpy(float)
    rng = np.random.default_rng(seme)
    n = len(x)
    out = np.empty(n_boot)
    for k in range(n_boot):
        idx = np.empty(n, dtype=np.int64)
        i = 0
        while i < n:
            z = rng.integers(0, n)
            d = min(rng.geometric(1 / blok), n - i)
            idx[i:i + d] = (z + np.arange(d)) % n
            i += d
        out[k] = mdd(x[idx]) - mdd(y[idx])
    return round(mdd(x) - mdd(y), 1), [round(float(v), 1) for v in np.percentile(out, [5, 95])]


def main() -> int:
    px, tr = nalozi()
    idx = tr["BTC"].index
    idx = idx[idx >= tr["ETH"].index[0]]
    base = {s: pot(df, None) + (df,) for s, df in tr.items()}
    r0, iz0 = ab.knjiga(base, px, ab.UTEZI, idx)
    okna = {"celo": idx, "trening": idx[idx < VAL], "validacija": idx[(idx >= VAL) & (idx < HOLDOUT)],
            "holdout": idx[idx >= HOLDOUT], "svez": idx[idx >= SVEZE]}
    res = {"H0": {o: metrike(r0.loc[ii]) for o, ii in okna.items()}, "H0_izpost": round(float(iz0.mean()) * 100, 1)}
    print("H0", res["H0"]["celo"], "izp", res["H0_izpost"])
    for X in (0.5, 0.7, 0.9):
        rok = {s: pot_vol(df, X) + (df,) for s, df in tr.items()}
        rv, izv = ab.knjiga(rok, px, ab.UTEZI, idx)
        k = float(izv.mean() / iz0.mean())
        rk = r0 * k                                   # H0 pri enaki izpostavljenosti (priblizek)
        o = {"izpost": round(float(izv.mean()) * 100, 1), "okna": {}}
        for on, ii in okna.items():
            mv, m0, mk = metrike(rv.loc[ii]), metrike(r0.loc[ii]), metrike(rk.loc[ii])
            o["okna"][on] = {"var": mv, "H0": m0, "H0_enaka_izp": mk}
        o["ci90_sortino"] = [round(v, 3) for v in ab.ci(rv, r0)]
        o["dMaxDD_H0"] = boot_dd(rv, r0)
        o["dMaxDD_enaka_izp"] = boot_dd(rv, rk)
        pos = {}
        for s in tr:
            a = metrike(neto(tr[s], *rok[s][:2]), *rok[s][:2])
            b = metrike(neto(tr[s], *base[s][:2]), *base[s][:2])
            pos[s] = {"var": a, "H0": b}
        o["posamezno"] = pos
        res[f"vol{int(X * 100)}"] = o
        c = o["okna"]["celo"]
        print(f"vol{int(X*100)} izp {o['izpost']} | S {c['var']['sortino']} vs {c['H0']['sortino']} IZ {o['ci90_sortino']} | "
              f"CAGR {c['var']['cagr']} vs {c['H0']['cagr']} (enaka izp {c['H0_enaka_izp']['cagr']}) | "
              f"DD {c['var']['maxdd']} vs {c['H0']['maxdd']} (enaka izp {c['H0_enaka_izp']['maxdd']}) "
              f"dDD {o['dMaxDD_H0']} enaka {o['dMaxDD_enaka_izp']} | ulcer {c['var']['ulcer']} vs {c['H0']['ulcer']}")
        for on in ("validacija", "holdout", "svez"):
            w = o["okna"][on]
            print(f"    {on}: S {w['var']['sortino']} vs {w['H0']['sortino']} DD {w['var']['maxdd']} vs {w['H0']['maxdd']}")
    OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False, default=float), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
