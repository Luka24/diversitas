"""Dodatne ideje po pregledu testa HEDGED.

    python testing/scripts/hedged_ideje.py

H5  alt na 50 %, ko je BTC v BULL, alt pa se v BEAR. BTC kot vodja cikla,
    delno. Polna razlicica (lasten ALI BTC, 100 %) je bila v
    alti_po_btc_signalu.py samo obcutljivost.
H6  H3 (3 od 4 pogojev) IN BTC v BULL: potrditev, ki naj odreze lazne zacetke.

Plus diagnostika financiranja (funding) terminskih pogodb na Binance: ali
negativno financiranje, ko je strategija zunaj, napove vecji donos v naslednjih
20 dneh (zgosceni kratki prodajalci). Samo diagnostika, brez pravila.

Izhod: testing/data/hedged_ideje.json
"""
from __future__ import annotations

import json
import time
import urllib.request

import numpy as np
import pandas as pd

from hedged_motor import (HOLDOUT, ROOT, S_BULL, SVEZE, UTEZI, VAL, ab, kandidati,
                          metrike, nalozi, neto, pot, sortino)
from hedged_vstop import kontrola_enaka_izp

OUT = ROOT / "testing" / "data" / "hedged_ideje.json"
FD = ROOT / "testing" / "data" / "funding"
ALTI = [s for s in UTEZI if s != "BTC"]


def oceni(ime, rok, kon, px, idx, r0, tr, base):
    rv, izv = ab.knjiga(rok, px, idx=idx, utezi=UTEZI)
    rk, _ = ab.knjiga(kon, px, idx=idx, utezi=UTEZI)
    ok = {"celo": idx, "validacija": idx[(idx >= VAL) & (idx < HOLDOUT)], "holdout": idx[idx >= HOLDOUT],
          "svez": idx[idx >= SVEZE]}
    o = {on: round(sortino(rv.loc[ii].to_numpy()) - sortino(r0.loc[ii].to_numpy()), 3) for on, ii in ok.items()}
    o["ci90"] = [round(v, 3) for v in ab.ci(rv, r0)]
    o["d_kontrola"] = round(sortino(rv.to_numpy()) - sortino(rk.to_numpy()), 3)
    m = metrike(rv)
    o["sortino"], o["maxdd"], o["cagr"] = m["sortino"], m["maxdd"], m["cagr"]
    o["izpost"] = round(float(izv.mean()) * 100, 1)
    leta = [y for y in sorted(set(idx.year)) if (idx.year == y).sum() >= 180]
    dl = {y: sortino(rv[idx.year == y].to_numpy()) - sortino(r0[idx.year == y].to_numpy()) for y in leta}
    naj = max(dl, key=dl.get)
    mm = idx.year != naj
    o["brez_najboljsega"] = [int(naj), round(sortino(rv[mm].to_numpy()) - sortino(r0[mm].to_numpy()), 3)]
    o["leta_pozitivna"] = f"{sum(v > 0 for v in dl.values())}/{len(dl)}"
    o["posamezno"] = {s: [metrike(neto(tr[s], *rok[s][:2]))["sortino"], metrike(neto(tr[s], *base[s][:2]))["sortino"]]
                      for s in ALTI}
    print(ime, json.dumps(o, ensure_ascii=False))
    return o


def funding(sym: str) -> pd.Series:
    FD.mkdir(parents=True, exist_ok=True)
    p = FD / f"{sym}.parquet"
    if p.exists():
        return pd.read_parquet(p)["f"]
    rows, start = [], 1567296000000
    while True:
        u = f"https://fapi.binance.com/fapi/v1/fundingRate?symbol={sym}USDT&startTime={start}&limit=1000"
        d = json.load(urllib.request.urlopen(u))
        if not d:
            break
        rows += d
        start = d[-1]["fundingTime"] + 1
        if len(d) < 1000:
            break
        time.sleep(0.2)
    s = pd.Series([float(x["fundingRate"]) for x in rows],
                  index=pd.to_datetime([x["fundingTime"] for x in rows], unit="ms", utc=True))
    s = s.resample("1D").sum()          # dnevno financiranje
    s.to_frame("f").to_parquet(p)
    return s


def main() -> int:
    px, tr = nalozi()
    idx = tr["BTC"].index
    idx = idx[idx >= tr["ETH"].index[0]]
    base = {s: pot(df, None) + (df,) for s, df in tr.items()}
    r0, _ = ab.knjiga(base, px, UTEZI, idx)
    btc_bull = tr["BTC"]["signal_state"] == S_BULL
    res = {}
    for ime in ("H5", "H6"):
        rok, kon = {}, {}
        for s, df in tr.items():
            if s == "BTC":
                rok[s] = kon[s] = base[s]
                continue
            bb = btc_bull.reindex(df.index).fillna(False).to_numpy()
            bear = (df["signal_state"] != S_BULL).to_numpy()
            hg = bear & bb if ime == "H5" else kandidati(df)["H3"] & bb
            p, t = pot(df, hg)
            rok[s] = (p, t, df)
            pk, tk, _ = kontrola_enaka_izp(df, float(p.mean()))
            kon[s] = (pk, tk, df)
        res[ime] = oceni(ime, rok, kon, px, idx, r0, tr, base)

    # diagnostika financiranja
    res["funding"] = {}
    for s in ("BTC", "ETH", "SOL", "BNB", "LINK"):
        f = funding(s)
        df = tr[s]
        f7 = f.rolling(7).mean().reindex(df.index)
        fwd = df["close"].shift(-20) / df["close"] - 1
        bear = df["signal_state"] != S_BULL
        x = pd.DataFrame({"f7": f7, "fwd": fwd, "bear": bear}).dropna()
        x = x[x.bear]
        neg, poz = x[x.f7 < 0], x[x.f7 >= 0]
        vse = x["fwd"]
        o = {"dni_bear": len(x), "dni_neg": len(neg), "fwd20_neg_povp": round(neg.fwd.mean() * 100, 1) if len(neg) else None,
             "fwd20_poz_povp": round(poz.fwd.mean() * 100, 1), "fwd20_vse": round(vse.mean() * 100, 1),
             "fwd20_neg_med": round(neg.fwd.median() * 100, 1) if len(neg) else None,
             "fwd20_poz_med": round(poz.fwd.median() * 100, 1),
             "od": str(x.index[0].date())}
        res["funding"][s] = o
        print("funding", s, o)
    OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False, default=float), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
