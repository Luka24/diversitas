"""Danes proti »BTC že v trendu« 25 % in 50 % (do 40 dni, -10 %), produkcijska koda.

    python testing/scripts/btc_v_trendu_primerjava.py
Izhod: testing/data/btc_v_trendu_primerjava.json
"""
from __future__ import annotations

import json
from dataclasses import replace

import numpy as np
import pandas as pd

from hedged_motor import ROOT, ab
from zadnjih5 import DO, UTEZI, T, knjiga, plosca
from diversitas.config import LeanConfig  # noqa: E402
from diversitas.strategy import position, run_strategy, traded_fraction  # noqa: E402
from shared.warmup import trim_warmup  # noqa: E402

OUT = ROOT / "testing" / "data" / "btc_v_trendu_primerjava.json"
B = replace(LeanConfig(), alt_btc_mix=False, use_vol_sizing=False, alt_btc_hedged=False)
N = {"danes": B,
     "25 %": replace(B, alt_btc_hedged=True, hedged_pct=25.0, hedged_max_days=40, hedged_stop_pct=10.0),
     "50 %": replace(B, alt_btc_hedged=True, hedged_pct=50.0, hedged_max_days=40, hedged_stop_pct=10.0),
     "staro 50 %": replace(B, alt_btc_hedged=True, hedged_pct=50.0),
     "25 % brez izgube": replace(B, alt_btc_hedged=True, hedged_pct=25.0, hedged_max_days=40, hedged_stop_pct=0.0),
     "50 % brez izgube": replace(B, alt_btc_hedged=True, hedged_pct=50.0, hedged_max_days=40, hedged_stop_pct=0.0)}
OKNA = {"12 mes.": T("2025-12-01"), "3 leta": T("2023-12-01"), "5 let": T("2021-12-01"), "od 2017": T("2017-01-01")}


def main() -> int:
    px = ab.cene()
    res = {"okna": {}, "leta": {}, "posli_leta": {}, "posli_na_leto": {}}
    for k, cfg in N.items():
        rok = {}
        for s, d in px.items():
            df = trim_warmup(run_strategy(d, btc_daily=None if s == "BTC" else px["BTC"], config=cfg).df)
            rok[s] = (position(df, cfg), traded_fraction(df, cfg), df)
        res["okna"][k] = {}
        for o, a in OKNA.items():
            r, _ = knjiga(rok, px, UTEZI, a, DO)
            p = plosca(r)
            res["okna"][k][o] = {"cagr": float(p["cagr"]), "maxdd": float(p["maxdd"])}
        r, _ = knjiga(rok, px, UTEZI, T("2017-01-01"), DO)
        res["leta"][k] = {}
        for y in range(2017, 2027):
            x = r[r.index.year == y].to_numpy()
            eq = np.cumprod(1 + x)
            res["leta"][k][y] = {"donos": round(float(eq[-1] - 1) * 100, 1),
                                 "maxdd": round(float((eq / np.maximum.accumulate(eq) - 1).min()) * 100, 1)}
        res["posli_leta"][k] = {y: int(sum(int((v[1][v[1].index.year == y] > 1e-6).sum()) for v in rok.values()))
                                for y in range(2017, 2027)}
        res["posli_na_leto"][k] = {s: round(int((v[1][v[1].index >= T("2021-12-01")] > 1e-6).sum()) / 5.0, 1)
                                   for s, v in rok.items()}
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    for k in N:
        print(f"{k:18s}", " | ".join(f"{o}: {v['cagr']:5.1f} / {v['maxdd']:6.1f}" for o, v in res["okna"][k].items()))
    print("\nleto  " + "  ".join(f"{k:>18s}" for k in N))
    for y in range(2017, 2027):
        print(y, "  ".join(f"{res['leta'][k][y]['donos']:7.1f}/{res['leta'][k][y]['maxdd']:6.1f} p{res['posli_leta'][k][y]:3d}" for k in N))
    print("posli na leto (5 let):", {k: v for k, v in res["posli_na_leto"].items()})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
