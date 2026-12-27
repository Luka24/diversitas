"""Testi A, B, C iz testing/nacrt_preverba_zgodnji_vstop.md.

A  placebo: BTC signal krožno zamaknjen (500 zamikov) na 43 drugih kovancih
B  časovna preverba na 43 kovancih pred oknom izbire (do 2021-11-30)
C  hitra različica iste strategije z nižjimi mejami: 50 %, ko je hitra v trendu,
   običajna pa ne (dokler traja ali največ 40 dni)

    python testing/scripts/preverba_zgodnji_vstop.py
Izhod: testing/data/preverba_zgodnji_vstop.json
"""
from __future__ import annotations

import json
import sys
from dataclasses import replace
from multiprocessing import Pool

import numpy as np
import pandas as pd

from hedged_motor import ROOT, ab
from zadnjih5 import DO, UTEZI, T, knjiga, plosca
import iskanje_vstopov as I
from diversitas.config import LeanConfig  # noqa: E402
from diversitas.strategy import (S_BULL, compute_features, hedged_mask,  # noqa: E402
                                 run_state_machine, run_strategy)
from shared.warmup import trim_warmup  # noqa: E402

OUT = ROOT / "testing" / "data" / "preverba_zgodnji_vstop.json"
B = replace(LeanConfig(), alt_btc_mix=False, use_vol_sizing=False, alt_btc_hedged=False)
FLOOR = B.bear_alloc_pct / 100.0
OD5, PRED = T("2021-12-01"), T("2021-11-30")
N_PERM = 500

HITRE = {
    "potrditev blago": dict(confirm_bars=2, reentry_hold=8),
    "potrditev močno": dict(confirm_bars=1, reentry_hold=0),
    "Donchian blago": dict(donchian_top_frac=0.60),
    "Donchian močno": dict(donchian_top_frac=0.50),
    "naklon blago": dict(track_slope_bars=5),
    "naklon močno": dict(track_slope_bars=2),
    "režim blago": dict(ma_long_len=150),
    "režim močno": dict(ma_long_len=100),
    "vse blago": dict(confirm_bars=2, reentry_hold=8, donchian_top_frac=0.60, track_slope_bars=5, ma_long_len=150),
    "vse močno": dict(confirm_bars=1, reentry_hold=0, donchian_top_frac=0.50, track_slope_bars=2, ma_long_len=100),
}


# ---------------------------------------------------------------- osnove
def pot_cilj(df, cilj):
    """Pozicija in posli za ciljno stopnjo; brez uravnavanja med posli (kot produkcija)."""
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


def met(df, pos, trd, od, do):
    r = df["close"].pct_change().fillna(0.0)
    m = (df.index >= od) & (df.index <= do)
    net = (pos * r - trd * 0.003)[m].to_numpy()
    if len(net) < 120:
        return None
    eq = np.cumprod(1 + net)
    return (eq[-1] ** (365 / len(net)) - 1) * 100, (eq / np.maximum.accumulate(eq) - 1).min() * 100


def stanje(d, cfg):
    return run_state_machine(compute_features(d, None, cfg), cfg)["signal_state"]


def priprava(d, btc_prev_full):
    """Običajna strategija, poravnan BTC (včerajšnje stanje) in hitre različice."""
    full = run_state_machine(compute_features(d, None, B), B)
    full["btc_prev_bull"] = btc_prev_full.reindex(full.index).ffill().fillna(False).astype(bool)
    for k, p in HITRE.items():
        full["hitra_" + k] = (stanje(d, replace(B, **p)) == S_BULL).shift(1).fillna(False).astype(bool)
    df = trim_warmup(full)
    own = (df["prev_signal_state"] == S_BULL).to_numpy()
    return df, own


def ravni(df, own):
    close = df["close"].to_numpy(float)
    btc = df["btc_prev_bull"].to_numpy()
    part = {"danes": np.zeros(len(df), bool),
            "BTC v trendu, 40 dni": I.lepljiva(btc, own, close, 40, stop=-1.0)}
    for k in HITRE:
        h = df["hitra_" + k].to_numpy()
        part[k] = h & ~own
        part[k + ", 40 dni"] = I.lepljiva(h, own, close, 40, stop=-1.0)
    return {k: np.where(own, 1.0, np.where(p, 0.5, FLOOR)) for k, p in part.items()}


def btc_prev(px_btc):
    s = stanje(px_btc, B)
    return (s == S_BULL).shift(1).fillna(False).astype(bool)


# ---------------------------------------------------------------- placebo (delavci)
_W = {}


def _init():
    oos = I.cene()["oos"]
    bp = btc_prev(ab.cene()["BTC"])
    coins = []
    for s, d in oos.items():
        try:
            df, own = priprava(d, bp)
        except Exception:  # noqa: BLE001
            continue
        p0, t0 = pot_cilj(df, np.where(own, 1.0, FLOOR))
        coins.append((s, df, own, met(df, p0, t0, df.index[0], DO), met(df, p0, t0, OD5, DO)))
    _W["bp"], _W["coins"] = bp, coins


def _perm(k):
    bp = _W["bp"]
    sh = pd.Series(np.roll(bp.to_numpy(), k), index=bp.index)
    d_all, d_5, b_all, b_5, n_all, n_5 = [], [], 0, 0, 0, 0
    for s, df, own, m0a, m05 in _W["coins"]:
        btc = sh.reindex(df.index).ffill().fillna(False).to_numpy(bool)
        close = df["close"].to_numpy(float)
        part = I.lepljiva(btc, own, close, 40, stop=-1.0)
        p, t = pot_cilj(df, np.where(own, 1.0, np.where(part, 0.5, FLOOR)))
        if m0a is not None:
            m = met(df, p, t, df.index[0], DO)
            d_all.append(m[0] - m0a[0]); b_all += m[0] > m0a[0]; n_all += 1
        if m05 is not None:
            m = met(df, p, t, OD5, DO)
            d_5.append(m[0] - m05[0]); b_5 += m[0] > m05[0]; n_5 += 1
    return k, float(np.mean(d_all)), b_all / n_all, float(np.mean(d_5)), b_5 / n_5


# ---------------------------------------------------------------- glavno
def main() -> int:
    px = ab.cene()
    bp = btc_prev(px["BTC"])
    res = {"knjiga": {}, "leta": {}, "posli": {}, "drugi": {}, "pred": {}, "placebo": {}}

    # preverba: lepljiva na pravem BTC == produkcijski hedged_mask (40 dni, brez izhoda)
    cfgp = replace(B, alt_btc_hedged=True, hedged_pct=50.0, hedged_max_days=40, hedged_stop_pct=0.0)
    for s in ("ETH", "SOL", "LINK"):
        dp = trim_warmup(run_strategy(px[s], btc_daily=px["BTC"], config=cfgp).df)
        df, own = priprava(px[s], bp)
        a = hedged_mask(dp, cfgp)
        b = I.lepljiva(df["btc_prev_bull"].to_numpy(), own, df["close"].to_numpy(float), 40, stop=-1.0)
        assert len(a) == len(b) and (a == b).all(), s
    print("preverba proti produkciji: OK")

    # knjiga
    rok = {}
    for s, d in px.items():
        df, own = priprava(d, bp)
        for k, lv in ravni(df, own).items():
            rok.setdefault(k, {})[s] = (*pot_cilj(df, lv), df)
    okna = {"12 mes.": T("2025-12-01"), "3 leta": T("2023-12-01"), "5 let": OD5, "od 2017": T("2017-01-01")}
    for k, rk in rok.items():
        res["knjiga"][k] = {}
        for o, a in okna.items():
            r, _ = knjiga(rk, px, UTEZI, a, DO)
            p = plosca(r)
            res["knjiga"][k][o] = [round(float(p["cagr"]), 1), round(float(p["maxdd"]), 1)]
        r, _ = knjiga(rk, px, UTEZI, T("2017-01-01"), DO)
        res["leta"][k] = {}
        for y in range(2017, 2027):
            eq = np.cumprod(1 + r[r.index.year == y].to_numpy())
            res["leta"][k][y] = round(float(eq[-1] - 1) * 100, 1)
        res["posli"][k] = round(np.mean([int((v[1][v[1].index >= OD5] > 1e-6).sum()) / 5.0 for v in rk.values()]), 1)

    # 43 drugih kovancev: okno izbire in pred njim
    oos = I.cene()["oos"]
    acc = {}
    for s, d in oos.items():
        try:
            df, own = priprava(d, bp)
        except Exception:  # noqa: BLE001
            continue
        pt = {k: pot_cilj(df, lv) for k, lv in ravni(df, own).items()}
        obd = {"5 let": (OD5, DO), "pred 2021-12": (df.index[0], PRED),
               "2019": (T("2019-01-01"), T("2019-12-31")), "2020": (T("2020-01-01"), T("2020-12-31")),
               "2021 do nov.": (T("2021-01-01"), PRED)}
        for o, (a, b) in obd.items():
            m0 = met(df, *pt["danes"], a, b)
            if m0 is None:
                continue
            for k in pt:
                if k == "danes":
                    continue
                m1 = met(df, *pt[k], a, b)
                acc.setdefault(k, {}).setdefault(o, []).append((m1[0] - m0[0], m1[1] - m0[1]))
    for k, d in acc.items():
        res["drugi"][k] = {o: {"boljsi": round(100 * np.mean([x[0] > 0 for x in v])),
                               "dcagr_med": round(float(np.median([x[0] for x in v])), 1),
                               "ddd_med": round(float(np.median([x[1] for x in v])), 1), "n": len(v)}
                           for o, v in d.items()}

    # placebo
    n = len(bp)
    rng = np.random.default_rng(20261215)
    ks = rng.integers(365, n - 365, N_PERM)
    _init()
    real = _perm(0)
    with Pool(8, initializer=_init) as pool:
        perms = pool.map(_perm, ks.tolist())
    arr = np.array([p[1:] for p in perms])
    res["placebo"] = {
        "pravi": {"d_cagr_vse": round(real[1], 2), "boljsi_vse": round(100 * real[2]),
                  "d_cagr_5": round(real[3], 2), "boljsi_5": round(100 * real[4])},
        "p_d_cagr_vse": round(float((arr[:, 0] >= real[1]).mean()), 3),
        "p_boljsi_vse": round(float((arr[:, 1] >= real[2]).mean()), 3),
        "p_d_cagr_5": round(float((arr[:, 2] >= real[3]).mean()), 3),
        "p_boljsi_5": round(float((arr[:, 3] >= real[4]).mean()), 3),
        "zamiki_med": [round(float(np.median(arr[:, i])), 2) for i in range(4)],
        "zamiki_p95": [round(float(np.percentile(arr[:, i], 95)), 2) for i in range(4)],
        "n": N_PERM}

    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\nKNJIGA (CAGR / DD)  | posli/sredstvo/leto")
    for k, v in res["knjiga"].items():
        print(f"{k:28s}", " | ".join(f"{o}: {c:5.1f}/{dd:6.1f}" for o, (c, dd) in v.items()), "|", res["posli"][k])
    print("\nLETA")
    for k, v in res["leta"].items():
        print(f"{k:28s}", " ".join(f"{x:7.1f}" for x in v.values()))
    print("\n43 KOVANCEV: delež boljših / mediana dCAGR / mediana dDD")
    for k, v in res["drugi"].items():
        print(f"{k:28s}", " | ".join(f"{o}: {x['boljsi']:3d}% {x['dcagr_med']:5.1f} {x['ddd_med']:5.1f} (n{x['n']})" for o, x in v.items()))
    print("\nPLACEBO", json.dumps(res["placebo"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
