"""Pogoji iz analize Fed-a na strategiji: celotno obdobje in od 2020, vec metrik.

    python testing/scripts/obresti_strategija2.py

Pozicija se racuna na celotni zgodovini, metrike pa na izseku (od 2020-01-01).
"""
from __future__ import annotations
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from testing.scripts.obresti_strategija import S_BULL, ab, dogodki, maske, pot, prevedi  # noqa: E402
from testing.scripts.alti_parametri2 import sortino  # noqa: E402

OUT = ROOT / "testing" / "data" / "obresti_strategija2.json"
OD = pd.Timestamp("2020-01-01", tz="UTC")


def met(r: pd.Series, pos: pd.Series | None = None) -> dict:
    x = r.to_numpy(float)
    e = np.cumprod(1 + x)
    dd = (e / np.maximum.accumulate(e) - 1).min()
    cagr = e[-1] ** (365 / len(x)) - 1
    sh = x.mean() / x.std() * np.sqrt(365) if x.std() > 0 else np.nan
    o = {"sortino": round(sortino(x), 2), "sharpe": round(float(sh), 2), "cagr": round(cagr * 100, 1),
         "maxdd": round(dd * 100, 1), "calmar": round(cagr / abs(dd), 2)}
    if pos is not None:
        o["v_trgu"] = round(float((pos > .5).mean() * 100), 0)
    return o


def main() -> int:
    ev = dogodki()
    px = ab.cene()
    var, tr = ab.poti(px)
    spx = pd.read_parquet(ROOT / "testing" / "data" / "SPX.parquet")["close"]
    idx_k = tr["BTC"].index
    idx_k = idx_k[idx_k >= tr["ETH"].index[0]]
    M = {s: maske(tr[s].index, ev, spx) for s in ab.UTEZI}
    E = ev[["t0", "skupno"]].dropna()
    for s in ab.UTEZI:
        d = tr[s].index.normalize()
        M[s]["kum90"] = np.array([E[(E.t0.dt.normalize() <= x) & (E.t0.dt.normalize() > x - pd.Timedelta(days=90))].skupno.sum() >= 10 for x in d])
    ret = tr["BTC"]["close"].pct_change().fillna(0)

    def r_btc(nb):
        p, t, _ = pot(tr["BTC"], nb)
        return p * ret - t * ab.FEE / 100, p

    ideje = [("na dan seje izven trga", "fomc"), ("3 dni izven po strogem presenecenju", "jastreb_3"),
             ("izven 120 dni po dvigu", "dvigovanje"), ("izven, ko so 3 mesece skupaj strozje >=10 bt", "kum90"),
             ("izven, ko je S&P pod MA200", "spx_pod_ma200")]
    b = (tr["BTC"]["signal_state"] == S_BULL).to_numpy()
    ones = np.ones(len(b), bool)
    lean, plean = r_btc(b)
    hold = ret
    k0, _ = ab.knjiga(var["A"], px, ab.UTEZI, idx_k)
    res = {}
    for obd, od in (("vse", None), ("od2020", OD)):
        sl = (lambda s: s) if od is None else (lambda s: s[s.index >= od])
        R = {"samo BTC": met(sl(hold)), "strategija": met(sl(lean), sl(plean)), "knjiga": met(sl(k0))}
        for ime, k in ideje:
            ri, pi = r_btc(prevedi(ones, ven=M["BTC"][k]))
            rc, pc = r_btc(prevedi(b, ven=M["BTC"][k]))
            nova = {s: pot(tr[s], prevedi((tr[s]["signal_state"] == S_BULL).to_numpy(), ven=M[s][k])) for s in ab.UTEZI}
            kk, _ = ab.knjiga(nova, px, ab.UTEZI, idx_k)
            R[ime] = {"sam": met(sl(ri), sl(pi)), "s_strategijo": met(sl(rc), sl(pc)), "knjiga": met(sl(kk)),
                      "knjiga_dS": [round(v, 2) for v in ab.ci(sl(kk), sl(k0))]}
        res[obd] = R
        print(f"\n=== {obd}")
        for kk_, v in R.items():
            print(kk_, json.dumps(v, ensure_ascii=False))
    OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
