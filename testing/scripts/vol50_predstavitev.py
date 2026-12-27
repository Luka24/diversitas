"""Ciljanje volatilnosti 50 % (pas 20) proti danes, produkcijska koda: tri okna,
krivulje vrednosti in posli po kovancih. Izhod: testing/data/vol50_predstavitev.json"""
from __future__ import annotations

import json
from dataclasses import replace

import numpy as np
import pandas as pd

from hedged_motor import ROOT, ab
from zadnjih5 import DO, OD, POL, UTEZI, T, knjiga, plosca
from diversitas.config import LeanConfig  # noqa: E402
from diversitas.strategy import position, run_strategy, traded_fraction  # noqa: E402
from shared.warmup import trim_warmup  # noqa: E402

OUT = ROOT / "testing" / "data" / "vol50_predstavitev.json"
B = dict(alt_btc_mix=False, alt_btc_hedged=False)
N = {"danes": B | dict(use_vol_sizing=False), "vol50": B | dict(use_vol_sizing=True, target_vol_pct=50.0, vol_band_pct=20.0)}
OKNA = {"od 2017": T("2017-01-01"), "zadnjih 5 let": OD, "zadnji 2,5 leti": POL}


def main() -> int:
    px = ab.cene()
    res = {"okna": {}, "krivulje": {}, "posli": {}}
    for k, kw in N.items():
        cfg = replace(LeanConfig(), **kw)
        rok = {}
        for s, d in px.items():
            df = trim_warmup(run_strategy(d, btc_daily=None if s == "BTC" else px["BTC"], config=cfg).df)
            rok[s] = (position(df, cfg), traded_fraction(df, cfg), df)
        res["okna"][k], res["krivulje"][k] = {}, {}
        for o, a in OKNA.items():
            r, _ = knjiga(rok, px, UTEZI, a, DO)
            p = plosca(r)
            res["okna"][k][o] = {"konec": round(float(np.prod(1 + r)) * 10000), "cagr": float(p["cagr"]), "maxdd": float(p["maxdd"])}
            eq = ((1 + r).cumprod() * 10000).resample("W").last()
            res["krivulje"][k][o] = [[str(i.date()), round(float(v))] for i, v in eq.items()]
        res["posli"][k] = {}
        for s, (pos, trd, df) in rok.items():
            res["posli"][k][s] = {}
            for o, a in OKNA.items():
                t = trd[(trd.index >= a) & (trd.index <= DO)]
                res["posli"][k][s][o] = round(int((t > 1e-6).sum()) / (len(t) / 365.0), 1)
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    for k in N:
        print(k, {o: (v["konec"], v["cagr"], v["maxdd"]) for o, v in res["okna"][k].items()})
    for o in OKNA:
        print(o, {s: (res["posli"]["danes"][s][o], res["posli"]["vol50"][s][o]) for s in UTEZI})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
