"""Končni kandidati za config.py, s produkcijskima position() in traded_fraction().
Izhod: testing/data/koncna_primerjava.json"""
import json
from dataclasses import replace

import numpy as np

import iskanje_vstopov as I
import preverba_zgodnji_vstop as P
from diversitas.config import LeanConfig
from diversitas.strategy import position, run_strategy, traded_fraction
from hedged_motor import ROOT, ab
from shared.warmup import trim_warmup
from zadnjih5 import DO, UTEZI, T, knjiga, plosca

L = replace(LeanConfig(), alt_btc_mix=True, use_vol_sizing=True)      # MIX+V90, do 2026-12-27 privzeto
A = dict(alt_btc_mix=False, alt_btc_hedged=True, hedged_pct=50.0, hedged_max_days=40, hedged_stop_pct=0.0)
C = {"zdaj v kodi (MIX+V90)": L,
     "danes": P.B,
     "danes + V90": replace(P.B, use_vol_sizing=True),
     "A 50": replace(P.B, **A),
     "A 50 + V90": replace(L, **A)}
px = ab.cene(); btc = px["BTC"]; oos = I.cene()["oos"]
OK = {"12 mes.": T("2025-12-01"), "3 leta": T("2023-12-01"), "5 let": P.OD5, "od 2017": T("2017-01-01")}
res, M = {}, {}
print("V90 v kodi:", L.use_vol_sizing, L.target_vol_pct, "MIX:", L.alt_btc_mix)
for k, c in C.items():
    def rok(d, je_btc=False):
        df = trim_warmup(run_strategy(d, btc_daily=None if je_btc else btc, config=c).df)
        return position(df, c), traded_fraction(df, c).fillna(0.0), df
    rk = {s: rok(d, s == "BTC") for s, d in px.items()}
    x = {}
    for o, od in OK.items():
        p = plosca(knjiga(rk, px, UTEZI, od, DO)[0]); x[o] = [round(float(p["cagr"]), 1), round(float(p["maxdd"]), 1)]
    r = knjiga(rk, px, UTEZI, T("2017-01-01"), DO)[0]
    leta = [round(float(np.prod(1 + r[r.index.year == y].to_numpy()) - 1) * 100, 1) for y in range(2017, 2027)]
    pos = round(float(np.mean([(t[t.index >= P.OD5] > 1e-6).sum() / 5 for s, (_, t, _) in rk.items() if s != "BTC"])), 1)
    res[k] = {"okna": x, "leta": leta, "posli_alt_leto": pos}
    for s, d in oos.items():
        try:
            p_, t_, df = rok(d)
        except ValueError:
            continue
        for o, (od, do) in {"5 let": (P.OD5, DO), "pred 2021-12": (df.index[0], P.PRED)}.items():
            m = P.met(df, p_, t_, od, do)
            if m: M[k, o, s] = m
for k in C:
    for ref in ("danes", "zdaj v kodi (MIX+V90)"):
        for o in ("5 let", "pred 2021-12"):
            z = np.array([(M[q][0] - M[ref, o, q[2]][0], q and M[q][1] - M[ref, o, q[2]][1]) for q in M if q[0] == k and q[1] == o])
            res[k][f"proti {ref}, {o}"] = [round(100 * (z[:, 0] > 0).mean()), round(float(np.median(z[:, 0])), 1), round(float(np.median(z[:, 1])), 1), len(z)]
(ROOT / "testing/data/koncna_primerjava.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
for k, v in res.items():
    print("\n" + k); [print("   ", a, b) for a, b in v.items()]
