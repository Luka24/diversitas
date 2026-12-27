"""Polna plosca meril za kandidate, ne samo Sortino.

    python testing/scripts/hedged_metrike.py

Kandidati na knjigi (BTC 50 %, alti po 10 %):
    H0        danes
    H5        alt na 50 %, ko je BTC v BULL, alt pa ne
    H5v       samo zgodnji-vstop del H5 (epizode, ki se ne zacnejo na dan izstopa alta)
    MIX       pol po lastnem, pol po BTC signalu
    H3        3 od 4 pogojev (alti)
    V90       ciljanje volatilnosti 90 % na vseh rokavih
    H5+V90, H5v+V90, MIX+V90   kombinacije: stopnja iz prve, pomnozena s
              min(1, 0,9 / sigma60), pas 10 tock

Merila: letni donos, koncni mnogokratnik, Sharpe, Sortino, Calmar, najhujsi padec,
Ulcer, najdaljsi cas pod vrhom, najslabse leto, delez pozitivnih mesecev, promet.
Okna: celo, od 2020, trening, validacija, hold-out, svez.
Bootstrap (isti dnevi za oba): P(boljsi) za letni donos, najhujsi padec, Sortino, Calmar.

Izhod: testing/data/hedged_metrike.json
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from hedged_motor import (FLOOR, HOLDOUT, ROOT, S_BULL, SVEZE, UTEZI, VAL, ab, kandidati,
                          nalozi, pot, sortino)
from hedged_robustnost import boot_idx, h5_maska
from hedged_tretji import mix_pot
from hedged_volt import pot_vol

OUT = ROOT / "testing" / "data" / "hedged_metrike.json"
ALTI = [s for s in UTEZI if s != "BTC"]
PAS = 0.10


def razdeli(df, m):
    sig = df["signal_state"].to_numpy()
    vst = np.zeros(len(m), bool)
    i, n = 0, len(m)
    while i < n:
        if m[i]:
            j = i
            while j + 1 < n and m[j + 1]:
                j += 1
            if not (i > 0 and sig[i - 1] == S_BULL):
                vst[i:j + 1] = True
            i = j + 1
        else:
            i += 1
    return vst


def pot_stopnje(df, cilj_lev, X=None):
    """Splosna pot: cilj_lev = stopnja po signalu (0..1) za dan t (ze zamaknjena).
    Z X se stopnja nad dnom pomnozi z min(1, X/sigma60) in se uravnava s pasom."""
    r = df["close"].pct_change().fillna(0.0).to_numpy().copy()
    if "prev_close" in df.columns and pd.notna(df["prev_close"].iloc[0]):
        r[0] = df["close"].iloc[0] / df["prev_close"].iloc[0] - 1.0
    if X is not None:
        lr = np.log(df["close"]).diff()
        sig = (lr.rolling(60).std() * np.sqrt(365)).shift(1).to_numpy()
        sk = np.where(np.isfinite(sig), np.minimum(1.0, X / sig), 1.0)
        cilj = np.where(cilj_lev > FLOOR + 1e-9, cilj_lev * sk, cilj_lev)
    else:
        cilj = cilj_lev
    n = len(df)
    held, traded = np.empty(n), np.zeros(n)
    va, vc, lev = cilj[0], 1 - cilj[0], cilj_lev[0]
    for i in range(n):
        tot = va + vc
        cur = va / tot
        if cilj_lev[i] != lev or (X is not None and abs(cilj[i] - cur) > PAS):
            traded[i] = abs(cilj[i] - cur)
            va, vc = cilj[i] * tot, (1 - cilj[i]) * tot
            lev = cilj_lev[i]
        held[i] = va / (va + vc)
        va *= 1 + r[i]
    return pd.Series(held, index=df.index), pd.Series(traded, index=df.index)


def stopnje(df, hedge=None, h=0.5):
    bull = (df["prev_signal_state"] == S_BULL).to_numpy()
    hg = np.zeros(len(df), bool) if hedge is None else (np.r_[False, hedge[:-1]] & ~bull)
    return np.where(bull, 1.0, np.where(hg, h, FLOOR))


def stopnje_mix(df, btc_bull):
    own = (df["prev_signal_state"] == S_BULL).to_numpy()
    bb = btc_bull.reindex(df.index).fillna(False).shift(1, fill_value=False).to_numpy()
    return np.where(own & bb, 1.0, np.where(own | bb, 0.5 + FLOOR / 2, FLOOR))


def plosca(r: pd.Series, trd_total: float | None = None) -> dict:
    x = r.to_numpy(float)
    eq = np.cumprod(1 + x)
    peak = np.maximum.accumulate(eq)
    dd = eq / peak - 1
    cagr = eq[-1] ** (365 / len(x)) - 1
    sd = x.std(ddof=1)
    # najdaljsi cas pod vrhom
    pod, naj = 0, 0
    for v in dd:
        pod = pod + 1 if v < 0 else 0
        naj = max(naj, pod)
    s = pd.Series(x, index=r.index)
    mes = (1 + s).resample("ME").prod() - 1
    leta = (1 + s).resample("YE").prod() - 1
    leta = leta[s.groupby(s.index.year).size().reindex(leta.index.year).to_numpy() >= 180]
    return {"cagr": round(cagr * 100, 1), "mult": round(float(eq[-1]), 1),
            "sharpe": round(float(x.mean() / sd * np.sqrt(365)), 2), "sortino": round(float(sortino(x)), 2),
            "calmar": round(cagr / abs(dd.min()), 2), "maxdd": round(dd.min() * 100, 1),
            "ulcer": round(float(np.sqrt(np.mean((dd * 100) ** 2))), 1), "pod_vrhom_dni": int(naj),
            "najslabse_leto": round(float(leta.min()) * 100, 1) if len(leta) else None,
            "mesecev_poz": round(float((mes > 0).mean()) * 100, 0)}


def main() -> int:
    px, tr = nalozi()
    idx = tr["BTC"].index
    idx = idx[idx >= tr["ETH"].index[0]]
    bb = tr["BTC"]["signal_state"] == S_BULL
    K = {s: kandidati(df) for s, df in tr.items()}

    def lev(ime, s, df):
        if ime.startswith("V90") or s == "BTC" and not ime.endswith("V90"):
            return stopnje(df)
        if s == "BTC":
            return stopnje(df)
        osnova = ime.split("+")[0]
        if osnova == "H5":
            return stopnje(df, h5_maska(df, bb))
        if osnova == "H5v":
            return stopnje(df, razdeli(df, h5_maska(df, bb)))
        if osnova == "MIX":
            return stopnje_mix(df, bb)
        if osnova == "H3":
            return stopnje(df, K[s]["H3"])
        return stopnje(df)

    kandidati_imena = ["H0", "H5", "H5v", "MIX", "H3", "V90", "H5+V90", "H5v+V90", "MIX+V90"]
    serije, promet = {}, {}
    for ime in kandidati_imena:
        rok = {}
        for s, df in tr.items():
            X = 0.9 if ime.endswith("V90") else None
            p, t = pot_stopnje(df, lev(ime, s, df), X)
            rok[s] = (p, t, df)
        r, _ = ab.knjiga(rok, px, UTEZI, idx)
        serije[ime] = r
        promet[ime] = round(sum(float(rok[s][1].sum()) * UTEZI[s] for s in rok), 1)
    # kontrola: H0 po pot_stopnje = produkcija
    assert abs(sortino(serije["H0"].to_numpy()) - sortino(ab.knjiga({s: pot(df, None) + (df,) for s, df in tr.items()},
                                                                       px, UTEZI, idx)[0].to_numpy())) < 1e-9
    okna = {"celo": idx, "od2020": idx[idx >= pd.Timestamp("2020-01-01", tz="UTC")],
            "trening": idx[idx < VAL], "validacija": idx[(idx >= VAL) & (idx < HOLDOUT)],
            "holdout": idx[idx >= HOLDOUT], "svez": idx[idx >= SVEZE]}
    res = {"promet_utezeni": promet, "okna": {}}
    for on, ii in okna.items():
        res["okna"][on] = {k: plosca(v.loc[ii]) for k, v in serije.items()}
    # bootstrap P(boljsi)
    rng = np.random.default_rng(21)
    x0 = serije["H0"].to_numpy()
    B = 1000
    st = {k: {"cagr": [], "maxdd": [], "sortino": [], "calmar": []} for k in kandidati_imena[1:]}

    def quick(x):
        eq = np.cumprod(1 + x)
        dd = (eq / np.maximum.accumulate(eq) - 1).min()
        c = eq[-1] ** (365 / len(x)) - 1
        return c, dd, sortino(x), c / abs(dd)

    X = {k: serije[k].to_numpy() for k in kandidati_imena}
    for _ in range(B):
        ii = boot_idx(len(x0), rng)
        q0 = quick(x0[ii])
        for k in st:
            q = quick(X[k][ii])
            st[k]["cagr"].append(q[0] - q0[0])
            st[k]["maxdd"].append(q[1] - q0[1])
            st[k]["sortino"].append(q[2] - q0[2])
            st[k]["calmar"].append(q[3] - q0[3])
    res["p_boljsi"] = {k: {m: round(float(np.mean(np.array(v) > 0)), 2) for m, v in d.items()} for k, d in st.items()}
    # po letih: letni donos razlika
    leta = [y for y in sorted(set(idx.year)) if (idx.year == y).sum() >= 180]
    res["leta_donos"] = {}
    for k in kandidati_imena:
        res["leta_donos"][k] = {int(y): round(float(np.prod(1 + serije[k][idx.year == y]) - 1) * 100, 1) for y in leta}
    OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False, default=float), encoding="utf-8")

    pd.set_option("display.width", 250)
    for on in ("celo", "od2020", "validacija", "holdout", "svez"):
        print(f"\n== {on}")
        print(pd.DataFrame(res["okna"][on]).T.to_string())
    print("\n== P(boljsi od H0), bootstrap")
    print(pd.DataFrame(res["p_boljsi"]).T.to_string())
    print("\n== letni donos po letih")
    print(pd.DataFrame(res["leta_donos"]).to_string())
    print("\npromet", promet)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
