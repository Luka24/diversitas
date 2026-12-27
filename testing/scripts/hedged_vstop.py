"""Korak 3 in 4 nacrta hedged_vstop: tretje stanje HEDGED na knjigi in po sredstvih.

    python testing/scripts/hedged_vstop.py

Primarno: HEDGED samo na altih (ETH, SOL, BNB, LINK, HYPE), BTC ostane danasnji.
Sekundarno: HEDGED na vseh sestih.

Vsaka razlicica se primerja z:
  - H0, danasnjo strategijo,
  - kontrolo z enako izpostavljenostjo: H0 z dvignjenim dnom, tako da je povprecna
    izpostavljenost vsakega rokava enaka kot pri razlicici.

Merila za sprejem so v testing/nacrt_hedged_vstop.md, del 5.

Izhod: testing/data/hedged_vstop.json
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from faze_ciklov import datiraj
from hedged_motor import (FLOOR, HOLDOUT, ROOT, SREDSTVA, SVEZE, UTEZI, VAL, ab,
                          kandidati, metrike, nalozi, neto, pot, sortino)

OUT = ROOT / "testing" / "data" / "hedged_vstop.json"
ALTI = [s for s in SREDSTVA if s != "BTC"]
VARIANTE = ["H1", "H2", "H3", "H4"]


def kontrola_enaka_izp(df, ciljna):
    """H0 z dnom f, da je povprecna izpostavljenost enaka ciljni."""
    lo, hi = FLOOR, 1.0
    for _ in range(40):
        f = (lo + hi) / 2
        p, _ = pot(df, None, floor=f)
        if p.mean() < ciljna:
            lo = f
        else:
            hi = f
    p, t = pot(df, None, floor=(lo + hi) / 2)
    return p, t, (lo + hi) / 2


def knjiga(rokavi, px, idx, fee):
    old = ab.FEE
    ab.FEE = fee
    try:
        r, izp = ab.knjiga(rokavi, px, UTEZI, idx)
    finally:
        ab.FEE = old
    return r, izp


def okna(idx):
    return {"celo": idx, "trening": idx[idx < VAL], "validacija": idx[(idx >= VAL) & (idx < HOLDOUT)],
            "holdout": idx[idx >= HOLDOUT], "svez": idx[idx >= SVEZE]}


def main() -> int:
    px, tr = nalozi()
    idx = tr["BTC"].index
    idx = idx[idx >= tr["ETH"].index[0]]
    K = {s: kandidati(df) for s, df in tr.items()}
    base = {s: pot(df, None) + (df,) for s, df in tr.items()}
    faze = [(o, d, v) for o, d, v in datiraj(tr["BTC"]["close"]) if d >= idx[0] and o <= idx[-1]]
    res = {"okno": [str(idx[0].date()), str(idx[-1].date())], "faze": [[str(o.date()), str(d.date()), v] for o, d, v in faze]}

    def rokavi_za(var, h, kje):
        out, kon = {}, {}
        for s, df in tr.items():
            if var == "H0" or s not in kje:
                out[s] = base[s]
                kon[s] = base[s]
                continue
            p, t = pot(df, K[s][var], h=h)
            out[s] = (p, t, df)
            pk, tk, _ = kontrola_enaka_izp(df, float(p.mean()))
            kon[s] = (pk, tk, df)
        return out, kon

    r0 = {fee: knjiga(base, px, idx, fee)[0] for fee in (0.1, 0.3, 0.5)}
    res["H0"] = {o: metrike(r0[0.3].loc[ii]) for o, ii in okna(idx).items()}
    print("H0 knjiga", res["H0"]["celo"])

    for kje_ime, kje in (("alti", ALTI), ("vsi", SREDSTVA)):
        for var in VARIANTE:
            for h in ((0.33, 0.5, 0.67) if kje_ime == "alti" else (0.5,)):
                ime = f"{kje_ime}_{var}_{int(h * 100)}"
                rok, kon = rokavi_za(var, h, kje)
                o = {}
                for fee in (0.1, 0.3, 0.5):
                    rv, izv = knjiga(rok, px, idx, fee)
                    rk, _ = knjiga(kon, px, idx, fee)
                    if fee == 0.3:
                        o["okna"] = {}
                        for on, ii in okna(idx).items():
                            mv, m0, mk = metrike(rv.loc[ii]), metrike(r0[0.3].loc[ii]), metrike(rk.loc[ii])
                            o["okna"][on] = {"var": mv, "d_H0": round(mv["sortino"] - m0["sortino"], 3),
                                             "d_kontrola": round(mv["sortino"] - mk["sortino"], 3),
                                             "izpost": round(float(izv.loc[ii].mean()) * 100, 1)}
                        d, lo, hi = ab.ci(rv, r0[0.3])
                        dk, lok, hik = ab.ci(rv, rk)
                        o["ci90_H0"] = [round(d, 3), round(lo, 3), round(hi, 3)]
                        o["ci90_kontrola"] = [round(dk, 3), round(lok, 3), round(hik, 3)]
                        # po letih in brez najboljsega leta
                        leta = sorted(set(idx.year))
                        dl = {int(y): round(sortino(rv[idx.year == y].to_numpy()) - sortino(r0[0.3][idx.year == y].to_numpy()), 3) for y in leta}
                        naj = max(dl, key=dl.get)
                        m = idx.year != naj
                        o["po_letih"] = dl
                        o["brez_najboljsega"] = {"leto": naj, "d": round(sortino(rv[m].to_numpy()) - sortino(r0[0.3][m].to_numpy()), 3)}
                        # faze: zlozen donos
                        zm_r, zm_p = 0, 0
                        fz = []
                        for (od, do, vrsta) in faze:
                            mm = (idx >= od) & (idx <= do)
                            a = float(np.prod(1 + rv[mm]) - 1)
                            b = float(np.prod(1 + r0[0.3][mm]) - 1)
                            fz.append([vrsta, round(a * 100, 1), round(b * 100, 1)])
                            if a > b:
                                if vrsta.startswith("rast"):
                                    zm_r += 1
                                else:
                                    zm_p += 1
                        o["faze"] = fz
                        o["faze_zmage"] = {"rast": zm_r, "rast_n": sum(1 for f in faze if f[2].startswith("rast")),
                                           "pad": zm_p, "pad_n": sum(1 for f in faze if not f[2].startswith("rast"))}
                        # posamezno (alti, celo okno sredstva)
                        pos = {}
                        for s in kje:
                            df = tr[s]
                            a = metrike(neto(df, *rok[s][:2]), *rok[s][:2])
                            b = metrike(neto(df, *base[s][:2]), *base[s][:2])
                            c = metrike(neto(df, *kon[s][:2]), *kon[s][:2])
                            pos[s] = {"var": a, "H0": b, "kontrola": c}
                        o["posamezno"] = pos
                    else:
                        o[f"d_sortino_fee_{fee}"] = round(metrike(rv)["sortino"] - metrike(r0[fee])["sortino"], 3)
                res[ime] = o
                w = o["okna"]
                print(f"{ime:14s} celo S {w['celo']['var']['sortino']:.2f} dH0 {w['celo']['d_H0']:+.3f} "
                      f"dKon {w['celo']['d_kontrola']:+.3f} IZ {o['ci90_H0'][1]:+.2f},{o['ci90_H0'][2]:+.2f} | "
                      f"val {w['validacija']['d_H0']:+.3f} hold {w['holdout']['d_H0']:+.3f} svez {w['svez']['d_H0']:+.3f} | "
                      f"DD {w['celo']['var']['maxdd']} vs {res['H0']['celo']['maxdd']} | izp {w['celo']['izpost']} | "
                      f"fee.5 {o['d_sortino_fee_0.5']:+.3f} | brez {o['brez_najboljsega']} | faze {o['faze_zmage']}")
    OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False, default=float), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
