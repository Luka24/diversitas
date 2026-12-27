"""»BTC v trendu 75 %, 40 dni« + V90: ali delno pozicijo prodamo, ko BTC izstopi iz trenda?
Ena sama vnaprej določena sprememba. BTC znak ob zaključku t velja od t+1, kot vsi drugi.
Merilo: izhod je boljši, če na knjigi (5 let, od 2017) in na naključnih knjigah (5 let, 2019-21)
CAGR ni nižji IN padec ni globlji. Izhod: testing/data/izhod_z_btc.json"""
import json
from dataclasses import replace

import numpy as np
import pandas as pd

import dva_znaka as D
import iskanje_vstopov as I
import preverba_zgodnji_vstop as P
from hedged_motor import ROOT, ab
from zadnjih5 import DO, UTEZI, T, knjiga, plosca
import diversitas.strategy as S

F = P.FLOOR
S._levels = lambda df, cfg: df["lvl"].to_numpy(float)
CFG = replace(P.B, use_vol_sizing=True)


def z_izhodom(btc, own, dni=40):
    out, i, n = np.zeros(len(btc), bool), 0, len(btc)
    while i < n:
        if btc[i] and not own[i] and (i == 0 or not btc[i - 1]):
            j = i
            while j < n and j - i < dni and not own[j] and btc[j]:
                out[j] = True; j += 1
            i = max(j, i + 1)
        else:
            i += 1
    return out


px, oos = ab.cene(), I.cene()["oos"]
bp = P.btc_prev(px["BTC"])
R, dog = {}, []
for pre, src in (("k:", px), ("o:", oos)):
    for s, d in src.items():
        try:
            df, own, a, _ = D.stanja(d, bp, s == "BTC" and pre == "k:")
        except ValueError:
            continue
        btc = df["bp"].to_numpy(bool); e = z_izhodom(btc, own) if a.any() else a
        r = df["close"].pct_change().fillna(0.).to_numpy(); out = {}
        for k, m in (("brez hedged", a & False), ("do 40 dni", a), ("+ izhod z BTC", e)):
            df["lvl"] = np.where(own, 1., np.where(m, .75, F))
            out[k] = S._sleeve_path(df, CFG)
        R[pre + s] = (df.index, r, out)
        raz = a & ~e; z = np.flatnonzero(raz & ~np.r_[False, raz[:-1]])
        for i in z:
            j = i
            while j < len(raz) and raz[j]: j += 1
            dog.append((pre + s, df.index[i], j - i, 100 * (np.prod(1 + r[i:j]) - 1)))
K = ["brez hedged", "do 40 dni", "+ izhod z BTC"]
res = {k: {} for k in K}
for k in K:
    rk = {s: tuple(pd.Series(z, R["k:" + s][0]) for z in R["k:" + s][2][k]) for s in px}
    for o, od in {"12m": T("2025-12-01"), "3l": T("2023-12-01"), "5l": P.OD5, "2017": T("2017-01-01")}.items():
        r = knjiga(rk, px, UTEZI, od, DO)[0]; q = plosca(r); res[k][o] = [round(float(q["cagr"]), 1), round(float(q["maxdd"]), 1)]
    res[k]["leta"] = [round(float(np.prod(1 + r[r.index.year == y].to_numpy()) - 1) * 100, 1) for y in range(2017, 2027)]
    res[k]["posli"] = round(float(np.mean([(rk[s][1][rk[s][1].index >= P.OD5] > 1e-6).sum() / 5 for s in px if s != "BTC"])), 1)
rng = np.random.default_rng(7)
for o, (od, do) in {"5l": (P.OD5, DO), "2019-21": (T("2019-01-01"), P.PRED)}.items():
    idx = pd.date_range(od, do, freq="D"); sy = [s for s in R if s[0] == "o" and R[s][0][0] <= max(od, T("2020-07-01"))]
    W = np.zeros((len(sy), 1000)); izb = np.array([rng.choice(len(sy), 5, replace=False) for _ in range(1000)]); W[izb.T, np.arange(1000)] = .1
    kr = lambda k, s: np.cumprod(1 + pd.Series(R[s][2][k][0] * R[s][1] - R[s][2][k][1] * .003, R[s][0]).reindex(idx).fillna(0.).to_numpy())
    X = {}
    for k in K:
        eq = np.column_stack([kr(k, s) for s in sy]) @ W + .5 * kr(k, "k:BTC")[:, None]
        X[k] = (eq[-1] ** (365 / len(idx)) - 1) * 100, (eq / np.maximum.accumulate(eq, axis=0) - 1).min(axis=0) * 100
    for k in K:
        c, dd = X[k]; res[k]["nak " + o] = {"CAGR": round(float(np.median(c)), 1), "DD": round(float(np.median(dd)), 1), "boljši od do 40 dni %": round(100 * float((c > X["do 40 dni"][0] + 1e-9).mean())), "plitvejši %": round(100 * float((dd > X["do 40 dni"][1] + 1e-9).mean()))}
g = pd.DataFrame(dog, columns=["s", "izhod", "dni", "donos"])
dg = g.groupby("izhod").agg(kovancev=("s", "size"), dni=("dni", "median"), med=("donos", "median"), povp=("donos", "mean")).round(1)
res["dogodki"] = {str(k.date()): v for k, v in dg.to_dict("index").items()}
kn = g[g.s.str.startswith("k:")]
(ROOT / "testing/data/izhod_z_btc.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
for k in K: print(k); [print("   ", a, b) for a, b in res[k].items()]
print("\nPo BTC izhodu do konca 40 dni (donos alta, ki bi ga še držali):\n", dg.to_string()); print("\nknjiga:\n", kn.round(1).to_string())
