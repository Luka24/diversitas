"""Ali kateri od sklepov analize Fed-a pomaga strategiji Lean?

    python testing/scripts/obresti_strategija.py

Vsaka razlicica spremeni samo signal (bull / ne bull) po zakljucku dneva; pozicija,
posli in strosek 0,3 % na stran se izracunajo z istimi funkcijami kot v Lean.
Poenostavitev: notranje stanje avtomata (reentry_hold ipd.) se ne poracuna znova,
spremenjen je le koncni signal.

A  dan seje: premik preklopa na naslednji dan (vse / samo vstopi / samo izstopi)
B  presenecenje: po jastrebjem (skupno >= +5 bt) blokada vstopov N dni; izstop
C  rezim obresti v realnem casu: zadnja sprememba v 120 dneh je dvig / znizanje
D  delnice: S&P 500 pod 200-dnevnim povprecjem -> brez vstopov / izstop
E  dan seje izven trga (zapri pred sejo, odpri po njej)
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
from diversitas.strategy import S_BEAR, S_BULL, position, traded_fraction  # noqa: E402
from testing.scripts import alti_po_btc_signalu as ab  # noqa: E402
from testing.scripts.obresti_analiza import dogodki  # noqa: E402

OUT = ROOT / "testing" / "data" / "obresti_strategija.json"
CFG = LeanConfig()


def prevedi(b: np.ndarray, blok=None, zamik=None, zamik_vrsta="oboje", ven=None) -> np.ndarray:
    """b = izvirni bull po zakljucku dneva. Vrne nov bull."""
    n = len(b)
    blok = np.zeros(n, bool) if blok is None else blok
    zamik = np.zeros(n, bool) if zamik is None else zamik
    ven = np.zeros(n, bool) if ven is None else ven
    out = np.empty(n, bool)
    prev = bool(b[0])
    for t in range(n):
        w = bool(b[t])
        if ven[t]:
            w = False
        if not prev and w and blok[t]:
            w = False
        if zamik[t] and w != prev:
            if zamik_vrsta == "oboje" or (zamik_vrsta == "vstop" and w) or (zamik_vrsta == "izstop" and not w):
                w = prev
        out[t] = w
        prev = w
    return out


def pot(df: pd.DataFrame, nov: np.ndarray):
    d = df.copy()
    s = pd.Series(np.where(nov, S_BULL, S_BEAR), index=df.index)
    d["signal_state"] = s
    d["prev_signal_state"] = s.shift(1).fillna(df["prev_signal_state"].iloc[0])
    return position(d, CFG), traded_fraction(d, CFG).fillna(0.0), d


def maske(idx: pd.DatetimeIndex, ev: pd.DataFrame, spx: pd.Series) -> dict:
    dni = idx.normalize()
    fomc = pd.Series(False, index=idx)
    sk = pd.Series(np.nan, index=idx)
    for _, e in ev.iterrows():
        d = e["t0"].normalize()
        if d in fomc.index:
            fomc[d] = True
            sk[d] = e["skupno"]

    def okno(pogoj, n):
        m = pd.Series(False, index=idx)
        for d in sk[pogoj].index:
            m[(dni >= d) & (dni < d + pd.Timedelta(days=n))] = True
        return m.to_numpy()

    M = {"fomc": fomc.to_numpy(), "fomc_pred": fomc.shift(-1, fill_value=False).to_numpy()}
    for n in (1, 3, 7):
        M[f"jastreb_{n}"] = okno(sk >= 5, n)
        M[f"golob_{n}"] = okno(sk <= -5, n)
    M["jastreb10_3"] = okno(sk >= 10, 3)
    # rezim v realnem casu
    ch = ev[ev["sprememba_bt"] != 0][["t0", "sprememba_bt"]].sort_values("t0")
    dv, zn = np.zeros(len(idx), bool), np.zeros(len(idx), bool)
    for i, d in enumerate(dni):
        prej = ch[ch["t0"].dt.normalize() <= d]
        if len(prej) and (d - prej["t0"].iloc[-1].normalize()).days <= 120:
            if prej["sprememba_bt"].iloc[-1] > 0:
                dv[i] = True
            else:
                zn[i] = True
    M["dvigovanje"], M["znizevanje"] = dv, zn
    # delnice
    s = spx.copy()
    s.index = pd.DatetimeIndex(pd.to_datetime(s.index)).tz_localize("UTC") if s.index.tz is None else s.index
    ma = s.rolling(200).mean()
    pod = (s < ma).reindex(dni, method="ffill").fillna(False)
    M["spx_pod_ma200"] = pod.to_numpy()
    ma50 = s.rolling(50).mean()
    M["spx_50_pod_200"] = (ma50 < ma).reindex(dni, method="ffill").fillna(False).to_numpy()
    return M


RAZLICICE = {
    "A1 dan seje: zamik vseh preklopov": dict(zamik="fomc", zamik_vrsta="oboje"),
    "A2 dan seje: zamik vstopov": dict(zamik="fomc", zamik_vrsta="vstop"),
    "A3 dan seje: zamik izstopov": dict(zamik="fomc", zamik_vrsta="izstop"),
    "B1 jastrebje >=5 bt: brez vstopa 1 dan": dict(blok="jastreb_1"),
    "B2 jastrebje >=5 bt: brez vstopa 3 dni": dict(blok="jastreb_3"),
    "B3 jastrebje >=5 bt: brez vstopa 7 dni": dict(blok="jastreb_7"),
    "B4 jastrebje >=5 bt: izstop za 3 dni": dict(ven="jastreb_3"),
    "B5 jastrebje >=10 bt: izstop za 3 dni": dict(ven="jastreb10_3"),
    "C1 Fed dviguje (120 dni): brez vstopov": dict(blok="dvigovanje"),
    "C2 Fed dviguje (120 dni): izven trga": dict(ven="dvigovanje"),
    "C3 Fed znizuje (120 dni): brez vstopov": dict(blok="znizevanje"),
    "D1 S&P pod MA200: brez vstopov": dict(blok="spx_pod_ma200"),
    "D2 S&P pod MA200: izven trga": dict(ven="spx_pod_ma200"),
    "D3 S&P MA50 pod MA200: brez vstopov": dict(blok="spx_50_pod_200"),
    "E1 izven trga na dan seje": dict(ven="fomc"),
}


def main() -> int:
    ev = dogodki()
    px = ab.cene()
    var, tr = ab.poti(px)
    spx = pd.read_parquet(ROOT / "testing" / "data" / "SPX.parquet")["close"]
    print(f"S&P do {spx.index[-1].date()}, cene do {tr['BTC'].index[-1].date()}")
    idx_k = tr["BTC"].index
    idx_k = idx_k[idx_k >= tr["ETH"].index[0]]
    base_btc = var["A"]["BTC"]
    r0 = base_btc[0] * tr["BTC"]["close"].pct_change().fillna(0) - base_btc[1] * ab.FEE / 100
    k0, _ = ab.knjiga(var["A"], px, ab.UTEZI, idx_k)
    res = {"osnova": {"BTC": ab.panel(r0), "BTC_holdout": ab.panel(r0[r0.index >= ab.HOLDOUT]),
                      "knjiga": ab.panel(k0), "knjiga_holdout": ab.panel(k0[k0.index >= ab.HOLDOUT])}}
    print("osnova", res["osnova"])
    mask_cache = {s: maske(tr[s].index, ev, spx) for s in ab.UTEZI}
    for ime, kw in RAZLICICE.items():
        nova = {}
        spremembe = 0
        for s in ab.UTEZI:
            df = tr[s]
            M = mask_cache[s]
            b = (df["signal_state"] == S_BULL).to_numpy()
            arg = {k: (M[v] if k in ("blok", "zamik", "ven") else v) for k, v in kw.items()}
            nb = prevedi(b, **arg)
            if s == "BTC":
                spremembe = int((nb != b).sum())
            nova[s] = pot(df, nb)
        rb = nova["BTC"][0] * tr["BTC"]["close"].pct_change().fillna(0) - nova["BTC"][1] * ab.FEE / 100
        kk, _ = ab.knjiga(nova, px, ab.UTEZI, idx_k)
        d_b = ab.ci(rb, r0)
        d_k = ab.ci(kk, k0)
        res[ime] = {"dni_drugace_BTC": spremembe,
                    "BTC": ab.panel(rb), "BTC_holdout": ab.panel(rb[rb.index >= ab.HOLDOUT]),
                    "BTC_dSortino_90": [round(x, 3) for x in d_b],
                    "knjiga": ab.panel(kk), "knjiga_holdout": ab.panel(kk[kk.index >= ab.HOLDOUT]),
                    "knjiga_dSortino_90": [round(x, 3) for x in d_k],
                    "posli_BTC": int((nova["BTC"][1] > 0).sum())}
        o = res[ime]
        print(f"{ime:42s} dni {spremembe:4d} | BTC S {o['BTC']['sortino']:.2f} CAGR {o['BTC']['cagr']:6.1f} DD {o['BTC']['maxdd']:6.1f}"
              f" dS {d_b[0]:+.3f} [{d_b[1]:+.2f},{d_b[2]:+.2f}] | knjiga S {o['knjiga']['sortino']:.2f} CAGR {o['knjiga']['cagr']:6.1f}"
              f" DD {o['knjiga']['maxdd']:6.1f} dS {d_k[0]:+.3f} [{d_k[1]:+.2f},{d_k[2]:+.2f}] | hold-out knjiga S {o['knjiga_holdout'].get('sortino')}")
    res["osnova"]["posli_BTC"] = int((base_btc[1] > 0).sum())
    OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
