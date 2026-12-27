"""Rezultat »BTC v trendu, 40 dni« po začetkih BTC trenda (enota = epizoda, ne kovanec).

    python testing/scripts/preverba_epizode.py
Izhod: testing/data/preverba_epizode.json
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

import preverba_zgodnji_vstop as P
import iskanje_vstopov as I
from hedged_motor import ROOT, ab
from zadnjih5 import DO

OUT = ROOT / "testing" / "data" / "preverba_epizode.json"


def main() -> int:
    px = ab.cene()
    bp = P.btc_prev(px["BTC"])
    b = bp.to_numpy()
    starti = [bp.index[i] for i in range(1, len(b)) if b[i] and not b[i - 1] and bp.index[i] <= DO]
    coins = dict(I.cene()["oos"])
    coins.update({s: px[s] for s in ("ETH", "SOL", "BNB", "LINK", "HYPE")})
    ep = {d: [] for d in starti}
    for s, d in coins.items():
        try:
            df, own = P.priprava(d, bp)
        except Exception:  # noqa: BLE001
            continue
        close = df["close"].to_numpy(float)
        btc = df["btc_prev_bull"].to_numpy()
        part = I.lepljiva(btc, own, close, 40, stop=-1.0)
        p0, t0 = P.pot_cilj(df, np.where(own, 1.0, P.FLOOR))
        p1, t1 = P.pot_cilj(df, np.where(own, 1.0, np.where(part, 0.5, P.FLOOR)))
        r = df["close"].pct_change().fillna(0.0)
        diff = ((p1 - p0) * r - (t1 - t0) * 0.003).to_numpy()
        idx = df.index
        for d0 in starti:
            if d0 not in idx:
                continue
            i = idx.get_loc(d0)
            if own[i]:
                continue
            j = i
            while j < len(idx) and part[j]:
                j += 1
            ep[d0].append((s, float(diff[i:j + 1].sum()) * 100, j - i))
    rows = []
    for d0, v in ep.items():
        if not v:
            continue
        x = np.array([a[1] for a in v])
        rows.append({"start": str(d0.date()), "n": len(v), "povp": round(float(x.mean()), 2),
                     "med": round(float(np.median(x)), 2), "boljsi": round(100 * float((x > 0).mean())),
                     "dni_med": int(np.median([a[2] for a in v]))})
    OUT.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    for r_ in rows:
        print(r_)
    m = np.array([r_["med"] for r_ in rows])
    print(f"\nepizod {len(m)}, pozitivnih (mediana kovancev) {(m > 0).sum()}, negativnih {(m < 0).sum()}")
    for od in ("2018", "2021-12"):
        mm = np.array([r_["med"] for r_ in rows if r_["start"] >= od])
        print(f"od {od}: epizod {len(mm)}, pozitivnih {(mm > 0).sum()}, vsota median {mm.sum():.1f}, brez največje {np.sort(mm)[:-1].sum():.1f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
