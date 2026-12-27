"""Podatki za drugi del predstavitve HEDGED: alti in BTC skupaj, v evrih.

    python testing/scripts/predstavitev_hedged2.py

Razlicice: zgodnji znaki iz lastnih pogojev (H1-H4) na VSEH sestih sredstvih,
'BTC ze v trendu' (H5) na altih (na BTC ne obstaja). Knjiga zacne z 10.000 EUR.
Isti motor kot zadnjih5.py. Izhod: testing/data/predstavitev_hedged2.json
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from hedged_motor import ROOT, ab, kandidati
from zadnjih5 import DO, OD, UTEZI, Motor, T, knjiga, levels, plosca, pot_lv

OUT = ROOT / "testing" / "data" / "predstavitev_hedged2.json"
START = T("2017-01-01")


def tedensko(r: pd.Series, k=10000.0):
    eq = (1 + r).cumprod() * k
    s = eq.resample("W").last().dropna()
    return [[str(i.date()), round(float(v))] for i, v in s.items()]


def main() -> int:
    px = ab.cene()
    M = Motor(px)
    tr = M.strategija({})
    base = M.rokavi({})
    rok = {"danes": base}
    for h in ("H1", "H2", "H3", "H4"):
        rok[h] = {s: pot_lv(df, levels(df, "hedge", cand=kandidati(df)[h])) + (df,) for s, df in tr.items()}
    rok["H5"] = M.rokavi({"alt": "hedge", "cand": "H5"})
    rok["vol50"] = M.rokavi({"X": 50})
    res = {"krivulje_2017": {}, "krivulje_5let": {}, "met": {}, "leta": {}}
    for k, rk in rok.items():
        r17, iz17 = knjiga(rk, px, UTEZI, START, DO)
        r5, iz5 = knjiga(rk, px, UTEZI, OD, DO)
        res["krivulje_2017"][k] = tedensko(r17)
        res["krivulje_5let"][k] = tedensko(r5)
        res["met"][k] = {}
        for o, r, iz in (("od 2017", r17, iz17), ("zadnjih 5 let", r5, iz5)):
            p = plosca(r)
            res["met"][k][o] = {"konec": round(float(np.prod(1 + r)) * 10000), "cagr": float(p["cagr"]),
                                "maxdd": float(p["maxdd"]), "calmar": float(p["calmar"]), "izp": round(float(iz.mean()) * 100, 1)}
        res["leta"][k] = {int(y): round(float(np.prod(1 + r17[r17.index.year == y]) - 1) * 100, 1) for y in range(2017, 2027)}
    # po sredstvih od dec. 2021: rokav danes proti H5 (alti) in H3 (vsi)
    po = {}
    for s in UTEZI:
        ret = px[s]["close"].pct_change().fillna(0.0)
        po[s] = {}
        for k in ("danes", "H3", "H5"):
            pos, trd = rok[k][s][0], rok[k][s][1]
            rr = (pos * ret.reindex(pos.index).fillna(0) - trd * 0.003)
            rr = rr[(rr.index >= OD) & (rr.index <= DO)]
            if len(rr) < 200:
                continue
            p = plosca(rr)
            po[s][k] = {"cagr": float(p["cagr"]), "maxdd": float(p["maxdd"])}
    res["po_sredstvih_5let"] = po
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    for k, v in res["met"].items():
        print(f"{k:6s}", " | ".join(f"{o}: {x['konec']:>8,} EUR letno {x['cagr']:5.1f} padec {x['maxdd']:6.1f} Calmar {x['calmar']:4.2f}" for o, x in v.items()))
    print({k: res["leta"][k] for k in ("danes", "H3", "H5")})
    print(json.dumps(po))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
