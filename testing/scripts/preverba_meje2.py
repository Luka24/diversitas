"""Dopolnilo k testu C: pravo znižanje meje pri režimu in naklonu tracklina.

režim: bear_regime = cena pod MA200 IN MA200 pada. Nižja meja = cena sme biti
do 5 % / 10 % pod MA200 (blago / močno); »izklopljen« = pogoj ne velja.
naklon: trackline > trackline pred 10 dnevi. Nižja meja = sme biti do 2 % / 5 %
pod vrednostjo pred 10 dnevi; »izklopljen« = pogoj ne velja.
Vse ostalo kot v preverba_zgodnji_vstop.py.
"""
from __future__ import annotations

import json

import numpy as np

import preverba_zgodnji_vstop as P
import iskanje_vstopov as I
from hedged_motor import ROOT, ab
from zadnjih5 import DO, UTEZI, T, knjiga, plosca
from diversitas.strategy import S_BULL, compute_features, run_state_machine
from shared.warmup import trim_warmup

OUT = ROOT / "testing" / "data" / "preverba_meje2.json"
V = {"režim −5 %": ("rez", 0.05), "režim −10 %": ("rez", 0.10), "režim izklopljen": ("rez", None),
     "naklon −2 %": ("nak", 0.02), "naklon −5 %": ("nak", 0.05), "naklon izklopljen": ("nak", None),
     "Donchian 0,60 + potrditev 2/8": ("dp", None)}


def hitra(d, kind, x):
    from dataclasses import replace
    cfg = replace(P.B, confirm_bars=2, reentry_hold=8, donchian_top_frac=0.60) if kind == "dp" else P.B
    f = compute_features(d, None, cfg)
    if kind == "rez":
        f["regime_ok"] = True if x is None else ~((f["close"] < f["ma_long"] * (1 - x)) & f["ma_long_falling"])
    if kind == "nak":
        f["track_rising_window"] = True if x is None else f["trackline"] > f["track_ref"] * (1 - x)
    f["bull_condition"] = (f["donchian_ok"] & f["track_rising_window"] & f["regime_ok"]
                           & f["btc_filter_ok"] & ~f["blowoff"]).fillna(False)
    return (run_state_machine(f, cfg)["signal_state"] == S_BULL).shift(1).fillna(False).astype(bool)


def ravni(d, bp):
    full = run_state_machine(compute_features(d, None, P.B), P.B)
    for k, (kind, x) in V.items():
        full["h_" + k] = hitra(d, kind, x).reindex(full.index).fillna(False)
    df = trim_warmup(full)
    own = (df["prev_signal_state"] == S_BULL).to_numpy()
    close = df["close"].to_numpy(float)
    out = {"danes": np.where(own, 1.0, P.FLOOR)}
    for k in V:
        h = df["h_" + k].to_numpy(bool)
        for nm, part in ((k, h & ~own), (k + ", 40 dni", I.lepljiva(h, own, close, 40, stop=-1.0))):
            out[nm] = np.where(own, 1.0, np.where(part, 0.5, P.FLOOR))
    return df, out


def main():
    px = ab.cene()
    bp = P.btc_prev(px["BTC"])
    res = {"knjiga": {}, "posli": {}, "cas_v_50": {}, "drugi": {}}
    rok = {}
    for s, d in px.items():
        df, lv = ravni(d, bp)
        for k, v in lv.items():
            rok.setdefault(k, {})[s] = (*P.pot_cilj(df, v), df)
            m = df.index >= P.OD5
            res["cas_v_50"].setdefault(k, []).append(float((v[m] == 0.5).mean()))
    for k, rk in rok.items():
        res["knjiga"][k] = {}
        for o, a in {"12 mes.": T("2025-12-01"), "5 let": P.OD5, "od 2017": T("2017-01-01")}.items():
            p = plosca(knjiga(rk, px, UTEZI, a, DO)[0])
            res["knjiga"][k][o] = [round(float(p["cagr"]), 1), round(float(p["maxdd"]), 1)]
        res["posli"][k] = round(np.mean([int((v[1][v[1].index >= P.OD5] > 1e-6).sum()) / 5 for v in rk.values()]), 1)
        res["cas_v_50"][k] = round(100 * np.mean(res["cas_v_50"][k]), 1)
    acc = {}
    for s, d in I.cene()["oos"].items():
        try:
            df, lv = ravni(d, bp)
        except Exception:  # noqa: BLE001
            continue
        pt = {k: P.pot_cilj(df, v) for k, v in lv.items()}
        for o, (a, b) in {"5 let": (P.OD5, DO), "pred 2021-12": (df.index[0], P.PRED)}.items():
            m0 = P.met(df, *pt["danes"], a, b)
            if m0 is None:
                continue
            for k in pt:
                if k != "danes":
                    m1 = P.met(df, *pt[k], a, b)
                    acc.setdefault(k, {}).setdefault(o, []).append((m1[0] - m0[0], m1[1] - m0[1]))
    for k, d in acc.items():
        res["drugi"][k] = {o: [round(100 * np.mean([x[0] > 0 for x in v])), round(float(np.median([x[1] for x in v])), 1)]
                           for o, v in d.items()}
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    for k in res["knjiga"]:
        dr = res["drugi"].get(k, {})
        print(f"{k:36s}", " | ".join(f"{o}: {c:5.1f}/{dd:6.1f}" for o, (c, dd) in res["knjiga"][k].items()),
              f"| posli {res['posli'][k]} | v 50 % {res['cas_v_50'][k]} %", "|", dr)


if __name__ == "__main__":
    main()
