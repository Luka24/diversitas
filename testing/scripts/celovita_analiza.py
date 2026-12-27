"""Razsiritev analize vodenja: izvedeni instrumenti, objave v ZDA, razmerja med kovanci.

    python testing/scripts/celovita_podatki.py     # enkrat, zamrzne podatke
    python testing/scripts/celovita_analiza.py

Nadaljuje lead_lag.py / lead_lag_revizija.py z istimi pravili:
  * nacrt do 2025-03-31, hold-out od 2025-04-01; vzorec je "pravi" le, ce drzi v obeh
  * HAC (Newey-West) napake; Benjamini-Hochberg q po druzini testov znotraj okna
  * vsak napovednik je znan ob zaprtju dneva d (UTC), cilj je donos od d+1 naprej
  * strosek 0,30 % na stran

A  IZVEDENI INSTRUMENTI (dnevno, cilj: donos naslednji dan in naslednjih 7 dni)
   funding (lasten perp, vsota dneva in sprememba v 7 dneh), odprte pozicije
   (Bybit, sprememba 1 in 7 dni), stablecoini (sprememba 7 dni), Coinbase premija
   (raven in sprememba). Priblizek likvidacij: dan z odprtimi pozicijami v
   spodnjih 5 % dnevnih sprememb zadnjega leta.
   Prilivov v ETF-je in zgodovine likvidacij ni (glej celovita_podatki.py).
B  OBJAVE V ZDA (urno, Binance, nov 2023 - nov 2026)
   odlocitve FOMC (14:00 ET) in odprtje borze (9:30 ET); ali se kripto odzove
   v isti uri in ali premik v uri objave napove naslednje ure.
   CPI ni vkljucen: bls.gov zavrne avtomatski dostop do urnika.
C  RAZMERJA MED KOVANCI (dnevno)
   vracanje razmerja alt/BTC po velikem odmiku (z-vrednost 30 in 90 dni) in
   tedenski momentum med BTC, ETH, SOL, BNB, LINK (kupi najmocnejse).

statsmodels se v tem okolju ne naloži (scipy 1.16 / statsmodels 0.14.4), zato je
HAC regresija napisana tu; `preveri_hac()` jo primerja z rezultatom R1 iz
lead_lag_revizija.json.
"""
from __future__ import annotations

import json
import math
import sys
import warnings
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "lean"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from testing.scripts.alti_parametri2 import sortino  # noqa: E402
from testing.scripts.alti_po_btc_signalu import ci  # noqa: E402

D = ROOT / "testing" / "data"
C = D / "celovita"
LL = D / "lead_lag"
OUT = D / "celovita_analiza.json"
COINS = ["BTC", "ETH", "SOL", "BNB", "LINK"]
DESIGN_END = pd.Timestamp("2025-03-31", tz="UTC")
FEE = 0.0030
NY = ZoneInfo("America/New_York")
res: dict = {}


# ── statistika ────────────────────────────────────────────────────────────────
def nw_lags(n: int) -> int:
    return int(math.floor(4 * (n / 100) ** (2 / 9)))


def ols_hac(y: np.ndarray, X: np.ndarray, L: int | None = None) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """OLS s HAC (Bartlett) kovarianco, popravek n/(n-k), p iz normalne (kot statsmodels HAC)."""
    y = np.asarray(y, float)
    X = np.column_stack([np.ones(len(y)), np.asarray(X, float)])
    n, k = X.shape
    L = nw_lags(n) if L is None else L
    XtX_inv = np.linalg.inv(X.T @ X)
    b = XtX_inv @ X.T @ y
    u = (y - X @ b)[:, None] * X
    S = u.T @ u
    for l in range(1, L + 1):
        G = u[l:].T @ u[:-l]
        S += (1 - l / (L + 1)) * (G + G.T)
    V = XtX_inv @ S @ XtX_inv * n / (n - k)
    se = np.sqrt(np.diag(V))
    t = b / se
    p = np.array([math.erfc(abs(x) / math.sqrt(2)) for x in t])
    return b, t, p


def bh(p) -> np.ndarray:
    p = np.asarray(p, float)
    n = len(p)
    o = np.argsort(p)
    q = p[o] * n / np.arange(1, n + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    out = np.empty(n)
    out[o] = np.minimum(q, 1.0)
    return out


def preveri_hac() -> dict:
    """R1 v lead_lag_revizija.py: SPX(d-1) -> BTC(d) s kontrolo BTC(d-1), celo okno."""
    d = pd.read_pickle(D / "cene_alti.pkl")
    btc = d["BTC"]["close"]
    btc = btc[btc.index < pd.Timestamp("2026-08-30", tz="UTC")]
    r = np.log(btc).diff()
    spx = pd.read_parquet(D / "SPX.parquet").iloc[:, 0]
    spx.index = pd.to_datetime(spx.index, utc=True).normalize()
    x = np.log(spx).diff().dropna()
    x = x[x != 0]
    x.index = x.index + pd.Timedelta(days=1)
    Z = pd.concat({"y": r, "x": x, "y1": r.shift(1)}, axis=1).dropna()
    _, t, _ = ols_hac(Z["y"], Z[["x", "y1"]])
    ref = next(x for x in json.loads((D / "lead_lag_revizija.json").read_text())["R1"]
               if x["x"] == "SPX" and x["cilj"] == "BTC" and x["okno"] == "vse")
    print(f"  kontrola HAC: t = {t[1]:+.4f}, statsmodels v R1 {ref['t']:+.4f}, n {len(Z)} / {ref['n']}")
    return {"t": float(t[1]), "t_R1": ref["t"], "n": len(Z), "n_R1": ref["n"]}


def okna(idx: pd.DatetimeIndex) -> dict:
    return {"nacrt": idx <= DESIGN_END, "holdout": idx > DESIGN_END}


# ── podatki ───────────────────────────────────────────────────────────────────
def _ns(x):
    """Zamrznjene datoteke imajo indeks v ms ali ns; poenoti na ns, UTC."""
    x = x.copy()
    x.index = pd.DatetimeIndex(pd.to_datetime(x.index, utc=True)).as_unit("ns")
    return x


def dnevne() -> pd.DataFrame:
    px = {}
    for s in COINS:
        df = _ns(pd.read_parquet(LL / f"{s}_1d.parquet"))
        df.index = df.index.normalize()
        px[s] = df["close"]
    return pd.DataFrame(px)


def urne() -> pd.DataFrame:
    return pd.DataFrame({s: _ns(pd.read_parquet(LL / f"{s}_1h.parquet"))["close"] for s in COINS})


def napovedniki(px: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Vsak stolpec: vrednost, znana ob zaprtju dneva d (indeks d)."""
    idx = px.index
    out = {}
    fund, oi = {}, {}
    for s in COINS:
        f = _ns(pd.read_parquet(C / f"funding_{s}.parquet"))["rate"]
        # placilo ob t pokrije 8 h pred t; placilo ob 00:00 dneva d+1 pripada dnevu d
        dan = (f.index - pd.Timedelta(hours=1)).floor("D")
        fund[s] = f.groupby(dan).sum()
        o = _ns(pd.read_parquet(C / f"oi_{s}.parquet"))["oi"]
        # konzervativno: vrednost z oznako D velja sele ob koncu dneva D
        oi[s] = o
    fund = pd.DataFrame(fund).reindex(idx)
    oi = pd.DataFrame(oi).reindex(idx)
    out["funding"] = fund
    out["funding_sprem7"] = fund - fund.rolling(7).mean().shift(1)
    out["oi_sprem1"] = np.log(oi).diff()
    out["oi_sprem7"] = np.log(oi).diff(7)
    st = _ns(pd.read_parquet(C / "stable.parquet"))["usd"]
    st.index = st.index.normalize()
    st7 = np.log(st).diff(7).reindex(idx)
    out["stable_sprem7"] = pd.DataFrame({s: st7 for s in COINS})
    cb = px["BTC"]                                     # Coinbase BTC-USD
    bn = _ns(pd.read_parquet(C / "bn_BTC_1d.parquet"))["close"]
    bn.index = pd.to_datetime(bn.index, utc=True).normalize()
    usdt = _ns(pd.read_parquet(C / "cb_USDT-USD_1d.parquet"))["close"]
    usdt.index = pd.to_datetime(usdt.index, utc=True).normalize()
    prem = (cb / (bn.reindex(idx) * usdt.reindex(idx)) - 1).reindex(idx)
    out["cb_premija"] = pd.DataFrame({s: prem for s in COINS})
    out["cb_premija_sprem7"] = pd.DataFrame({s: prem - prem.rolling(7).mean().shift(1) for s in COINS})
    return out


# ── A  izvedeni instrumenti ──────────────────────────────────────────────────
def del_a(px: pd.DataFrame) -> dict:
    print("=" * 78, "\nA  IZVEDENI INSTRUMENTI, STABLECOINI, COINBASE PREMIJA\n")
    r = np.log(px).diff()
    nap = napovedniki(px)
    for k, v in nap.items():
        fv = v["BTC"].dropna()
        print(f"   {k:18s} od {fv.index[0].date()}  n={len(fv)}")
    rows = []
    for H in (1, 7):
        fwd = sum(r.shift(-h) for h in range(1, H + 1))
        for ime, X in nap.items():
            for s in COINS:
                Z = pd.concat({"y": fwd[s], "x": X[s], "y0": r[s]}, axis=1).dropna()
                if ime.startswith("cb_premija") or ime == "stable_sprem7":
                    pass
                for o, m in okna(Z.index).items():
                    z = Z[m]
                    if len(z) < 150:
                        continue
                    L = max(nw_lags(len(z)), 2 * H)
                    b, t, p = ols_hac(z["y"], z[["x", "y0"]], L)
                    # ekonomika: zgornja / spodnja desetina, pragovi iz preteklega leta
                    rows.append({"H": H, "napovednik": ime, "cilj": s, "okno": o, "n": len(z),
                                 "b": float(b[1]), "t": float(t[1]), "p": float(p[1])})
    df = pd.DataFrame(rows)
    df["q"] = np.nan
    for (_, _), g in df.groupby(["okno", "H"]):
        df.loc[g.index, "q"] = bh(g["p"])
    for H in (1, 7):
        for o in ("nacrt", "holdout"):
            g = df[(df.H == H) & (df.okno == o)]
            print(f"\n  H={H} d, {o}: {len(g)} testov, q<0,10: {int((g.q < .10).sum())}, "
                  f"p<0,05: {int((g.p < .05).sum())} (po naklj. ~{0.05 * len(g):.0f})")
            print(g.pivot(index="napovednik", columns="cilj", values="t")[COINS].round(2).to_string())
    # obstojnost: isti predznak in |t|>2 v obeh oknih
    pv = df.pivot_table(index=["H", "napovednik", "cilj"], columns="okno", values="t")
    obst = pv[(np.sign(pv["nacrt"]) == np.sign(pv["holdout"])) & (pv.abs().min(axis=1) > 2)]
    print("\n  |t| > 2 z istim predznakom v OBEH oknih:")
    print(obst.round(2).to_string() if len(obst) else "     nobeden")

    # decili: povprecen 7-dnevni donos, ko je napovednik v zgornji/spodnji desetini (prag iz zadnjih 365 dni)
    fwd7 = sum(r.shift(-h) for h in range(1, 8))
    dec = []
    for ime in ("funding", "oi_sprem7", "stable_sprem7", "cb_premija"):
        for s in ("BTC", "ETH", "SOL"):
            x = nap[ime][s]
            hi = x.rolling(365, min_periods=180).quantile(.9).shift(1)
            lo = x.rolling(365, min_periods=180).quantile(.1).shift(1)
            Z = pd.concat({"y": fwd7[s], "x": x, "hi": hi, "lo": lo}, axis=1).dropna()
            for o, m in okna(Z.index).items():
                z = Z[m]
                dec.append({"napovednik": ime, "cilj": s, "okno": o,
                            "vsi_%": round(float(z.y.mean() * 100), 2),
                            "zgornja10_%": round(float(z.y[z.x > z.hi].mean() * 100), 2),
                            "spodnja10_%": round(float(z.y[z.x < z.lo].mean() * 100), 2),
                            "n_zg": int((z.x > z.hi).sum()), "n_sp": int((z.x < z.lo).sum())})
    dd = pd.DataFrame(dec)
    print("\n  povprecen donos naslednjih 7 dni (%), ko je napovednik v zgornji / spodnji desetini:")
    print(dd.to_string(index=False))

    # priblizek likvidacij: odprte pozicije padejo za vec kot v 95 % dni zadnjega leta
    liq = []
    for s in COINS:
        x = nap["oi_sprem1"][s]
        prag = x.rolling(365, min_periods=180).quantile(.05).shift(1)
        dog = (x < prag) & (r[s] < 0)
        for o, m in okna(px.index).items():
            sel = dog & m
            for H in (1, 3, 7):
                fwd = sum(r[s].shift(-h) for h in range(1, H + 1))
                y = fwd[sel].dropna()
                base = fwd[m & x.notna()].dropna()
                liq.append({"cilj": s, "okno": o, "H": H, "dogodkov": len(y),
                            "po_dogodku_%": round(float(y.mean() * 100), 2),
                            "obicajno_%": round(float(base.mean() * 100), 2),
                            "t": round(float((y.mean() - base.mean()) / (y.std(ddof=1) / math.sqrt(len(y)))), 2)
                            if len(y) > 5 else None})
    ld = pd.DataFrame(liq)
    print("\n  po dnevu 'likvidacij' (OI mocno pade, cena pade): donos naslednjih H dni")
    print(ld.to_string(index=False))
    return {"testi": df.to_dict("records"), "obstojni": obst.reset_index().to_dict("records"),
            "decili": dec, "likvidacije": liq}


# ── B  objave v ZDA ──────────────────────────────────────────────────────────
def utc_ura(datum, ura_et: int, minuta: int = 0) -> pd.Timestamp:
    t = pd.Timestamp(datum).replace(hour=ura_et, minute=minuta).tz_localize(NY)
    return t.tz_convert("UTC").floor("h")


def del_b(h: pd.DataFrame) -> dict:
    print("=" * 78, "\nB  OBJAVE V ZDA, URNO\n")
    r = np.log(h).diff().dropna(how="all")
    out = {}
    # profil |r| po uri dneva (UTC) -> kje so premiki
    prof = r["BTC"].abs().groupby(r.index.hour).mean() * 100
    out["profil_ure_utc"] = {int(k): round(float(v), 3) for k, v in prof.items()}
    print("  povprecen |premik| BTC po uri (UTC, %):", " ".join(f"{k}:{v:.2f}" for k, v in prof.items()))

    # FOMC
    fomc = pd.read_csv(C / "fomc.csv")
    ev = [utc_ura(d, 14) for d in fomc.datum]
    ev = [t for t in ev if r.index[0] + pd.Timedelta(days=2) < t < r.index[-1] - pd.Timedelta(days=2)]
    print(f"\n  FOMC odlocitev v urnem oknu: {len(ev)}  ({ev[0].date()} .. {ev[-1].date()})")
    ure = r.index.hour
    rows = []
    for k in range(-3, 7):
        a = np.array([abs(r["BTC"].get(t + pd.Timedelta(hours=k), np.nan)) for t in ev])
        base = np.array([r["BTC"][(ure == (t + pd.Timedelta(hours=k)).hour) &
                                  (abs(r.index - t) > pd.Timedelta(days=3)) &
                                  (abs(r.index - t) < pd.Timedelta(days=60))].abs().median() for t in ev])
        rows.append({"ura_od_objave": k, "razmerje_|r|": round(float(np.nanmedian(a / base)), 2)})
    out["fomc_volatilnost"] = rows
    print("   |premik| BTC glede na obicajno isto uro (mediana razmerja):",
          " ".join(f"{x['ura_od_objave']:+d}h:{x['razmerje_|r|']}" for x in rows))
    # smer: ali premik v uri objave (0 in +1) napove naslednje ure?
    dirs = []
    for s in COINS:
        x = np.array([r[s].get(t, np.nan) + r[s].get(t + pd.Timedelta(hours=1), np.nan) for t in ev])
        for H in (1, 4, 12, 24):
            y = np.array([r[s].loc[t + pd.Timedelta(hours=2): t + pd.Timedelta(hours=1 + H)].sum() for t in ev])
            m = ~np.isnan(x) & ~np.isnan(y)
            c = np.corrcoef(x[m], y[m])[0, 1]
            tt = c * math.sqrt((m.sum() - 2) / (1 - c * c))
            dirs.append({"cilj": s, "H": H, "n": int(m.sum()), "korelacija": round(float(c), 3), "t": round(float(tt), 2)})
    out["fomc_smer"] = dirs
    print("   premik v 2 urah objave -> naslednjih H ur (korelacija, t):")
    print(pd.DataFrame(dirs).pivot(index="cilj", columns="H", values="t").to_string())

    # odprtje borze: US seja (9:30-16:00 ET) -> po zaprtju do 00 UTC -> Azija (00-08 UTC)
    spx = _ns(pd.read_parquet(D / "SPX.parquet").iloc[:, 0])
    spx.index = spx.index.normalize()
    dnevi = pd.date_range(r.index[0].normalize() + pd.Timedelta(days=1), r.index[-1].normalize() - pd.Timedelta(days=1), freq="B", tz="UTC")
    trg = set(spx.index)
    konec_spx = spx.index[-1]
    dnevi = [d for d in dnevi if (d in trg) or d > konec_spx]
    seja = []
    for d in dnevi:
        o = utc_ura(d.tz_localize(None), 9, 30)
        z = utc_ura(d.tz_localize(None), 16)
        polnoc = d + pd.Timedelta(days=1)
        rec = {"dan": d}
        for s in COINS:
            rr = r[s]
            rec[f"{s}_seja"] = rr.loc[o: z - pd.Timedelta(hours=1)].sum()
            rec[f"{s}_po"] = rr.loc[z: polnoc - pd.Timedelta(hours=1)].sum()
            rec[f"{s}_azija"] = rr.loc[polnoc: polnoc + pd.Timedelta(hours=7)].sum()
            rec[f"{s}_pred"] = rr.loc[d: o - pd.Timedelta(hours=1)].sum()
        seja.append(rec)
    S = pd.DataFrame(seja).set_index("dan")
    rows = []
    for s in COINS:
        for cilj in ("po", "azija"):
            Z = S[[f"{s}_seja", f"{s}_{cilj}"]].dropna()
            for o, m in okna(Z.index).items():
                z = Z[m]
                b, t, p = ols_hac(z.iloc[:, 1], z.iloc[:, [0]])
                rows.append({"cilj": s, "kaj": cilj, "okno": o, "n": len(z), "b": float(b[1]), "t": float(t[1]), "p": float(p[1])})
    sd = pd.DataFrame(rows)
    sd["q"] = np.nan
    for _, g in sd.groupby("okno"):
        sd.loc[g.index, "q"] = bh(g["p"])
    out["seja"] = sd.to_dict("records")
    print(f"\n  ameriska seja ({len(S)} dni) -> po zaprtju do 1.00 / naslednja azijska seja: t-statistike")
    print(sd.pivot_table(index=["kaj", "cilj"], columns="okno", values="t").round(2).to_string())
    # delez dnevnega gibanja (varianca) po delih dneva, BTC
    var = {k: float((S[f"BTC_{k}"] ** 2).mean()) for k in ("pred", "seja", "po")}
    tot = sum(var.values())
    out["delez_variance"] = {k: round(v / tot * 100, 1) for k, v in var.items()}
    print("  delez kvadrata premika BTC na delovni dan: ", out["delez_variance"])
    return out


# ── C  razmerja med kovanci ─────────────────────────────────────────────────
def del_c(px: pd.DataFrame) -> dict:
    print("=" * 78, "\nC  RAZMERJA MED KOVANCI\n")
    r = np.log(px).diff()
    out = {"vracanje": [], "momentum": {}}
    rows = []
    for alt in ("ETH", "SOL", "BNB", "LINK"):
        ratio = np.log(px[alt] / px["BTC"])
        rr = ratio.diff()
        fwd7 = sum(rr.shift(-h) for h in range(1, 8))
        for N in (30, 90):
            z = (ratio - ratio.rolling(N).mean()) / ratio.rolling(N).std()
            Z = pd.concat({"y": fwd7, "z": z}, axis=1).dropna()
            for o, m in okna(Z.index).items():
                zz = Z[m]
                b, t, p = ols_hac(zz["y"], zz[["z"]], max(nw_lags(len(zz)), 14))
                lo, hi = zz.y[zz.z < -2], zz.y[zz.z > 2]
                rows.append({"alt": alt, "N": N, "okno": o, "n": len(zz), "b": float(b[1]), "t": float(t[1]), "p": float(p[1]),
                             "po_z<-2_%": round(float(lo.mean() * 100), 2), "n_z<-2": len(lo),
                             "po_z>2_%": round(float(hi.mean() * 100), 2), "n_z>2": len(hi),
                             "vsi_%": round(float(zz.y.mean() * 100), 2)})
    vd = pd.DataFrame(rows)
    vd["q"] = np.nan
    for _, g in vd.groupby("okno"):
        vd.loc[g.index, "q"] = bh(g["p"])
    out["vracanje"] = vd.to_dict("records")
    print("  razmerje alt/BTC: naslednjih 7 dni glede na z-vrednost odmika (b<0 = vracanje)")
    print(vd.round(3).to_string(index=False))
    print("  zamenjava BTC -> alt in nazaj stane 4 x 0,30 % = 1,2 %")

    # tedenski momentum
    nedelje = px.index[px.index.dayofweek == 6]
    zac = px[COINS].dropna().index[0]
    nedelje = nedelje[nedelje >= zac + pd.Timedelta(weeks=13)]
    dr = px[COINS].pct_change()
    for L in (1, 4, 12):
        for top in (1, 2):
            w_prev = pd.Series(0.0, index=COINS)
            ser = []
            for i, t in enumerate(nedelje[:-1]):
                pretekl = px.loc[t, COINS] / px.loc[t - pd.Timedelta(weeks=L), COINS] - 1
                izbr = pretekl.sort_values(ascending=False).index[:top]
                w = pd.Series(0.0, index=COINS)
                w[izbr] = 1.0 / top
                strosek = float((w - w_prev).abs().sum()) * FEE
                dnevi = dr.loc[t + pd.Timedelta(days=1): nedelje[i + 1], COINS]
                vrednost = (1 + dnevi).cumprod()
                v = (vrednost * w).sum(axis=1)
                rd = v.pct_change().fillna(v.iloc[0] - 1)
                rd.iloc[0] -= strosek
                ser.append(rd)
                w_prev = (w * vrednost.iloc[-1]) / float((w * vrednost.iloc[-1]).sum())
            out["momentum"][f"L{L}_top{top}"] = pd.concat(ser)
    # primerjava: enakomerno vseh 5, tedensko uravnavanje
    w_prev = pd.Series(0.0, index=COINS)
    ser = []
    for i, t in enumerate(nedelje[:-1]):
        w = pd.Series(0.2, index=COINS)
        strosek = float((w - w_prev).abs().sum()) * FEE
        dnevi = dr.loc[t + pd.Timedelta(days=1): nedelje[i + 1], COINS]
        vrednost = (1 + dnevi).cumprod()
        v = (vrednost * w).sum(axis=1)
        rd = v.pct_change().fillna(v.iloc[0] - 1)
        rd.iloc[0] -= strosek
        ser.append(rd)
        w_prev = (w * vrednost.iloc[-1]) / float((w * vrednost.iloc[-1]).sum())
    eq = pd.concat(ser)
    btc = dr["BTC"].reindex(eq.index)
    print(f"\n  tedenski momentum, {eq.index[0].date()} -> {eq.index[-1].date()}; primerjava: enakomerno 5 kovancev in samo BTC")
    mrows = []
    for ime, s in list(out["momentum"].items()) + [("enakomerno", eq), ("samo BTC", btc)]:
        for o, m in okna(s.index).items():
            x = s[m]
            e = (1 + x).cumprod()
            dd = float((e / e.cummax() - 1).min() * 100)
            row = {"ime": ime, "okno": o, "sortino": round(sortino(x.to_numpy()), 3),
                   "letno_%": round(float(e.iloc[-1] ** (365 / len(x)) - 1) * 100, 1), "maxdd_%": round(dd, 1)}
            if ime.startswith("L"):
                d_, lo_, hi_ = ci(x, eq[m])
                row["d_proti_enak"] = [round(d_, 3), round(lo_, 3), round(hi_, 3)]
            mrows.append(row)
    md = pd.DataFrame(mrows)
    print(md.to_string(index=False))
    out["momentum"] = mrows
    return out


def main() -> int:
    res["kontrola_hac"] = preveri_hac()
    px = dnevne()
    print(f"  dnevne cene {px.index[0].date()} -> {px.index[-1].date()}\n")
    res["A"] = del_a(px)
    res["B"] = del_b(urne())
    res["C"] = del_c(px)
    OUT.write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    print(f"\n  zapisano: {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
