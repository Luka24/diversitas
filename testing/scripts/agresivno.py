"""Test iz testing/nacrt_agresivno.md; pot pozicije je produkcijski _sleeve_path.
Izhod: testing/data/agresivno.json"""
import json
import os
from dataclasses import replace
from multiprocessing import Pool

import numpy as np
import pandas as pd

import dva_znaka as D
import iskanje_vstopov as I
import preverba_zgodnji_vstop as P
from hedged_motor import ROOT, ab
from zadnjih5 import DO, T, knjiga, plosca
import diversitas.strategy as S

F = P.FLOOR
G = (50, 60, 70, 80, 90, 100)
S._levels = lambda df, cfg: df["lvl"].to_numpy(float)          # le raven; V90, pas in drsenje so produkcijski


def raven(k, own, btc, a, b):
    if k == "danes":
        return np.where(own, 1., F)
    if k == "MIX":
        return np.where(own & btc, 1., np.where(own | btc, .5 + F / 2, F))
    f, s = k.split(); s = int(s) / 100
    if f == "M":
        return np.select([own & btc, own, btc], [1., .5 + F / 2, s], F)
    m = {"A": a, "AB": a, "N": btc, "NB": btc, "E": a | b}[f]
    top = 1. if f in ("AB", "NB") else s
    return np.select([own, m & b, m], [1., top if f != "E" else s, s], F)


VAR = [(k, 90) for k in ["MIX", "danes"] + [f"{f} {s}" for f in ("A", "N", "M", "E", "AB", "NB") for s in G]]
if os.environ.get("DELEZI"):                     # npr. DELEZI=65,75,85: samo A, loceno v datoteko
    VAR = [("MIX", 90), ("danes", 90)] + [(f"A {x}", 90) for x in os.environ["DELEZI"].split(",")]
else:
    VAR += [(k, v) for v in (120, 0) for k in ("MIX", "danes", "A 70", "A 100", "N 70", "N 100", "M 80")]


def sredstvo(arg):
    s, d, bp, je_btc = arg
    try:
        df, own, a, b = D.stanja(d, bp, je_btc)
    except ValueError:
        return s, None
    btc = df["bp"].to_numpy(bool)
    out = {}
    for k, v in VAR:
        df["lvl"] = raven("danes" if je_btc else k, own, btc, a, b)
        h, t = S._sleeve_path(df, replace(P.B, use_vol_sizing=v > 0, target_vol_pct=float(v or 90)))
        out[k, v] = (h, t)
    r = df["close"].pct_change().fillna(0.).to_numpy()
    return s, (df.index, r, out)


def main():
    px, oos = ab.cene(), I.cene()["oos"]
    bp = P.btc_prev(px["BTC"])
    jobs = [("k:" + s, d, bp, s == "BTC") for s, d in px.items()] + [("o:" + s, d, bp, False) for s, d in oos.items()]
    with Pool(4) as p:
        R = dict(p.map(sredstvo, jobs, chunksize=2))
    alti = [s for s in px if s != "BTC"]
    okna = {"12m": T("2025-12-01"), "3l": T("2023-12-01"), "5l": P.OD5, "2017": T("2017-01-01")}
    ut = lambda x: {"BTC": 1 - x, **{s: x / len(alti) for s in alti}}
    res = {}

    def zapis(ime, kv, x=.5):
        rk = {s: (pd.Series(R["k:" + s][1][2][kv][0], R["k:" + s][1][0]), pd.Series(R["k:" + s][1][2][kv][1], R["k:" + s][1][0]), None) for s in px} if False else \
             {s: tuple(pd.Series(z, R["k:" + s][0]) for z in R["k:" + s][2][kv]) for s in px}
        e = {}
        for o, od in okna.items():
            q = plosca(knjiga(rk, px, ut(x), od, DO)[0]); e[o] = [round(float(q["cagr"]), 1), round(float(q["maxdd"]), 1)]
        r = knjiga(rk, px, ut(x), okna["2017"], DO)[0]
        e["leta"] = [round(float(np.prod(1 + r[r.index.year == y].to_numpy()) - 1) * 100, 1) for y in range(2017, 2027)]
        e["posli"] = round(float(np.mean([(rk[s][1][rk[s][1].index >= P.OD5] > 1e-6).sum() / 5 for s in alti])), 1)
        res[ime] = e

    IME = lambda k, v: f"{k} V{v}" if v else f"{k} brez V"
    for k, v in VAR:
        zapis(IME(k, v), (k, v))
    for k in ("MIX", "danes"):
        for x in (60, 70, 80):
            zapis(f"{k} V90, alti {x}", (k, 90), x / 100)

    # naključne knjige
    rng = np.random.default_rng(7)
    for o, (od, do) in {"5l": (P.OD5, DO), "2019-21": (T("2019-01-01"), P.PRED), "12m": (okna["12m"], DO)}.items():
        idx = pd.date_range(od, do, freq="D")
        sy = [s for s in R if s.startswith("o:") and R[s] is not None and R[s][0][0] <= max(od, T("2020-07-01"))]
        izb = np.array([rng.choice(len(sy), 5, replace=False) for _ in range(1000)])
        def krivulje(kv, s):
            ix, r, out = R[s]; h, t = out[kv]
            return np.cumprod(1 + pd.Series(h * r - t * .003, ix).reindex(idx).fillna(0.).to_numpy())
        def knj(kv, x=.5):
            E = np.column_stack([krivulje(kv, s) for s in sy]); B = krivulje(kv, "k:BTC")
            W = np.zeros((len(sy), 1000)); W[izb.T, np.arange(1000)] = x / 5
            eq = E @ W + (1 - x) * B[:, None]
            return (eq[-1] ** (365 / len(idx)) - 1) * 100, (eq / np.maximum.accumulate(eq, axis=0) - 1).min(axis=0) * 100
        ref = knj(("MIX", 90))
        L = [(IME(*kv), kv, .5) for kv in VAR] + [(f"{k} V90, alti {x}", (k, 90), x / 100) for k in ("MIX", "danes") for x in (60, 70, 80)]
        for ime, kv, x in L:
            c, dd = knj(kv, x)
            res[ime]["nak " + o] = [round(100 * float((c > ref[0]).mean())), round(float(np.median(c)), 1), round(float(np.median(dd)), 1), round(float(np.percentile(dd, 5)), 1)]
        print("kovancev", o, len(sy))
    (ROOT / ("testing/data/agresivno_delezi.json" if os.environ.get("DELEZI") else "testing/data/agresivno.json")).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("knjiga 12m 3l 5l 2017 | posli | naključne knjige: [% nad MIX, med CAGR, med DD, 5. pct DD] 5l, 2019-21, 12m")
    for k, e in res.items():
        print(f"{k:20s}", " ".join(f"{e[o][0]:5.1f}/{e[o][1]:5.1f}" for o in okna), f"| {e['posli']:4.1f} |", e["nak 5l"], e["nak 2019-21"], e["nak 12m"])
    print("\nleta")
    for k, e in res.items():
        print(f"{k:20s}", e["leta"])


if __name__ == "__main__":
    main()
