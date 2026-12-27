"""»Kot v kodi« (MIX+V90) proti »Danes« (samo lasten signal 5/100) na knjigi.

    python testing/scripts/koda_proti_danes.py
Izhod: testing/data/koda_proti_danes.json
"""
from __future__ import annotations

import json
from dataclasses import replace

import numpy as np

from hedged_motor import ROOT, ab
from zadnjih5 import DO, UTEZI, T, knjiga, plosca
from diversitas.config import LeanConfig  # noqa: E402
from diversitas.strategy import S_BULL, position, run_strategy, traded_fraction  # noqa: E402
from shared.warmup import trim_warmup  # noqa: E402

OUT = ROOT / "testing" / "data" / "koda_proti_danes.json"
N = {"danes": replace(LeanConfig(), alt_btc_mix=False, use_vol_sizing=False, alt_btc_hedged=False),
     "koda": replace(LeanConfig(), alt_btc_mix=True, use_vol_sizing=True),      # do 2026-12-27
     "samo MIX": replace(LeanConfig(), alt_btc_mix=True),
     "samo V90": replace(LeanConfig(), use_vol_sizing=True)}
OKNA = {"12 mes.": T("2025-12-01"), "3 leta": T("2023-12-01"), "5 let": T("2021-12-01"), "od 2017": T("2017-01-01")}
OD5 = T("2021-12-01")


def main() -> int:
    px = ab.cene()
    res = {"okna": {}, "leta": {}, "posli": {}, "izp": {}, "rokav": {}}
    for k, cfg in N.items():
        rok = {}
        for s, d in px.items():
            df = trim_warmup(run_strategy(d, btc_daily=None if s == "BTC" else px["BTC"], config=cfg).df)
            rok[s] = (position(df, cfg), traded_fraction(df, cfg), df)
        res["okna"][k] = {}
        for o, a in OKNA.items():
            r, _ = knjiga(rok, px, UTEZI, a, DO)
            p = plosca(r)
            res["okna"][k][o] = {x: round(float(p[x]), 2) for x in ("cagr", "maxdd")}
            res["okna"][k][o]["calmar"] = round(float(p["cagr"]) / abs(float(p["maxdd"])), 2)
        r, _ = knjiga(rok, px, UTEZI, T("2017-01-01"), DO)
        res["leta"][k] = {}
        for y in range(2017, 2027):
            x = r[r.index.year == y].to_numpy()
            eq = np.cumprod(1 + x)
            res["leta"][k][y] = [round(float(eq[-1] - 1) * 100, 1), round(float((eq / np.maximum.accumulate(eq) - 1).min()) * 100, 1)]
        res["posli"][k], res["izp"][k], res["rokav"][k] = {}, {}, {}
        for s, (pos, tf, df) in rok.items():
            m = pos.index >= OD5
            yrs = m.sum() / 365
            res["posli"][k][s] = round(int((tf[m] > 1e-6).sum()) / yrs, 1)
            res["izp"][k][s] = round(float(pos[m].mean()) * 100, 0)
            rr = df["close"].pct_change().fillna(0).to_numpy()[m]
            pp = pos.to_numpy()[m]
            eq = np.cumprod(1 + pp * rr - tf.to_numpy()[m] * 0.003)
            res["rokav"][k][s] = [round(float(eq[-1] ** (1 / yrs) - 1) * 100, 1),
                                  round(float((eq / np.maximum.accumulate(eq) - 1).min()) * 100, 1)]
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    for k in N:
        print(f"{k:9s}", " | ".join(f"{o}: {v['cagr']:5.1f} / {v['maxdd']:6.1f} (Cal {v['calmar']:.2f})" for o, v in res["okna"][k].items()))
    print("\nleto   " + "  ".join(f"{k:>14s}" for k in N))
    for y in range(2017, 2027):
        print(y, "  ".join(f"{res['leta'][k][y][0]:6.1f}/{res['leta'][k][y][1]:6.1f}" for k in N))
    for x in ("posli", "izp", "rokav"):
        print("\n" + x)
        for k in N:
            print(f"  {k:9s}", res[x][k])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
