"""Coinbase premija: edini napovednik iz celovita_analiza.py, ki drzi v obeh oknih.

    python testing/scripts/coinbase_premija.py

Premija = Coinbase BTC-USD / (Binance BTC-USDT * Coinbase USDT-USD) - 1, ob
zaprtju dneva (00:00 UTC). V celovita_analiza.py napove donos naslednjih 7 dni
s t 2,1-3,4 v nacrtu IN hold-outu za BTC, ETH, SOL, LINK. Preden kar koli
pomeni, mora prestati te kontrole:

  K1  neprekrivajoci se tedni (7 zamikov zacetka), ker prekrivajoci se 7-dnevni
      cilji in obstojen napovednik napihnejo t tudi s HAC
  K2  nadzor trenda: lasten donos zadnjih 30 dni in BTC nad 200-dnevnim povp.
      Ce premija le odraza "smo v bikovskem trgu", jo Lean ze ima
  K3  cilj iz Binance cen namesto Coinbase (premija in cilj ne smeta deliti
      iste cene)
  K4  premija kot urno povprecje dneva namesto enega posnetka ob polnoci
      (samo nov 2023 - nov 2026)
  K5  po letih: isti predznak vecino let?
  K6  ali kaj doda Lean strategiji: BTC rokav, pozicija * [7-dnevno povprecje
      premije > 0] proti navadnemu Lean; parni bootstrap razlike Sortinov

POZOR: ta filter je definiran PO tem, ko sta bili obe okni ze videni (napovedni
test v celovita_analiza.py je uporabil hold-out). Za K6 zato ni cistega okna;
pravi test je lahko le spremljanje naprej.
"""
from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "lean"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from diversitas.config import LeanConfig  # noqa: E402
from diversitas.strategy import position, run_strategy, traded_fraction  # noqa: E402
from shared.warmup import trim_warmup  # noqa: E402
from testing.scripts.alti_parametri2 import sortino  # noqa: E402
from testing.scripts.alti_po_btc_signalu import ci  # noqa: E402
from testing.scripts.celovita_analiza import C, COINS, DESIGN_END, _ns, dnevne, nw_lags, ols_hac, okna  # noqa: E402

OUT = ROOT / "testing" / "data" / "coinbase_premija.json"
FEE = 0.0030


def premija_dnevna(idx) -> pd.Series:
    cb = _ns(pd.read_parquet(ROOT / "testing" / "data" / "lead_lag" / "BTC_1d.parquet"))["close"]
    cb.index = cb.index.normalize()
    bn = _ns(pd.read_parquet(C / "bn_BTC_1d.parquet"))["close"]
    bn.index = bn.index.normalize()
    us = _ns(pd.read_parquet(C / "cb_USDT-USD_1d.parquet"))["close"]
    us.index = us.index.normalize()
    return (cb / (bn * us) - 1).reindex(idx)


def premija_urna(idx) -> pd.Series:
    cb = _ns(pd.read_parquet(C / "cb_BTC-USD_1h.parquet"))["close"]
    us = _ns(pd.read_parquet(C / "cb_USDT-USD_1h.parquet"))["close"]
    bn = _ns(pd.read_parquet(ROOT / "testing" / "data" / "lead_lag" / "BTC_1h.parquet"))["close"]
    p = (cb / (bn * us) - 1).dropna()
    return p.groupby(p.index.floor("D")).mean().reindex(idx)


def main() -> int:
    px = dnevne()
    r = np.log(px).diff()
    idx = px.index
    prem = premija_dnevna(idx)
    fwd7 = sum(r.shift(-h) for h in range(1, 8))
    res = {}
    print(f"  premija od {prem.dropna().index[0].date()}, povprecje {prem.mean() * 100:+.3f} %, "
          f"AR(1) {prem.autocorr():.3f}, AR(7) {prem.autocorr(7):.3f}")

    # izhodisce (kot v celovita_analiza): fwd7 ~ prem + r_d
    def t_of(y, X, L=None):
        Z = pd.concat([y.rename("y")] + [x.rename(f"x{i}") for i, x in enumerate(X)], axis=1).dropna()
        out = {}
        for o, m in okna(Z.index).items():
            z = Z[m]
            b, t, p = ols_hac(z["y"], z.drop(columns="y"), L if L is not None else max(nw_lags(len(z)), 14))
            out[o] = (round(float(t[1]), 2), len(z))
        return out

    print("\n  K0 izhodisce, K2 z nadzorom trenda (30 d donos, BTC nad 200 d), t za premijo")
    sma = px["BTC"].rolling(200).mean()
    nad = (px["BTC"] > sma).astype(float)
    res["K0"], res["K2"] = {}, {}
    for s in COINS:
        mom30 = np.log(px[s]).diff(30)
        res["K0"][s] = t_of(fwd7[s], [prem, r[s]])
        res["K2"][s] = t_of(fwd7[s], [prem, r[s], mom30, nad])
        print(f"   {s:5s} K0 {res['K0'][s]}   K2 {res['K2'][s]}")

    print("\n  K1 neprekrivajoci se tedni: t po 7 zamikih zacetka (min / povp / max)")
    res["K1"] = {}
    for s in COINS:
        rows = {"nacrt": [], "holdout": []}
        for off in range(7):
            sel = idx[off::7]
            Z = pd.concat({"y": fwd7[s].reindex(sel), "x": prem.reindex(sel), "y0": np.log(px[s]).diff(7).reindex(sel)}, axis=1).dropna()
            for o, m in okna(Z.index).items():
                z = Z[m]
                _, t, _ = ols_hac(z["y"], z[["x", "y0"]], 2)
                rows[o].append(float(t[1]))
        res["K1"][s] = {o: [round(min(v), 2), round(float(np.mean(v)), 2), round(max(v), 2)] for o, v in rows.items()}
        print(f"   {s:5s} {res['K1'][s]}")

    print("\n  K3 cilj iz Binance cen (BTC)")
    bn = _ns(pd.read_parquet(C / "bn_BTC_1d.parquet"))["close"]
    bn.index = bn.index.normalize()
    rb = np.log(bn).diff().reindex(idx)
    fb = sum(rb.shift(-h) for h in range(1, 8))
    res["K3"] = t_of(fb, [prem, rb])
    print("   BTC (Binance)", res["K3"])

    print("\n  K4 urno povprecje premije namesto posnetka ob polnoci (od nov 2023)")
    pu = premija_urna(idx)
    print(f"   korelacija dnevnega posnetka in urnega povprecja: {prem.corr(pu):.3f}")
    res["K4"] = {}
    for s in COINS:
        Z = pd.concat({"y": fwd7[s], "x": pu, "y0": r[s]}, axis=1).dropna()
        b, t, p = ols_hac(Z["y"], Z[["x", "y0"]], max(nw_lags(len(Z)), 14))
        Z2 = pd.concat({"y": fwd7[s], "x": prem, "y0": r[s]}, axis=1).dropna().loc[Z.index]
        b2, t2, _ = ols_hac(Z2["y"], Z2[["x", "y0"]], max(nw_lags(len(Z2)), 14))
        res["K4"][s] = {"urno_t": round(float(t[1]), 2), "posnetek_t_isto_obdobje": round(float(t2[1]), 2), "n": len(Z)}
        print(f"   {s:5s} {res['K4'][s]}")

    print("\n  K5 po letih (t, BTC in povprecje altov)")
    res["K5"] = {}
    for y in range(2021, 2027):
        m = idx.year == y
        ts = []
        for s in COINS:
            Z = pd.concat({"y": fwd7[s], "x": prem, "y0": r[s]}, axis=1)[m].dropna()
            if len(Z) < 100:
                continue
            _, t, _ = ols_hac(Z["y"], Z[["x", "y0"]], 14)
            ts.append(float(t[1]))
        if ts:
            res["K5"][y] = [round(x, 2) for x in ts]
            print(f"   {y}: {res['K5'][y]}")

    print("\n  K6 Lean BTC rokav s filtrom premije (7-dnevno povprecje > 0)")
    cfg = LeanConfig()
    btc = _ns(pd.read_parquet(ROOT / "testing" / "data" / "lead_lag" / "BTC_1d.parquet"))
    btc.index = btc.index.normalize()
    df = trim_warmup(run_strategy(btc, config=cfg).df)
    pos = position(df, cfg)
    tf = traded_fraction(df, cfg).fillna(0.0)
    ret = df["close"].pct_change().fillna(0.0)
    p7 = prem.rolling(7).mean().reindex(df.index)
    ok = (p7.shift(1) > 0)                         # znano ob prejsnjem zaprtju
    floor = cfg.bear_alloc_pct / 100
    pos_f = pd.Series(np.where(ok, pos, np.minimum(pos, floor)), index=df.index)
    lean = pos * ret - tf * FEE
    filt = pos_f * ret - pos_f.diff().abs().fillna(0.0) * FEE
    m0 = p7.notna()
    res["K6"] = {}
    for o, m in okna(df.index).items():
        mm = m & m0
        d, lo, hi = ci(filt[mm], lean[mm])
        a, b = lean[mm], filt[mm]
        res["K6"][o] = {"lean": round(sortino(a.to_numpy()), 3), "s_filtrom": round(sortino(b.to_numpy()), 3),
                        "d": [round(d, 3), round(lo, 3), round(hi, 3)], "dni": int(mm.sum()),
                        "v_trgu_lean_%": round(float((pos[mm] > .5).mean() * 100), 1),
                        "v_trgu_filter_%": round(float((pos_f[mm] > .5).mean() * 100), 1)}
        print(f"   {o:8s} {res['K6'][o]}")
    # znotraj dni, ko je Lean v trgu: naslednji dan glede na predznak premije
    inm = (pos > .5) & m0
    for o, m in okna(df.index).items():
        mm = inm & m
        a = ret[mm & ok].mean() * 100
        b = ret[mm & ~ok].mean() * 100
        res["K6"][o]["v_trgu_dan_po_prem>0_%"] = round(float(a), 3)
        res["K6"][o]["v_trgu_dan_po_prem<=0_%"] = round(float(b), 3)
        res["K6"][o]["n_prem<=0"] = int((mm & ~ok).sum())
        print(f"   {o:8s} Lean v trgu: povp. dnevni donos po premiji>0 {a:+.3f} %, po premiji<=0 {b:+.3f} % (n={int((mm & ~ok).sum())})")
    OUT.write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    print(f"\n  zapisano: {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
