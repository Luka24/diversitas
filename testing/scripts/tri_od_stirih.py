"""»3 od 4 pogojev« (H3) kot zgodnji delni vstop 50 %: dokler znak traja ali največ 40 dni.

Isto kot slajd »po letih« za »BTC že v trendu«: knjiga po letih in okna, plus
43 drugih kovancev. Znak ob zaključku dneva t velja od t+1. Velja na vseh
sredstvih, tudi na BTC.

    python testing/scripts/tri_od_stirih.py
Izhod: testing/data/tri_od_stirih.json
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from hedged_motor import CFG, FLOOR, ROOT, ab, kandidati
from zadnjih5 import DO, UTEZI, T, knjiga, plosca
import iskanje_vstopov as I
from diversitas.strategy import S_BULL, run_strategy  # noqa: E402
from shared.warmup import trim_warmup  # noqa: E402

OUT = ROOT / "testing" / "data" / "tri_od_stirih.json"
OKNA = {"12 mes.": T("2025-12-01"), "3 leta": T("2023-12-01"), "5 let": T("2021-12-01"), "od 2017": T("2017-01-01")}
VAR = ["danes", "dokler znak", "do 40 dni", "do 40 dni brez izgube"]


def pot_cilj(df, cilj):
    """Pozicija in posli za dano ciljno stopnjo (kot hedged_motor.pot)."""
    r = df["close"].pct_change()
    if "prev_close" in df.columns and pd.notna(df["prev_close"].iloc[0]):
        r.iloc[0] = df["close"].iloc[0] / df["prev_close"].iloc[0] - 1.0
    ret = r.fillna(0.0).to_numpy(float)
    n = len(df)
    held, traded = np.empty(n), np.zeros(n)
    va, vc, lev = cilj[0], 1.0 - cilj[0], cilj[0]
    for i in range(n):
        if cilj[i] != lev:
            tot = va + vc
            t = cilj[i] * tot
            traded[i] = abs(t - va) / tot
            va, vc, lev = t, tot - t, cilj[i]
        held[i] = va / (va + vc)
        va *= 1.0 + ret[i]
    return pd.Series(held, index=df.index), pd.Series(traded, index=df.index)


def ravni(df):
    bull = (df["prev_signal_state"] == S_BULL).to_numpy()
    h3 = kandidati(df)["H3"]
    act = np.r_[False, h3[:-1]]
    close = df["close"].to_numpy(float)
    part = {"danes": np.zeros(len(df), bool),
            "dokler znak": act & ~bull,
            "do 40 dni": I.lepljiva(act, bull, close, 40, stop=-0.10),
            "do 40 dni brez izgube": I.lepljiva(act, bull, close, 40, stop=-1.0)}
    return {k: np.where(bull, 1.0, np.where(p, 0.5, FLOOR)) for k, p in part.items()}


def rokav_metrike(df, pos, trd, od, do):
    r = df["close"].pct_change().fillna(0.0)
    net = (pos * r - trd * 0.003)[(df.index >= od) & (df.index <= do)].to_numpy()
    if len(net) < 120:
        return None
    eq = np.cumprod(1 + net)
    cagr = eq[-1] ** (365 / len(net)) - 1
    dd = (eq / np.maximum.accumulate(eq) - 1).min()
    return cagr, dd, cagr / abs(dd) if dd < 0 else np.nan


def main() -> int:
    px = ab.cene()
    rok = {k: {} for k in VAR}
    for s, d in px.items():
        df = trim_warmup(run_strategy(d, config=CFG).df)
        for k, lv in ravni(df).items():
            p, t = pot_cilj(df, lv)
            rok[k][s] = (p, t, df)
    res = {"okna": {}, "leta": {}, "posli_leta": {}, "drugi": {}}
    for k in VAR:
        res["okna"][k] = {}
        for o, a in OKNA.items():
            r, _ = knjiga(rok[k], px, UTEZI, a, DO)
            p = plosca(r)
            res["okna"][k][o] = {"cagr": round(float(p["cagr"]), 2), "maxdd": round(float(p["maxdd"]), 2)}
        r, _ = knjiga(rok[k], px, UTEZI, T("2017-01-01"), DO)
        res["leta"][k], res["posli_leta"][k] = {}, {}
        for y in range(2017, 2027):
            x = r[r.index.year == y].to_numpy()
            eq = np.cumprod(1 + x)
            res["leta"][k][y] = {"donos": round(float(eq[-1] - 1) * 100, 1),
                                 "maxdd": round(float((eq / np.maximum.accumulate(eq) - 1).min()) * 100, 1)}
            res["posli_leta"][k][y] = int(sum(int((v[1][v[1].index.year == y] > 1e-6).sum()) for v in rok[k].values()))
    # 43 drugih kovancev
    oos = I.cene()["oos"]
    cnt = {k: {"5 let": [0, 0, 0], "12 mes.": [0, 0, 0]} for k in VAR[1:]}
    for s, d in oos.items():
        try:
            df = trim_warmup(run_strategy(d, config=CFG).df)
        except Exception:  # noqa: BLE001
            continue
        if df.index[0] > T("2021-12-01"):
            continue
        lv = ravni(df)
        pt = {k: pot_cilj(df, v) for k, v in lv.items()}
        for o, od in (("5 let", T("2021-12-01")), ("12 mes.", T("2025-12-01"))):
            m0 = rokav_metrike(df, *pt["danes"], od, DO)
            for k in VAR[1:]:
                m1 = rokav_metrike(df, *pt[k], od, DO)
                if m0 is None or m1 is None:
                    continue
                cnt[k][o][0] += m1[0] > m0[0]
                cnt[k][o][1] += (m1[2] > m0[2]) if np.isfinite(m0[2]) and np.isfinite(m1[2]) else 0
                cnt[k][o][2] += 1
    res["drugi"] = {k: {o: {"cagr_boljsi": round(100 * v[0] / v[2]), "calmar_boljsi": round(100 * v[1] / v[2]), "n": v[2]}
                        for o, v in d.items()} for k, d in cnt.items()}
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    for k in VAR:
        print(f"{k:22s}", " | ".join(f"{o}: {v['cagr']:5.1f} / {v['maxdd']:6.1f}" for o, v in res["okna"][k].items()))
    print("\nleto  " + "  ".join(f"{k:>22s}" for k in VAR))
    for y in range(2017, 2027):
        print(y, "  ".join(f"{res['leta'][k][y]['donos']:7.1f}/{res['leta'][k][y]['maxdd']:6.1f} p{res['posli_leta'][k][y]:3d}" for k in VAR))
    print("\ndrugi kovanci:", json.dumps(res["drugi"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
