"""Hitrost odziva: kako močno se cena premika v zaporednih intervalih po objavi.

    python testing/scripts/obresti_hitrost.py

DOPOLNILO (ni v predreg). Vnaprej zapisana mera t50/t90 (prva sekunda, po kateri
kumulativni donos ostane nad 50 % / 90 % donosa [0, 60 min)) se je izkazala za
neinformativno: urni donos vsebuje tiskovno konferenco ob +30 min, zato je
"ostane nad" dosežen šele proti koncu ure (mediana t50 = 45 min). To je lastnost
mere, ne trga. Tu je opisna mera: povprečni |sekundni premik| v intervalu,
deljen s povprečnim |sekundnim premikom| v [-3 h, -1 h) istega dne.
Brez testov; služi samo za odgovor "sekunde, minute ali ure".
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from testing.scripts.obresti_analiza import D, SEK, dogodki, sekundni  # noqa: E402

KOSI = [(0, 1), (1, 5), (5, 10), (10, 30), (30, 60), (60, 120), (120, 300), (300, 600), (600, 1200), (1200, 1800),
        (1800, 2100), (2100, 2700), (2700, 3600), (3600, 5400), (5400, 10800)]


def main() -> int:
    ev = dogodki()
    out = {}
    for c in SEK:
        vrst = []
        for _, e in ev.iterrows():
            s = sekundni(c, e["datum"])
            if s is None:
                continue
            t0 = e["t0"]
            idx = pd.date_range(t0 - pd.Timedelta(hours=3), t0 + pd.Timedelta(hours=3), freq="s", tz="UTC")
            lr = np.abs(np.log(s.reindex(idx).ffill()).diff().to_numpy()) * 100
            base = np.nanmean(lr[1:2 * 3600])
            if not base > 0:
                continue
            i0 = 3 * 3600
            vrst.append([np.nanmean(lr[i0 + a + 1: i0 + b + 1]) / base for a, b in KOSI])
        A = np.array(vrst)
        out[c] = {"n": len(A), "mediana": np.round(np.nanmedian(A, 0), 2).tolist(), "povp": np.round(np.nanmean(A, 0), 2).tolist()}
        print(f"  {c} (n={len(A)}): " + "  ".join(f"{a}-{b}s:{m:.1f}" for (a, b), m in zip(KOSI, out[c]["mediana"])))
    out["kosi_s"] = KOSI
    (ROOT / "testing" / "data" / "obresti_hitrost.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
