"""Ali kateri od SOL, ETH, BNB, HYPE, LINK zaostaja za BTC (ali za drugim
kovancem, ali za makro kazalnikom), in ali se da to uporabiti v strategiji.

    python testing/scripts/lead_lag_podatki.py   # enkrat: urne svece
    python testing/scripts/lead_lag.py

Pet delov:
  1  dnevni Granger, vseh 30 urejenih parov, HAC (Newey-West) napake,
     Benjamini-Hochberg cez celo druzino; nacrtovalno okno in hold-out loceno
  2  dnevni "dohitevanje": ali ostanek alta glede na BTC (beta iz preteklih
     90 dni) napove naslednji dan
  3  urni Granger in profil navzkriznih korelacij -6..+6 ur, plus ekonomska
     velikost: koliko je pricakovani premik proti stroskom 0,60 % za obrat
  4  makro (SPX, DXY, VIX, HYG, kreditni razmik) in volumen BTC -> kripto
     naslednji dan
  5  strategija: ali BTC Lean signal vodi signal alta, in ali bi alt z BTC
     signalom (namesto, ali poleg svojega) dosegel vec

Dnevni podatki: testing/data/cene_alti.pkl (Coinbase/Hyperliquid/Binance,
do 2026-08-29; zadnji bar je nezaprt in je izlocen). Urni: testing/data/lead_lag/*.parquet (Binance, Hyperliquid).
"""
from __future__ import annotations

import json
import sys
import warnings
from dataclasses import replace
from itertools import permutations
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "lean"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from diversitas.config import LeanConfig  # noqa: E402
from diversitas.strategy import S_BULL, run_strategy  # noqa: E402
from shared.warmup import trim_warmup  # noqa: E402

warnings.filterwarnings("ignore")
D = ROOT / "testing" / "data"
COINS = ["BTC", "ETH", "SOL", "BNB", "LINK", "HYPE"]
DESIGN_END = pd.Timestamp("2025-03-31", tz="UTC")
FEE = 0.0030                       # na stran, kot povsod v projektu
PPY = 365


# ── pomozno ───────────────────────────────────────────────────────────────────
def nw_lags(n: int) -> int:
    return int(np.floor(4 * (n / 100) ** (2 / 9)))


def bh(p: np.ndarray) -> np.ndarray:
    """Benjamini-Hochberg q-vrednosti."""
    p = np.asarray(p, float)
    n = len(p)
    o = np.argsort(p)
    q = np.empty(n)
    q[o] = np.minimum.accumulate((p[o] * n / np.arange(1, n + 1))[::-1])[::-1]
    return np.minimum(q, 1.0)


def granger(y: pd.Series, x: pd.Series, L: int) -> dict:
    """y_t = c + sum a_k y_{t-k} + sum b_k x_{t-k}; Wald b=0 z HAC napakami."""
    df = pd.concat({"y": y, "x": x}, axis=1).dropna()
    cols = {}
    for k in range(1, L + 1):
        cols[f"y{k}"] = df["y"].shift(k)
        cols[f"x{k}"] = df["x"].shift(k)
    X = pd.DataFrame(cols)
    Z = pd.concat([df["y"], X], axis=1).dropna()
    n = len(Z)
    if n < 100:
        return {"n": n, "p": np.nan, "b1": np.nan, "t1": np.nan}
    m = sm.OLS(Z["y"], sm.add_constant(Z.drop(columns="y"))).fit(
        cov_type="HAC", cov_kwds={"maxlags": nw_lags(n)})
    R = np.zeros((L, len(m.params)))
    for i, k in enumerate(range(1, L + 1)):
        R[i, list(m.params.index).index(f"x{k}")] = 1
    w = m.wald_test(R, scalar=True)
    return {"n": n, "p": float(w.pvalue), "b1": float(m.params["x1"]),
            "t1": float(m.tvalues["x1"]), "r2": float(m.rsquared)}


def cene_alti() -> dict:
    """cene_alti.pkl brez zadnjega bara.

    Datoteka je bila shranjena 2026-08-30 ob 13:35, zato je bar 2026-08-30
    NEZAPRTA svecka: proti kasneje prenesenemu zakljucku odstopa za 0,7 % (BTC)
    do 4,1 % (HYPE), vsi drugi dnevi se ujemajo. Isti razred napake, kot ga za
    BTC ze opisuje manifest.json.
    """
    d = pd.read_pickle(D / "cene_alti.pkl")
    return {k: v[v.index < pd.Timestamp("2026-08-30", tz="UTC")] for k, v in d.items()}


def load_daily() -> pd.DataFrame:
    d = cene_alti()
    return pd.DataFrame({s: d[s]["close"] for s in COINS})


def load_hourly() -> pd.DataFrame:
    return pd.DataFrame({s: pd.read_parquet(D / "lead_lag" / f"{s}_1h.parquet")["close"]
                         for s in COINS})


def logret(p: pd.DataFrame) -> pd.DataFrame:
    return np.log(p).diff()


# ── 1  dnevni Granger ─────────────────────────────────────────────────────────
def del1(r: pd.DataFrame) -> list[dict]:
    rows = []
    okna = {"vse": (None, None), "nacrt": (None, DESIGN_END),
            "holdout": (DESIGN_END + pd.Timedelta(days=1), None)}
    for tgt, prd in permutations(COINS, 2):
        for okno, (a, b) in okna.items():
            rr = r.loc[a:b]
            for L in (1, 5):
                g = granger(rr[tgt], rr[prd], L)
                rows.append({"cilj": tgt, "napovednik": prd, "okno": okno, "L": L, **g})
    # BH loceno po druzini (okno, L), 30 testov v vsaki
    df = pd.DataFrame(rows)
    df["q"] = np.nan
    for (_, _), g in df.groupby(["okno", "L"]):
        ok = g["p"].notna()
        df.loc[g.index[ok], "q"] = bh(g.loc[ok, "p"].to_numpy())
    return df.to_dict("records")


def stabilnost_po_letih(r: pd.DataFrame) -> dict:
    """Predznak in t lag-1 koeficienta BTC -> alt po koledarskih letih."""
    out = {}
    for alt in COINS[1:]:
        o = {}
        for y in sorted(set(r.index.year)):
            rr = r[r.index.year == y]
            g = granger(rr[alt], rr["BTC"], 1)
            if g["n"] >= 100:
                o[int(y)] = {"b1": round(g["b1"], 4), "t1": round(g["t1"], 2)}
        out[alt] = o
    return out


def tedenski(p: pd.DataFrame) -> list[dict]:
    r = logret(p.resample("W-SUN").last())
    rows = []
    for alt in COINS[1:]:
        g = granger(r[alt], r["BTC"], 1)
        rows.append({"cilj": alt, "napovednik": "BTC", **g})
    return rows


def sopadanje(r: pd.DataFrame) -> dict:
    """Korelacija istega dne proti korelaciji z zamikom 1 dan."""
    out = {}
    for alt in COINS[1:]:
        z = r[[alt, "BTC"]].dropna()
        out[alt] = {"isti_dan": round(z[alt].corr(z["BTC"]), 3),
                    "alt_t_vs_btc_t-1": round(z[alt].corr(z["BTC"].shift(1)), 3),
                    "btc_t_vs_alt_t-1": round(z["BTC"].corr(z[alt].shift(1)), 3)}
    return out


# ── 2  dohitevanje ostanka ────────────────────────────────────────────────────
def del2(r: pd.DataFrame) -> list[dict]:
    rows = []
    for alt in COINS[1:]:
        z = r[[alt, "BTC"]].dropna()
        cov = z[alt].rolling(90).cov(z["BTC"])
        var = z["BTC"].rolling(90).var()
        beta = (cov / var).shift(1)                  # samo pretekli podatki
        e = z[alt] - beta * z["BTC"]
        for okno, sl in (("vse", slice(None)), ("nacrt", slice(None, DESIGN_END)),
                         ("holdout", slice(DESIGN_END + pd.Timedelta(days=1), None))):
            ee, yy = e.loc[sl], z[alt].loc[sl]
            # (a) ostanek danes -> ostanek jutri;  (b) ostanek danes -> donos jutri
            for ime, cilj in (("ostanek->ostanek", ee), ("ostanek->donos", yy)):
                Z = pd.concat({"y": cilj, "x": ee.shift(1)}, axis=1).dropna()
                if len(Z) < 100:
                    continue
                m = sm.OLS(Z["y"], sm.add_constant(Z["x"])).fit(
                    cov_type="HAC", cov_kwds={"maxlags": nw_lags(len(Z))})
                rows.append({"alt": alt, "okno": okno, "test": ime, "n": len(Z),
                             "b": float(m.params["x"]), "t": float(m.tvalues["x"]),
                             "p": float(m.pvalues["x"])})
    return rows


# ── 3  urno ───────────────────────────────────────────────────────────────────
def del3(rh: pd.DataFrame) -> dict:
    out = {"granger": [], "xcorr": {}, "ekonomika": []}
    for tgt, prd in permutations(COINS, 2):
        for L in (1, 6):
            g = granger(rh[tgt], rh[prd], L)
            out["granger"].append({"cilj": tgt, "napovednik": prd, "L": L, **g})
    df = pd.DataFrame(out["granger"])
    df["q"] = np.nan
    for _, g in df.groupby("L"):
        ok = g["p"].notna()
        df.loc[g.index[ok], "q"] = bh(g.loc[ok, "p"].to_numpy())
    out["granger"] = df.to_dict("records")

    for alt in COINS[1:]:
        z = rh[[alt, "BTC"]].dropna()
        # k>0: BTC vodi (BTC pred k urami proti altu zdaj)
        out["xcorr"][alt] = {int(k): round(float(z[alt].corr(z["BTC"].shift(k))), 4)
                             for k in range(-6, 7)}

        # ekonomika: po urah, ko je BTC v zgornjem/spodnjem decilu, koliko se
        # alt premakne v naslednjih H urah (nad tem, kar naredi BTC)?
        for H in (1, 4, 24):
            fwd_alt = z[alt].rolling(H).sum().shift(-H)
            fwd_btc = z["BTC"].rolling(H).sum().shift(-H)
            hi = z["BTC"] > z["BTC"].quantile(0.95)
            lo = z["BTC"] < z["BTC"].quantile(0.05)
            out["ekonomika"].append({
                "alt": alt, "H": H,
                "po_mocnem_dvigu_BTC_alt_bp": round(float(fwd_alt[hi].mean() * 1e4), 1),
                "po_mocnem_dvigu_BTC_alt_minus_btc_bp":
                    round(float((fwd_alt - fwd_btc)[hi].mean() * 1e4), 1),
                "po_mocnem_padcu_BTC_alt_bp": round(float(fwd_alt[lo].mean() * 1e4), 1),
                "povprecje_alt_bp": round(float(fwd_alt.mean() * 1e4), 1),
                "n_dvigov": int(hi.sum())})
    return out


def urno_pravilo(rh: pd.DataFrame) -> list[dict]:
    """Najbolj neposredna izraba: ce je BTC v zadnji uri zrasel nad prag, kupi
    alt za naslednjo uro. Bruto in neto 0,30 % na stran."""
    rows = []
    for alt in COINS[1:]:
        z = rh[[alt, "BTC"]].dropna()
        for qq in (0.90, 0.99):
            sig = (z["BTC"] > z["BTC"].rolling(24 * 30).quantile(qq).shift(1)).astype(float)
            pos = sig.shift(1).fillna(0)
            gross = (pos * (np.exp(z[alt]) - 1))
            trades = pos.diff().abs().fillna(0)
            net = gross - trades * FEE
            rows.append({"alt": alt, "prag": qq, "posli": int((pos.diff() > 0).sum()),
                         "bruto_skupaj_%": round(float(gross.sum() * 100), 1),
                         "neto_skupaj_%": round(float(net.sum() * 100), 1),
                         "bruto_na_posel_bp": round(float(gross.sum() / max(1, (pos.diff() > 0).sum()) * 1e4), 1)})
    return rows


# ── 4  makro ──────────────────────────────────────────────────────────────────
def del4(r: pd.DataFrame, vol_btc: pd.Series) -> list[dict]:
    spx = pd.read_parquet(D / "SPX.parquet").iloc[:, 0]
    spx.index = pd.to_datetime(spx.index, utc=True).normalize()
    mac = pd.read_parquet(D / "macro.parquet")
    # macro.parquet je ob gradnji ze zamaknjen za 1 dan (macro_data.py, shift(LAG_DAYS)).
    # Prva razlicica tega testa ga je zamaknila se enkrat in je zato merila zamik
    # 2 dni. Tu se shift razveljavi, da je indeks spet trgovalni dan; kontrola v
    # lead_lag_revizija.py R1 pokaze, da je korelacija istega dne potem ocitni vrh.
    mac.index = pd.to_datetime(mac.index, utc=True).normalize() - pd.Timedelta(days=1)
    mac = mac[mac.index.dayofweek < 5]
    preds = {
        "SPX": np.log(spx).diff(),
        "DXY": np.log(mac["dxy"]).diff(),
        "VIX (sprememba)": mac["vix"].diff(),
        "HYG": np.log(mac["hyg"]).diff(),
        "kreditni razmik": mac["credit"].diff(),
    }
    rows = []
    for ime, x in preds.items():
        x = x.dropna()
        x = x[x != 0]                       # izloci dni, ki so bili le prepisani naprej
        x.index = x.index + pd.Timedelta(days=1)   # trgovalni dan d -> kripto dan d+1
        for tgt in COINS:
            for okno, sl in (("vse", slice(None)), ("nacrt", slice(None, DESIGN_END)),
                             ("holdout", slice(DESIGN_END + pd.Timedelta(days=1), None))):
                Z = pd.concat({"y": r[tgt], "x": x, "y1": r[tgt].shift(1)}, axis=1).dropna().loc[sl]
                if len(Z) < 100:
                    continue
                m = sm.OLS(Z["y"], sm.add_constant(Z[["x", "y1"]])).fit(
                    cov_type="HAC", cov_kwds={"maxlags": nw_lags(len(Z))})
                rows.append({"napovednik": ime, "cilj": tgt, "okno": okno, "n": len(Z),
                             "b": float(m.params["x"]), "t": float(m.tvalues["x"]),
                             "p": float(m.pvalues["x"])})
    # volumen BTC (log sprememba) -> vsi naslednji dan
    dv = np.log(vol_btc.replace(0, np.nan)).diff()
    for tgt in COINS:
        for okno, sl in (("vse", slice(None)), ("nacrt", slice(None, DESIGN_END)),
                         ("holdout", slice(DESIGN_END + pd.Timedelta(days=1), None))):
            Z = pd.concat({"y": r[tgt], "x": dv.shift(1), "y1": r[tgt].shift(1),
                           "b1": r["BTC"].shift(1)}, axis=1).dropna().loc[sl]
            if len(Z) < 100:
                continue
            m = sm.OLS(Z["y"], sm.add_constant(Z[["x", "y1", "b1"]])).fit(
                cov_type="HAC", cov_kwds={"maxlags": nw_lags(len(Z))})
            rows.append({"napovednik": "volumen BTC", "cilj": tgt, "okno": okno, "n": len(Z),
                         "b": float(m.params["x"]), "t": float(m.tvalues["x"]),
                         "p": float(m.pvalues["x"])})
    df = pd.DataFrame(rows)
    df["q"] = np.nan
    for _, g in df.groupby("okno"):
        df.loc[g.index, "q"] = bh(g["p"].to_numpy())
    return df.to_dict("records")


# ── 5  strategija ─────────────────────────────────────────────────────────────
def signali(raw: dict) -> dict:
    cfg = LeanConfig()
    out = {}
    for s in COINS:
        df = trim_warmup(run_strategy(raw[s], config=cfg).df)
        out[s] = df["signal_state"] == S_BULL
    return out, float(cfg.bear_alloc_pct) / 100.0


def zamik_vstopov(sig: dict) -> dict:
    """Za vsak vstop alta: koliko dni prej je v BULL vstopil BTC (ce je BTC ta
    hip v BULL), ali ali je BTC vstopil kasneje."""
    out = {}
    b = sig["BTC"]
    b_entries = b.index[(b & ~b.shift(1, fill_value=False))]
    for alt in COINS[1:]:
        a = sig[alt]
        a_entries = a.index[(a & ~a.shift(1, fill_value=False))]
        a_entries = a_entries[a_entries >= b.index[0]]
        d = []
        for t in a_entries:
            prej = b_entries[b_entries <= t]
            if len(prej) and bool(b.get(t, False)):
                d.append(int((t - prej[-1]).days))
            else:
                d.append(None)       # BTC v tistem trenutku ni v BULL
        dd = [x for x in d if x is not None]
        # navzkrizna korelacija stanj
        z = pd.concat({"a": a.astype(float), "b": b.astype(float)}, axis=1).dropna()
        xc = {int(k): round(float(z["a"].corr(z["b"].shift(k))), 3) for k in (-10, -5, -2, 0, 2, 5, 10, 20)}
        out[alt] = {"vstopov": len(d), "btc_ze_v_bull": len(dd),
                    "mediana_dni_za_btc": float(np.median(dd)) if dd else None,
                    "zamiki": dd, "xcorr_stanj": xc}
    return out


def met(r: pd.Series, pos: pd.Series) -> dict:
    r = r.dropna()
    if len(r) < 60:
        return {}
    eq = (1 + r).cumprod()
    dd = eq / eq.cummax() - 1
    down = np.sqrt(np.mean(np.minimum(r, 0) ** 2)) * np.sqrt(PPY)
    return {"sortino": round(float(r.mean() * PPY / down), 3) if down > 0 else None,
            "cagr_%": round(float((eq.iloc[-1] ** (PPY / len(r)) - 1) * 100), 1),
            "maxdd_%": round(float(dd.min() * 100), 1),
            "v_trgu_%": round(float((pos.reindex(r.index) > 0.5).mean() * 100), 1),
            "obratov": int((pos.reindex(r.index).diff().abs() > 0.5).sum()),
            "dni": len(r)}


def del5(raw: dict, sig: dict, floor: float) -> list[dict]:
    """Alt sam zase, 100 % rokav, s tlemi (bear_alloc) kot v produkciji.
    Drift tal je zanemarjen (tla so konstanten delez), kar je za primerjavo
    variant nepomembno, ker velja za vse enako."""
    rows = []
    b = sig["BTC"]
    for alt in COINS[1:]:
        a = sig[alt]
        idx = a.index.intersection(b.index)
        a, bb = a.reindex(idx), b.reindex(idx)
        ret = raw[alt]["close"].pct_change().reindex(idx)
        variante = {
            "lasten signal (produkcija)": a,
            "BTC signal": bb,
            "lasten ALI BTC": a | bb,
            "lasten IN BTC": a & bb,
            "vstop po BTC, izstop po lastnem": None,
        }
        # vstop, ko je BTC v BULL in alt se ni; izstop sele, ko alt sam izstopi
        # (ali BTC izstopi, ce alt nikoli ni vstopil)
        st, cur, alt_bil = [], False, False
        for i in range(len(idx)):
            ai, bi = bool(a.iloc[i]), bool(bb.iloc[i])
            if not cur:
                cur, alt_bil = (ai or bi), ai
            else:
                alt_bil = alt_bil or ai
                if alt_bil and not ai:           # alt je bil v BULL in je sam izstopil
                    cur, alt_bil = False, False
                elif not alt_bil and not bi:     # alt se ni potrdil, BTC izstopi
                    cur = False
            st.append(cur)
        variante["vstop po BTC, izstop po lastnem"] = pd.Series(st, index=idx)

        for ime, s in variante.items():
            pos = s.shift(1).fillna(False).map({True: 1.0, False: floor})
            net = pos * ret - pos.diff().abs().fillna(0) * FEE
            for okno, sl in (("vse", slice(None)), ("nacrt", slice(None, DESIGN_END)),
                             ("holdout", slice(DESIGN_END + pd.Timedelta(days=1), None))):
                m = met(net.loc[sl], pos.loc[sl])
                if m:
                    rows.append({"alt": alt, "varianta": ime, "okno": okno, **m})
    return rows


# ── izpis ─────────────────────────────────────────────────────────────────────
def main() -> int:
    p = load_daily()
    r = logret(p)
    raw = cene_alti()
    res: dict = {}

    print("=" * 78, "\n1  DNEVNI GRANGER (HAC, BH q po druzini 30 parov)\n")
    res["sopadanje"] = sopadanje(r)
    for alt, v in res["sopadanje"].items():
        print(f"  {alt:5s} isti dan {v['isti_dan']:+.3f}   alt(t)~BTC(t-1) {v['alt_t_vs_btc_t-1']:+.3f}"
              f"   BTC(t)~alt(t-1) {v['btc_t_vs_alt_t-1']:+.3f}")
    g1 = del1(r)
    res["dnevni_granger"] = g1
    df1 = pd.DataFrame(g1)
    print("\n  parov s q<0,10:")
    for (okno, L), g in df1.groupby(["okno", "L"]):
        sig = g[g["q"] < 0.10]
        print(f"   {okno:8s} L={L}: {len(sig)}/30  " +
              ", ".join(f"{a}<-{b}(b1={x:+.3f},p={pp:.3f})"
                        for a, b, x, pp in sig[["cilj", "napovednik", "b1", "p"]].itertuples(index=False)))
    print("\n  BTC -> alt, L=1, vsa okna:")
    sub = df1[(df1["napovednik"] == "BTC") & (df1["L"] == 1)]
    for alt in COINS[1:]:
        s = sub[sub["cilj"] == alt].set_index("okno")
        print(f"   {alt:5s} " + "  ".join(
            f"{o}: b1={s.loc[o,'b1']:+.3f} t={s.loc[o,'t1']:+.2f} p={s.loc[o,'p']:.3f} n={s.loc[o,'n']}"
            for o in ("vse", "nacrt", "holdout") if o in s.index and pd.notna(s.loc[o, "p"])))
    res["po_letih"] = stabilnost_po_letih(r)
    print("\n  BTC -> alt lag-1 t po letih:")
    for alt, o in res["po_letih"].items():
        print(f"   {alt:5s} " + " ".join(f"{y}:{v['t1']:+.1f}" for y, v in o.items()))
    res["tedenski"] = tedenski(p)
    print("\n  tedensko BTC -> alt:")
    for x in res["tedenski"]:
        print(f"   {x['cilj']:5s} b1={x['b1']:+.3f} t={x['t1']:+.2f} p={x['p']:.3f} n={x['n']}")

    print("=" * 78, "\n2  DOHITEVANJE OSTANKA (beta 90 d iz preteklosti)\n")
    res["dohitevanje"] = del2(r)
    for x in res["dohitevanje"]:
        print(f"   {x['alt']:5s} {x['okno']:8s} {x['test']:18s} b={x['b']:+.3f} t={x['t']:+.2f} p={x['p']:.3f} n={x['n']}")

    print("=" * 78, "\n3  URNO\n")
    rh = logret(load_hourly())
    res["urno"] = del3(rh)
    dfh = pd.DataFrame(res["urno"]["granger"])
    for L, g in dfh.groupby("L"):
        sig = g[g["q"] < 0.05].sort_values("p")
        print(f"  L={L}h: {len(sig)}/30 pomembnih (q<0,05)")
        for x in sig.itertuples():
            print(f"     {x.cilj:5s}<-{x.napovednik:5s} b1={x.b1:+.4f} t={x.t1:+.2f} R2={x.r2:.4f} n={x.n}")
    print("\n  navzkrizna korelacija alt(h) ~ BTC(h-k):")
    for alt, xc in res["urno"]["xcorr"].items():
        print(f"   {alt:5s} " + " ".join(f"{k:+d}:{v:+.3f}" for k, v in xc.items()))
    print("\n  ekonomika (bp), po urah, ko BTC v zgornjih/spodnjih 5 %:")
    for x in res["urno"]["ekonomika"]:
        print(f"   {x['alt']:5s} H={x['H']:2d}  po dvigu alt {x['po_mocnem_dvigu_BTC_alt_bp']:+6.1f}"
              f" (alt-BTC {x['po_mocnem_dvigu_BTC_alt_minus_btc_bp']:+6.1f})"
              f"  po padcu alt {x['po_mocnem_padcu_BTC_alt_bp']:+6.1f}  povprecno {x['povprecje_alt_bp']:+5.1f}")
    res["urno_pravilo"] = urno_pravilo(rh)
    print("\n  pravilo: BTC zadnja ura nad 90./99. percentilom -> alt naslednjo uro")
    for x in res["urno_pravilo"]:
        print(f"   {x['alt']:5s} q{x['prag']:.2f} poslov {x['posli']:5d} bruto {x['bruto_skupaj_%']:+7.1f}%"
              f" ({x['bruto_na_posel_bp']:+.1f} bp/posel) neto {x['neto_skupaj_%']:+8.1f}%")

    print("=" * 78, "\n4  MAKRO -> KRIPTO NASLEDNJI DAN\n")
    res["makro"] = del4(r, raw["BTC"]["volume"])
    dfm = pd.DataFrame(res["makro"])
    for okno in ("vse", "nacrt", "holdout"):
        g = dfm[dfm["okno"] == okno]
        print(f"  {okno}: pomembnih q<0,10: {int((g['q'] < 0.10).sum())}/{len(g)}")
    piv = dfm[dfm["okno"] == "vse"].pivot(index="napovednik", columns="cilj", values="t")[COINS]
    print("\n  t-statistike, celo okno:\n", piv.round(2).to_string())
    pivh = dfm[dfm["okno"] == "holdout"].pivot(index="napovednik", columns="cilj", values="t")
    print("\n  t-statistike, holdout:\n", pivh.round(2).to_string())

    print("=" * 78, "\n5  STRATEGIJA: BTC LEAN SIGNAL IN ALTI\n")
    sig, floor = signali(raw)
    res["zamik_vstopov"] = zamik_vstopov(sig)
    for alt, v in res["zamik_vstopov"].items():
        print(f"   {alt:5s} vstopov {v['vstopov']:3d}, BTC ze v BULL {v['btc_ze_v_bull']:3d},"
              f" mediana {v['mediana_dni_za_btc']} dni za BTC; xcorr stanj {v['xcorr_stanj']}")
    res["strategija"] = del5(raw, sig, floor)
    dfs = pd.DataFrame(res["strategija"])
    for okno in ("vse", "nacrt", "holdout"):
        print(f"\n  okno: {okno}")
        g = dfs[dfs["okno"] == okno]
        print(g.drop(columns="okno").to_string(index=False))

    (D / "lead_lag.json").write_text(json.dumps(res, indent=1, default=str))
    print("\nzapisano: testing/data/lead_lag.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
