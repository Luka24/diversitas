"""Izhod pri izgubi pri »BTC že v trendu«: pragovi, trajanje, knjiga in epizode.

    python testing/scripts/btc_v_trendu_stop.py
Izhod: testing/data/btc_v_trendu_stop.json
"""
from __future__ import annotations

import json
from dataclasses import replace

import numpy as np

from hedged_motor import ROOT, ab
from zadnjih5 import DO, UTEZI, T, knjiga, plosca
from diversitas.config import LeanConfig  # noqa: E402
from diversitas.strategy import S_BULL, hedged_mask, position, run_strategy, traded_fraction  # noqa: E402
from shared.warmup import trim_warmup  # noqa: E402

OUT = ROOT / "testing" / "data" / "btc_v_trendu_stop.json"
B = replace(LeanConfig(), alt_btc_mix=False, use_vol_sizing=False, alt_btc_hedged=False)
OKNA = {"3 leta": T("2023-12-01"), "5 let": T("2021-12-01")}
STOPI = [5.0, 10.0, 15.0, 20.0, 0.0]


def epizode(df, cfg, od):
    """Per partial episode: how it ended and the alt's return over it."""
    m = hedged_mask(df, cfg)
    own = (df["prev_signal_state"] == S_BULL).to_numpy()
    c = df["close"].to_numpy(float)
    idx = df.index
    out = []
    i = 0
    while i < len(m):
        if m[i]:
            j = i
            while j + 1 < len(m) and m[j + 1]:
                j += 1
            if idx[i] >= od:
                p0 = c[i - 1]
                kon = "alt vstopi" if j + 1 < len(m) and own[j + 1] else (
                    "čas" if j - i + 1 >= cfg.hedged_max_days else (
                        "izguba" if cfg.hedged_stop_pct and c[j] / p0 - 1 <= -cfg.hedged_stop_pct / 100 else "BTC izstopi"))
                out.append({"konec": kon, "donos": float(c[j] / p0 - 1), "dni": int(j - i + 1)})
            i = j + 1
        else:
            i += 1
    return out


def main() -> int:
    px = ab.cene()
    res = {}
    for pct in (25.0, 50.0):
        for dni in (20, 40):
            for st in STOPI:
                cfg = replace(B, alt_btc_hedged=True, hedged_pct=pct, hedged_max_days=dni, hedged_stop_pct=st)
                rok, ep = {}, []
                for s, d in px.items():
                    df = trim_warmup(run_strategy(d, btc_daily=None if s == "BTC" else px["BTC"], config=cfg).df)
                    rok[s] = (position(df, cfg), traded_fraction(df, cfg), df)
                    if s != "BTC":
                        ep += epizode(df, cfg, T("2021-12-01"))
                k = f"{int(pct)}% {dni}d " + (f"-{int(st)}%" if st else "brez")
                res[k] = {}
                for o, a in OKNA.items():
                    r, _ = knjiga(rok, px, UTEZI, a, DO)
                    p = plosca(r)
                    res[k][o] = {"cagr": round(float(p["cagr"]), 2), "maxdd": round(float(p["maxdd"]), 2)}
                kon = {}
                for e in ep:
                    kon.setdefault(e["konec"], []).append(e["donos"])
                res[k]["epizode"] = {x: {"n": len(v), "povp_donos": round(float(np.mean(v)) * 100, 1)} for x, v in kon.items()}
                print(k, res[k]["3 leta"], res[k]["5 let"], res[k]["epizode"])
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
