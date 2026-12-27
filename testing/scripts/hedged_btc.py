"""HEDGED (50 %) tudi na BTC: H1-H4 iz lastnih pogojev BTC.

    python testing/scripts/hedged_btc.py

H5 na BTC nima smisla (BTC ne more slediti samemu sebi). Alti ostanejo kot
danes. Isti motor in okna kot zadnjih5.py. Kontrola: BTC z dvignjenim dnom,
tako da je v povprecju enako v trgu kot razlicica.
Izhod: testing/data/hedged_btc.json
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from hedged_motor import ROOT, S_BULL, ab, kandidati
from zadnjih5 import DO, OD, POL, UTEZI, Motor, T, knjiga, levels, plosca, pot_lv

OUT = ROOT / "testing" / "data" / "hedged_btc.json"
OKNA = {"od 2017": (T("2017-01-01"), DO), "zadnjih 5 let": (OD, DO), "1. pol. (2021-24)": (OD, POL - pd.Timedelta(days=1)),
        "zadnji 2,5 leti": (POL, DO)}


def main() -> int:
    px = ab.cene()
    M = Motor(px)
    base = M.rokavi({})
    df = M.strategija({})["BTC"]
    kk = kandidati(df)
    r_btc = df["close"].pct_change().fillna(0.0)
    res = {"knjiga": {}, "btc_rokav": {}, "epizode": {}}

    def zapisi(ime, rok_btc):
        rok = dict(base)
        rok["BTC"] = rok_btc + (df,)
        res["knjiga"][ime] = {}
        res["btc_rokav"][ime] = {}
        for o, (a, b) in OKNA.items():
            r, iz = knjiga(rok, px, UTEZI, a, b)
            res["knjiga"][ime][o] = plosca(r) | {"izp": round(float(iz.mean()) * 100, 1)}
            pos, trd = rok_btc
            rr = (pos * r_btc - trd * 0.003)
            rr = rr[(rr.index >= a) & (rr.index <= b)]
            res["btc_rokav"][ime][o] = plosca(rr) | {"izp": round(float(pos[(pos.index >= a) & (pos.index <= b)].mean()) * 100, 1)}

    zapisi("danes", pot_lv(df, levels(df, "own")))
    izp0 = float(base["BTC"][0][base["BTC"][0].index >= T("2017-01-01")].mean())
    for h in ("H1", "H2", "H3", "H4"):
        p = pot_lv(df, levels(df, "hedge", cand=kk[h]))
        zapisi(h, p)
        # kontrola: dvignjeno dno do enake izpostavljenosti (od 2017)
        izp = float(p[0][p[0].index >= T("2017-01-01")].mean())
        bull = (df["prev_signal_state"] == S_BULL)
        share_bear = 1 - float(bull[bull.index >= T("2017-01-01")].mean())
        fl = 0.05 + (izp - izp0) / share_bear
        zapisi(f"{h} kontrola (dno {fl * 100:.0f} %)", pot_lv(df, levels(df, "own", floor=fl), floor=fl))
        # epizode: koliko preide v BULL
        m = kk[h]
        sig = df["signal_state"].to_numpy()
        ep = ok = 0
        i = 0
        while i < len(m):
            if m[i]:
                j = i
                while j + 1 < len(m) and m[j + 1]:
                    j += 1
                ep += 1
                ok += int(j + 1 < len(m) and sig[j + 1] == S_BULL)
                i = j + 1
            else:
                i += 1
        res["epizode"][h] = {"epizod": ep, "preide": ok, "delez": round(ok / ep * 100)}
        leta = {}
        for y in range(2017, 2027):
            rok = dict(base); rok["BTC"] = p + (df,)
            a, b = T(f"{y}-01-01"), min(T(f"{y}-12-31"), DO)
            r1, _ = knjiga(rok, px, UTEZI, a, b)
            r0, _ = knjiga(base, px, UTEZI, a, b)
            leta[y] = round((np.prod(1 + r1) - np.prod(1 + r0)) * 100, 1)
        res.setdefault("leta_razlika", {})[h] = leta
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    for tip in ("knjiga", "btc_rokav"):
        print(f"\n== {tip}: letno / padec / Calmar / izp")
        for ime, v in res[tip].items():
            print(f"{ime:26s}", " | ".join(f"{o}: {x['cagr']:5.1f} {x['maxdd']:6.1f} {x['calmar']:5.2f} {x['izp']:4.1f}" for o, x in v.items()))
    print("\nepizode", res["epizode"])
    print("razlika donosa knjige po letih", res["leta_razlika"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
