"""Walk-forward izbire: ali se iz preteklosti da 'nauciti', katera razlicica bo boljsa.

    python testing/scripts/walk_forward_izbira.py

Kandidati so razlicice brez prostih parametrov, ki jih je projekt preizkusil.
Vsako leto (od 2019) izberem najboljso po preteklih podatkih in jo uporabim
naslednje leto. Tri sheme: rastoce okno (od 2017), drsece 2 in 3 leta. Dve
merili izbire: Calmar in Sortino. Primerjava s fiksno danes in fiksno vol 50 %.
Izhod: testing/data/walk_forward_izbira.json
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from hedged_motor import ROOT, ab, sortino
from zadnjih5 import DO, UTEZI, Motor, T, calmar, knjiga, plosca

OUT = ROOT / "testing" / "data" / "walk_forward_izbira.json"
KAND = {"danes": {}, "H1": {"alt": "hedge", "cand": "H1"}, "H2": {"alt": "hedge", "cand": "H2"},
        "H3": {"alt": "hedge", "cand": "H3"}, "H4": {"alt": "hedge", "cand": "H4"},
        "H5": {"alt": "hedge", "cand": "H5"}, "H5v": {"alt": "hedge", "cand": "H5v"},
        "MIX": {"alt": "mix"}, "MIX+V90": {"alt": "mix", "X": 90},
        "vol40": {"X": 40}, "vol50": {"X": 50}, "vol60": {"X": 60}, "vol70": {"X": 70}, "vol90": {"X": 90},
        "dno0": {"floor": 0.0}}


def main() -> int:
    px = ab.cene()
    M = Motor(px)
    S = {}
    for k, spec in KAND.items():
        r, _ = knjiga(M.rokavi(spec), px, UTEZI, T("2017-01-01"), DO)
        S[k] = r
    R = pd.DataFrame(S)
    leta = list(range(2019, 2027))
    res = {"sheme": {}, "obstojnost_ranga": {}}
    for mer, f in (("calmar", calmar), ("sortino", lambda x: sortino(x))):
        for shema, lb in (("rastoce", None), ("drsece 2 leti", 2), ("drsece 3 leta", 3)):
            izbire, oos = {}, []
            for Y in leta:
                lo = T("2017-01-01") if lb is None else T(f"{Y - lb}-01-01")
                pre = R[(R.index >= lo) & (R.index < T(f"{Y}-01-01"))]
                sc = {k: f(pre[k].to_numpy()) for k in R.columns}
                best = max(sc, key=sc.get)
                izbire[Y] = best
                oos.append(R.loc[(R.index >= T(f"{Y}-01-01")) & (R.index <= min(T(f"{Y}-12-31"), DO)), best])
            o = pd.concat(oos)
            res["sheme"][f"{mer} · {shema}"] = {"izbire": izbire, "oos": plosca(o)}
    ref = R[R.index >= T("2019-01-01")]
    res["fiksno"] = {k: plosca(ref[k]) for k in ("danes", "vol50", "H5", "MIX+V90")}
    # obstojnost: rang v letu Y-1 proti rangu v letu Y (Spearman, po Calmarju letnega okna)
    rho = []
    for Y in range(2018, 2027):
        a = R[R.index.year == Y - 1].apply(lambda c: calmar(c.to_numpy()))
        b = R[R.index.year == Y].apply(lambda c: calmar(c.to_numpy()))
        rho.append(round(float(a.rank().corr(b.rank())), 2))
    res["obstojnost_ranga"] = dict(zip(range(2018, 2027), rho))
    # zmagovalec vsakega leta (za pregled)
    res["zmagovalec_leta"] = {Y: R[R.index.year == Y].apply(lambda c: calmar(c.to_numpy())).idxmax() for Y in range(2017, 2027)}
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    print("FIKSNO od 2019:")
    for k, v in res["fiksno"].items():
        print(f"  {k:10s} letno {v['cagr']:5.1f} padec {v['maxdd']:6.1f} Calmar {v['calmar']:5.2f} Sortino {v['sortino']:5.2f}")
    print("WALK-FORWARD od 2019 (izbira vsako leto iz preteklosti):")
    for k, v in res["sheme"].items():
        o = v["oos"]
        print(f"  {k:26s} letno {o['cagr']:5.1f} padec {o['maxdd']:6.1f} Calmar {o['calmar']:5.2f} Sortino {o['sortino']:5.2f} | {list(v['izbire'].values())}")
    print("Spearman rang leto prej -> leto potem:", res["obstojnost_ranga"], "povprecje", round(float(np.mean(rho)), 2))
    print("zmagovalec leta:", res["zmagovalec_leta"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
