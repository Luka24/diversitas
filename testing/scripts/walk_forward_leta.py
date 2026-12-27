"""Walk-forward po letih za predstavitev: kaj bi izbrali in kako se je izslo.

    python testing/scripts/walk_forward_leta.py
Izhod: testing/data/walk_forward_leta.json
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from hedged_motor import ROOT, ab
from walk_forward_izbira import KAND
from zadnjih5 import DO, UTEZI, Motor, T, calmar, knjiga, plosca

OUT = ROOT / "testing" / "data" / "walk_forward_leta.json"


def main() -> int:
    px = ab.cene()
    M = Motor(px)
    R = pd.DataFrame({k: knjiga(M.rokavi(s), px, UTEZI, T("2017-01-01"), DO)[0] for k, s in KAND.items()})
    out = {"sheme": {}}
    for ime, lb in (("vsa pretekla leta", None), ("zadnji 2 leti", 2), ("zadnja 3 leta", 3)):
        rows, oos = [], []
        for Y in range(2019, 2027):
            lo = T("2017-01-01") if lb is None else T(f"{Y - lb}-01-01")
            pre = R[(R.index >= lo) & (R.index < T(f"{Y}-01-01"))]
            best = max(R.columns, key=lambda k: calmar(pre[k].to_numpy()))
            yr = R[(R.index >= T(f"{Y}-01-01")) & (R.index <= min(T(f"{Y}-12-31"), DO))]
            rows.append({"leto": Y, "izbrano": best, "izbrano_donos": round(float(np.prod(1 + yr[best]) - 1) * 100, 1),
                         "danes_donos": round(float(np.prod(1 + yr["danes"]) - 1) * 100, 1)})
            oos.append(yr[best])
        o = pd.concat(oos)
        d = R.loc[R.index >= T("2019-01-01"), "danes"]
        out["sheme"][ime] = {"leta": rows, "wf": plosca(o) | {"konec": round(float(np.prod(1 + o)) * 10000)},
                             "danes": plosca(d) | {"konec": round(float(np.prod(1 + d)) * 10000)}}
        print(ime, out["sheme"][ime]["wf"]["konec"], out["sheme"][ime]["wf"]["maxdd"], "| danes", out["sheme"][ime]["danes"]["konec"], out["sheme"][ime]["danes"]["maxdd"])
        for r in rows:
            print("  ", r)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
