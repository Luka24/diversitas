"""Metode, ki delujejo na lastnih pogojih, samo na BTC. Izhod: testing/data/samo_btc.json"""
import json
from dataclasses import replace

import numpy as np

import dva_znaka as D
import preverba_meje2 as M2
import preverba_zgodnji_vstop as P
from hedged_motor import ROOT, ab
from zadnjih5 import DO, T
import diversitas.strategy as S

btc = ab.cene()["BTC"]
bp = P.btc_prev(btc)
_, lv1 = None, None
df, own = P.priprava(btc, bp)
lv = {k: v for k, v in P.ravni(df, own).items() if "40 dni" not in k}
d3 = D.stanja(btc, bp)                       # b = 3 od 4, včerajšnji znak
assert d3[0].index.equals(df.index) and (d3[1] == own).all()
assert not d3[2].any()                       # BTC ne more slediti samemu sebi
for s in (50, 75, 100):
    lv[f"3 od 4, {s} %"] = np.where(own, 1., np.where(d3[3], s / 100, P.FLOOR))
df2, l2 = M2.ravni(btc, bp)
assert df2.index.equals(df.index)
lv.update({k: v for k, v in l2.items() if k != "danes" and "40 dni" not in k})
OK = {"12m": T("2025-12-01"), "3l": T("2023-12-01"), "5l": P.OD5, "2017": T("2017-01-01")}
res = {}
def zap(k, p, t):
    res[k] = {o: [round(float(x), 1) for x in P.met(df, p, t, a, DO)] for o, a in OK.items()}
    res[k]["posli/leto"] = round(int((t[t.index >= P.OD5] > 1e-6).sum()) / 5, 1)
for k, v in lv.items():
    zap(k, *P.pot_cilj(df, v))
c = replace(P.B, use_vol_sizing=True)
zap("danes + V90", S.position(df, c), S.traded_fraction(df, c))
(ROOT / "testing/data/samo_btc.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
print("BTC od", df.index[0].date())
for k, v in res.items():
    print(f"{k:30s}", v)
