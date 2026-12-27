"""Koliko poslov da posamezen nacin (produkcijska koda), in kaj to stane.

    python testing/scripts/posli_nacini.py

Posel = dan, ko se kupi ali proda karkoli (traded > 0). Stejem na sredstvo in
na knjigo, zadnjih 5 let in od 2017. Izhod: testing/data/posli_nacini.json
"""
from __future__ import annotations

import json
from dataclasses import replace

import numpy as np
import pandas as pd

from hedged_motor import ROOT, ab
from zadnjih5 import DO, OD, UTEZI, T, knjiga, plosca
from diversitas.config import LeanConfig  # noqa: E402
from diversitas.strategy import position, run_strategy, traded_fraction  # noqa: E402
from shared.warmup import trim_warmup  # noqa: E402

OUT = ROOT / "testing" / "data" / "posli_nacini.json"
B = dict(alt_btc_mix=False, use_vol_sizing=False, alt_btc_hedged=False)
NACINI = {
    "danes": B,
    "v kodi (MIX+V90)": dict(alt_btc_mix=True, use_vol_sizing=True, target_vol_pct=90, vol_band_pct=10),
    "BTC ze v trendu": B | dict(alt_btc_hedged=True),
    "vol50 pas 10": B | dict(use_vol_sizing=True, target_vol_pct=50, vol_band_pct=10),
    "vol50 pas 20": B | dict(use_vol_sizing=True, target_vol_pct=50, vol_band_pct=20),
    "vol50 pas 30": B | dict(use_vol_sizing=True, target_vol_pct=50, vol_band_pct=30),
    "vol50 pas 10, min 21 dni": B | dict(use_vol_sizing=True, target_vol_pct=50, vol_band_pct=10, vol_min_days=21),
    "vol50 pas 20, min 21 dni": B | dict(use_vol_sizing=True, target_vol_pct=50, vol_band_pct=20, vol_min_days=21),
    "vol50 pas 10, min 42 dni": B | dict(use_vol_sizing=True, target_vol_pct=50, vol_band_pct=10, vol_min_days=42),
}


def main() -> int:
    px = ab.cene()
    btc = px["BTC"]
    res = {}
    for ime, kw in NACINI.items():
        cfg = replace(LeanConfig(), **kw)
        rok, st = {}, {}
        for s, d in px.items():
            df = trim_warmup(run_strategy(d, btc_daily=None if s == "BTC" else btc, config=cfg).df)
            pos, trd = position(df, cfg), traded_fraction(df, cfg)
            rok[s] = (pos, trd, df)
            st[s] = {}
            for o, a in (("5 let", OD), ("od 2017", T("2017-01-01"))):
                t = trd[(trd.index >= a) & (trd.index <= DO)]
                n = int((t > 1e-6).sum())
                let = len(t) / 365.0
                st[s][o] = {"poslov": n, "na_leto": round(n / let, 1), "dni_med": round(len(t) / n, 0) if n else None,
                            "promet_na_leto": round(float(t.sum()) / let, 2)}
        res[ime] = {"sredstva": st}
        for o, a in (("5 let", OD), ("od 2017", T("2017-01-01"))):
            r, _ = knjiga(rok, px, UTEZI, a, DO)
            p = plosca(r)
            tot = sum(st[s][o]["poslov"] for s in st)
            let = len(r) / 365.0
            res[ime][o] = {"cagr": float(p["cagr"]), "maxdd": float(p["maxdd"]), "calmar": float(p["calmar"]),
                           "poslov_knjiga_na_leto": round(tot / let, 1),
                           "poslov_na_sredstvo_na_leto": round(tot / let / len(st), 1)}
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{'nacin':28s} | 5 let: posli/sredstvo/leto  knjiga/leto  letno  padec Calmar | od 2017: posli/sred/leto letno padec Calmar")
    for ime, v in res.items():
        a, b = v["5 let"], v["od 2017"]
        print(f"{ime:28s} | {a['poslov_na_sredstvo_na_leto']:5.1f} {a['poslov_knjiga_na_leto']:6.1f} {a['cagr']:6.1f} {a['maxdd']:6.1f} {a['calmar']:5.2f} | "
              f"{b['poslov_na_sredstvo_na_leto']:5.1f} {b['cagr']:6.1f} {b['maxdd']:6.1f} {b['calmar']:5.2f}")
    print("\nposli na leto po sredstvih, zadnjih 5 let:")
    for ime, v in res.items():
        print(f"{ime:28s}", " ".join(f"{s}:{v['sredstva'][s]['5 let']['na_leto']:4.1f}" for s in v["sredstva"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
