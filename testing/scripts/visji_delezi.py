"""»BTC že v trendu«, 40 dni, + V90 pri deležih 50-100 %, produkcijske funkcije.
Izhod: testing/data/visji_delezi.json"""
import json
from dataclasses import replace
from multiprocessing import Pool

import numpy as np

import iskanje_vstopov as I
import preverba_zgodnji_vstop as P
from diversitas.config import LeanConfig
from diversitas.strategy import position, run_strategy, traded_fraction
from hedged_motor import ROOT, ab
from shared.warmup import trim_warmup
from zadnjih5 import DO, UTEZI, T, knjiga, plosca

L = replace(LeanConfig(), alt_btc_mix=True, use_vol_sizing=True)      # MIX+V90, do 2026-12-27 privzeto
C = {"MIX+V90": L, "danes+V90": replace(P.B, use_vol_sizing=True)}
for s in (50, 60, 70, 80, 90, 100):
    C[f"A {s}+V90"] = replace(L, alt_btc_mix=False, alt_btc_hedged=True, hedged_pct=float(s), hedged_max_days=40, hedged_stop_pct=0.0)
OK = {"12m": T("2025-12-01"), "3l": T("2023-12-01"), "5l": P.OD5, "2017": T("2017-01-01")}


def ena(k):
    c, px, oos = C[k], ab.cene(), I.cene()["oos"]
    def rok(d, b=False):
        df = trim_warmup(run_strategy(d, btc_daily=None if b else px["BTC"], config=c).df)
        return position(df, c), traded_fraction(df, c).fillna(0.0), df
    rk = {s: rok(d, s == "BTC") for s, d in px.items()}
    ok = {}
    for o, od in OK.items():
        p = plosca(knjiga(rk, px, UTEZI, od, DO)[0]); ok[o] = [round(float(p["cagr"]), 1), round(float(p["maxdd"]), 1)]
    r = knjiga(rk, px, UTEZI, T("2017-01-01"), DO)[0]
    leta = [round(float(np.prod(1 + r[r.index.year == y].to_numpy()) - 1) * 100, 1) for y in range(2017, 2027)]
    M = {}
    for s, d in oos.items():
        try:
            p_, t_, df = rok(d)
        except ValueError:
            continue
        for o, (a, b) in {"5l": (P.OD5, DO), "pred": (df.index[0], P.PRED), "12m": (T("2025-12-01"), DO)}.items():
            m = P.met(df, p_, t_, a, b)
            if m: M[o, s] = m
    return k, ok, leta, M


if __name__ == "__main__":
    with Pool(4) as pool:
        R = {k: (ok, l, M) for k, ok, l, M in pool.imap_unordered(ena, C)}
    out = {}
    for k in C:
        ok, l, M = R[k]; out[k] = {"okna": ok, "leta": l}
        print(f"\n{k:11s}", ok, "\n   leta", l)
        for ref in ("danes+V90", "MIX+V90", "A 50+V90"):
            for o in ("5l", "pred", "12m"):
                q = [x for x in M if x[0] == o and x in R[ref][2]]
                z = np.array([(M[x][0] - R[ref][2][x][0], M[x][1] - R[ref][2][x][1]) for x in q])
                out[k][f"{ref} {o}"] = [round(100 * (z[:, 0] > 0).mean()), round(float(np.median(z[:, 0])), 1), round(float(np.median(z[:, 1])), 1), len(z)]
            print("   proti", ref, {o: out[k][f"{ref} {o}"] for o in ("5l", "pred", "12m")})
    (ROOT / "testing/data/visji_delezi.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
