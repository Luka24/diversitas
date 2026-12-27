"""Odziv kripta na odločitve Fed-a, po vnaprej zapisanih merilih (testing/predreg_obresti.md).

    python testing/scripts/obresti_podatki.py dogodki|presenecenja|cene   # enkrat
    python testing/scripts/obresti_analiza.py

Tolmačenja, ki jih predreg ne določa natančno (zapisano pred prvim zagonom):
  * "skupno presenečenje" za H2, H3 in skupine je sprememba UST2Y v oknu baze
    SF Fed (list Statements za okna do M30, Monetary Events za [0, 60 min)).
    UST2Y zajame oboje, odločitev in napoved naprej, in je na voljo za vse dogodke.
  * cena ob času t = zaključek zadnje sveče, ki se konča ob t ali prej.
    Sekundne sveče: dopustna razlika 5 s; minutne: 2 min; sicer manjka.
  * običajno za razmerje |r|: k = ±1..4 tedne, izločeni zamiki, ki padejo v 3
    dni okoli katerega koli dogodka.
  * H7: signal Lean na dnevni sveči z datumom (UTC) dneva objave ali dan po njem.
Vse r so log donosi v odstotkih.
"""
from __future__ import annotations

import json
import math
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "lean"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

D = ROOT / "testing" / "data" / "obresti"
OUT = ROOT / "testing" / "data" / "obresti_analiza.json"
COINS = ["BTC", "ETH", "BNB", "SOL", "LINK", "HYPE"]
SEK = ["BTC", "ETH", "BNB", "SOL", "LINK"]                 # imajo sekundne podatke
LOCI = pd.Timestamp("2025-04-01", tz="UTC")
S, M = pd.Timedelta(seconds=1), pd.Timedelta(minutes=1)
H_, DAY = pd.Timedelta(hours=1), pd.Timedelta(days=1)
rng = np.random.default_rng(11)


# ── statistika ────────────────────────────────────────────────────────────────
def bh(p):
    p = np.asarray(p, float)
    ok = ~np.isnan(p)
    out = np.full(len(p), np.nan)
    if ok.sum() == 0:
        return out
    pp = p[ok]
    n = len(pp)
    o = np.argsort(pp)
    q = pp[o] * n / np.arange(1, n + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    r = np.empty(n)
    r[o] = np.minimum(q, 1)
    out[ok] = r
    return out


def ols_hc1(y, X):
    y = np.asarray(y, float)
    X = np.column_stack([np.ones(len(y)), np.asarray(X, float)])
    n, k = X.shape
    XtXi = np.linalg.inv(X.T @ X)
    b = XtXi @ X.T @ y
    e = y - X @ b
    V = XtXi @ (X.T * e ** 2) @ X @ XtXi * n / (n - k)
    se = np.sqrt(np.diag(V))
    t = b / se
    p = 2 * stats.t.sf(np.abs(t), n - k)
    return b, se, t, p, V


def sign_perm(x, alt="greater", n=20000):
    """Test povprečja z naključnim menjavanjem predznakov (pod H0 simetrično okoli 0)."""
    x = np.asarray(x, float)
    x = x[~np.isnan(x)]
    if len(x) < 5:
        return np.nan
    m0 = x.mean()
    sg = rng.choice([-1.0, 1.0], size=(n, len(x)))
    m = (sg * x).mean(axis=1)
    if alt == "greater":
        return float((np.sum(m >= m0) + 1) / (n + 1))
    return float((np.sum(np.abs(m) >= abs(m0)) + 1) / (n + 1))


# ── podatki ───────────────────────────────────────────────────────────────────
def dogodki() -> pd.DataFrame:
    ev = pd.read_csv(D / "dogodki.csv")
    ev = ev[ev["t0_utc"].notna()].copy()
    ev["t0"] = pd.to_datetime(ev["t0_utc"], utc=True)
    izredna_sprememba = ev["izredno"] & (ev["sprememba_bt"] != 0)
    ev = ev[(~ev["izredno"]) | izredna_sprememba].copy()      # 2020-03-23 izločen po predreg
    x = pd.ExcelFile(D / "sffed" / "USMPD.xlsx")
    st = x.parse("Statements")
    me = x.parse("Monetary Events")
    for df_, suf in ((st, "_st"), (me, "_me")):
        df_["datum"] = pd.to_datetime(df_["Date"]).dt.strftime("%Y-%m-%d")
        ev = ev.merge(df_[["datum", "MP1", "UST2Y"]].rename(columns={"MP1": "MP1" + suf, "UST2Y": "UST2Y" + suf}), on="datum", how="left")
    # pot = ostanek UST2Y na MP1, dogodki 2017+
    for suf in ("_st", "_me"):
        z = ev[["MP1" + suf, "UST2Y" + suf]].dropna()
        b, *_ = ols_hc1(z["UST2Y" + suf], z[["MP1" + suf]])
        ev["pot" + suf] = ev["UST2Y" + suf] - (b[0] + b[1] * ev["MP1" + suf])
        ev["cilj" + suf] = ev["MP1" + suf]
    ev["skupno"] = ev["UST2Y_me"] * 100               # v bazičnih točkah, okno z izjavo in konferenco
    ev["skupno_st"] = ev["UST2Y_st"] * 100            # samo okno izjave (za M5, M30)
    nacrt = ev[ev["t0"] < LOCI]["skupno"].dropna()
    lo, hi = np.percentile(nacrt, [100 / 3, 200 / 3])
    ev["skupina"] = np.where(ev["skupno"] >= hi, "jastrebje", np.where(ev["skupno"] <= lo, "golobje", "kot pričakovano"))
    ev.loc[ev["skupno"].isna(), "skupina"] = "ni podatka"
    ev["napovedano"] = np.where(ev["sprememba_bt"] == 0, "", np.where(ev["MP1_me"].abs() < 0.025, "napovedano", "nenapovedano"))
    print(f"  dogodkov: {len(ev)}; meje tretjin (bt): {lo:.2f} / {hi:.2f}; brez presenečenja: {int(ev['skupno'].isna().sum())}")
    print("  primeri:", ev["primer"].value_counts().to_dict(), "| napovedano:", ev[ev.sprememba_bt != 0]["napovedano"].value_counts().to_dict())
    return ev.reset_index(drop=True)


def _beri(path: Path) -> pd.Series:
    """Samo zaključne cene, float32; datoteke imajo čas v indeksu ali v stolpcu t."""
    import pyarrow.parquet as pq
    meta = pq.ParquetFile(path).schema_arrow.pandas_metadata or {}
    if "t" in pq.ParquetFile(path).schema_arrow.names and "t" not in (meta.get("index_columns") or []):
        df = pd.read_parquet(path, columns=["t", "close"]).set_index("t")     # zapisano po kosih
    else:
        df = pd.read_parquet(path, columns=["close"])                          # čas je indeks
    s = df["close"].astype("float32")
    idx = pd.DatetimeIndex(s.index)
    s.index = (idx.tz_convert("UTC") if idx.tz is not None else idx.tz_localize("UTC")).as_unit("ns")
    return s


def minutni(c: str) -> pd.Series:
    """Zaključne cene, indeks = konec minute."""
    s = _beri(D / f"{c}_1m.parquet")
    if c in ("BTC", "ETH"):
        cb = _beri(D / f"{c}_1m_2017.parquet")      # BTC Bitstamp, ETH Coinbase
        cb = cb[cb.index < s.index[0]]
        s = pd.concat([cb, s])
    s.index = s.index + M
    return s[~s.index.duplicated()].sort_index()


def sekundni(c: str, datum: str) -> pd.Series | None:
    p = D / "s1" / f"{c}_{datum}.parquet"
    if not p.exists():
        return None
    s = pd.read_parquet(p)["close"].astype(float)
    s.index = s.index + S
    return s.sort_index()


def cena(s: pd.Series, t: pd.Timestamp, tol: pd.Timedelta) -> float:
    i = s.index.searchsorted(t, side="right") - 1
    if i < 0 or t - s.index[i] > tol:
        return np.nan
    return float(s.iloc[i])


def r(s, a, b, tol):
    pa, pb = cena(s, a, tol), cena(s, b, tol)
    return 100 * math.log(pb / pa) if pa > 0 and pb > 0 else np.nan


def okna(t0: pd.Timestamp) -> dict:
    pol = (t0 + DAY).normalize() if True else None
    pol = t0.normalize() + DAY
    return {"PRE24": (t0 - 24 * H_, t0 - 60 * M), "P60": (t0 - 60 * M, t0),
            "S1": (t0, t0 + S), "S10": (t0 + S, t0 + 10 * S), "S60": (t0 + 10 * S, t0 + 60 * S),
            "M5": (t0 + M, t0 + 5 * M), "M30": (t0 + 5 * M, t0 + 30 * M), "PK": (t0 + 30 * M, t0 + 90 * M),
            "H60": (t0, t0 + 60 * M), "DAN": (t0 + 90 * M, pol), "D1": (pol, pol + DAY),
            "D3": (pol, pol + 3 * DAY), "D7": (pol, pol + 7 * DAY), "D30": (pol, pol + 30 * DAY)}


SEKUNDNA = ("S1", "S10", "S60")


def izracun(ev: pd.DataFrame) -> pd.DataFrame:
    vsi_t0 = list(ev["t0"])
    rows = []
    for c in COINS:
        s1m = minutni(c) if c != "HYPE" else _hype()
        for _, e in ev.iterrows():
            t0 = e["t0"]
            if t0 - 40 * DAY < s1m.index[0] or t0 + 31 * DAY > s1m.index[-1] + DAY:
                if not (s1m.index[0] < t0 - 2 * DAY):
                    continue
            ss = sekundni(c, e["datum"]) if c in SEK else None
            W = okna(t0)
            rec = {"kovanec": c, "datum": e["datum"], "t0": t0}
            for w, (a, b) in W.items():
                if w in SEKUNDNA:
                    rec[w] = r(ss, a, b, 5 * S) if ss is not None else np.nan
                else:
                    rec[w] = r(s1m, a, b, 2 * M)
                # običajno (minutno), za vsa nesekundna okna
                if w not in SEKUNDNA:
                    pl = []
                    for k in (-4, -3, -2, -1, 1, 2, 3, 4):
                        sh = pd.Timedelta(weeks=k)
                        if any(abs((t0 + sh) - x) < 3 * DAY for x in vsi_t0):
                            continue
                        pl.append(r(s1m, a + sh, b + sh, 2 * M))
                    pl = np.array([x for x in pl if not np.isnan(x)])
                    rec[w + "_pl_abs"] = float(np.median(np.abs(pl))) if len(pl) >= 3 else np.nan
                    rec[w + "_pl_mean"] = float(pl.mean()) if len(pl) >= 3 else np.nan
                    if w in ("M5", "M30", "PK", "H60"):
                        rec[w + "_m"] = rec[w]
            # sekundna osnova: isto dolga okna v [-3 h, -1 h)
            if ss is not None:
                for w, L in (("S1", 1), ("S10", 9), ("S60", 50)):
                    px = ss.reindex(pd.date_range(t0 - 3 * H_, t0 + 3 * H_, freq="s", tz="UTC")).ffill()
                    vals = px.to_numpy()
                    i0 = np.arange(0, 2 * 3600, L)
                    a_ = vals[i0]
                    b_ = vals[np.minimum(i0 + L, len(vals) - 1)]
                    lr = 100 * np.log(b_ / a_)
                    lr = lr[~np.isnan(lr)]
                    rec[w + "_pl_abs"] = float(np.median(np.abs(lr))) if len(lr) > 20 else np.nan
                    rec[w + "_pl_mean_abs"] = float(np.mean(np.abs(lr))) if len(lr) > 20 else np.nan
                # hitrost t50 / t90
                px = ss.reindex(pd.date_range(t0 - 3 * H_, t0 + 60 * M, freq="s", tz="UTC")).ffill()
                px = px[px.index >= t0]
                p0 = cena(ss, t0, 5 * S)
                cum = 100 * np.log(px.to_numpy() / p0) if p0 == p0 else np.full(len(px), np.nan)
                R = cum[-1] if len(cum) else np.nan
                rec["R60s"] = R
                if R == R and abs(R) > 0:
                    f = cum / R
                    for q in (0.5, 0.9):
                        bad = np.where(~(f >= q))[0]
                        rec[f"t{int(q * 100)}"] = float(bad[-1] + 1) if len(bad) else 0.0
            rows.append(rec)
        print(f"   {c}: {sum(1 for x in rows if x['kovanec'] == c)} dogodkov", flush=True)
    return pd.DataFrame(rows)


def _hype() -> pd.Series:
    s = _beri(D / "HYPE_1m.parquet")
    s.index = s.index + M
    return s.sort_index()


# ── testi ─────────────────────────────────────────────────────────────────────
EPS = 1e-4   # 0,0001 %: dogodek ali osnova z ničelnim premikom ne izpade iz testa


def razmerje(df, w):
    """log(|r| / običajno). Sekundna okna: osnova je povprečni |r| (mediana je pogosto 0)."""
    base = df[w + "_pl_mean_abs"] if w in SEKUNDNA else df[w + "_pl_abs"]
    return np.log((np.abs(df[w]) + EPS) / (base + EPS))


def h1(R):
    rows = []
    for c in COINS:
        g = R[R.kovanec == c]
        for w in ("S1", "S10", "S60", "M5", "M30", "PK", "DAN"):
            lr = razmerje(g, w).dropna()
            if len(lr) < 5:
                continue
            rows.append({"kovanec": c, "okno": w, "n": len(lr), "mediana_razmerja": round(float(np.exp(lr.median())), 2),
                         "p": sign_perm(lr.to_numpy(), "greater"),
                         "nacrt_med": round(float(np.exp(lr[g.loc[lr.index, "t0"] < LOCI].median())), 2) if (g.loc[lr.index, "t0"] < LOCI).sum() >= 5 else None,
                         "lo_med": round(float(np.exp(lr[g.loc[lr.index, "t0"] >= LOCI].median())), 2) if (g.loc[lr.index, "t0"] >= LOCI).sum() >= 5 else None})
    df = pd.DataFrame(rows)
    df["q"] = bh(df["p"])
    return df


def reg_presenecenje(R, ev, ycol="H60", xcols=("skupno",), izloci=None):
    rows = []
    Z = R.merge(ev[["datum", "skupno", "skupno_st", "cilj_me", "pot_me", "primer"]], on="datum")
    Z["cilj"], Z["pot"] = Z["cilj_me"] * 100, Z["pot_me"] * 100
    for c in COINS:
        g = Z[(Z.kovanec == c)].dropna(subset=[ycol, *xcols])
        if izloci is not None:
            g = g[~izloci(g)]
        if len(g) < 8:
            continue
        b, se, t, p, V = ols_hc1(g[ycol], g[list(xcols)])
        rec = {"kovanec": c, "n": len(g)}
        for i, x in enumerate(xcols, 1):
            rec[f"b_{x}"], rec[f"t_{x}"], rec[f"p_{x}"] = round(float(b[i]), 4), round(float(t[i]), 2), float(p[i])
        for ime, m in (("nacrt", g.t0 < LOCI), ("lo", g.t0 >= LOCI)):
            if m.sum() >= 8:
                bb, *_ = ols_hc1(g.loc[m, ycol], g.loc[m, list(xcols)])
                rec[f"b_{xcols[0]}_{ime}"] = round(float(bb[1]), 4)
        if len(xcols) == 2:
            d = b[1] - b[2]
            sd = math.sqrt(V[1, 1] + V[2, 2] - 2 * V[1, 2])
            rec["p_razlika"] = float(2 * stats.t.sf(abs(d / sd), len(g) - 3))
        rows.append(rec)
    return pd.DataFrame(rows)


def h3(R, ev, ycol="H60"):
    Z = R.merge(ev[["datum", "skupno"]], on="datum")
    rows = []
    for c in COINS:
        g = Z[Z.kovanec == c].dropna(subset=[ycol, "skupno"])
        if len(g) < 10:
            continue
        pos = g["skupno"].clip(lower=0)
        neg = g["skupno"].clip(upper=0)
        b, se, t, p, V = ols_hc1(g[ycol], np.column_stack([pos, neg]))
        d = b[1] - b[2]
        sd = math.sqrt(V[1, 1] + V[2, 2] - 2 * V[1, 2])
        rows.append({"kovanec": c, "n": len(g), "b_pozitivno": round(float(b[1]), 4), "b_negativno": round(float(b[2]), 4),
                     "p_enakost": float(2 * stats.t.sf(abs(d / sd), len(g) - 3))})
    df = pd.DataFrame(rows)
    df["q"] = bh(df["p_enakost"]) if len(df) else []
    return df


def nenormalno(R, w, alt):
    rows = []
    for c in COINS:
        g = R[R.kovanec == c]
        x = (g[w] - g[w + "_pl_mean"]).dropna()
        if len(x) < 5:
            continue
        rows.append({"kovanec": c, "okno": w, "n": len(x), "povp_nenormalno_%": round(float(x.mean()), 3),
                     "mediana_%": round(float(x.median()), 3), "p": sign_perm(x.to_numpy(), alt),
                     "nacrt_%": round(float(x[g.loc[x.index, "t0"] < LOCI].mean()), 3),
                     "lo_%": round(float(x[g.loc[x.index, "t0"] >= LOCI].mean()), 3) if (g.loc[x.index, "t0"] >= LOCI).sum() else None})
    return rows


def h6(ev):
    """Korelacija alt(t) z BTC(t-k) na sekundah, [0, 5 min) po objavi proti [-3 h, -1 h)."""
    out = {}
    for c in [x for x in SEK if x != "BTC"]:
        po = {k: [[], []] for k in range(0, 11)}
        pred = {k: [[], []] for k in range(0, 11)}
        for _, e in ev.iterrows():
            a, b = sekundni(c, e["datum"]), sekundni("BTC", e["datum"])
            if a is None or b is None:
                continue
            t0 = e["t0"]
            idx = pd.date_range(t0 - 3 * H_, t0 + 3 * H_, freq="s", tz="UTC")
            ra = np.log(a.reindex(idx).ffill()).diff().to_numpy()
            rb = np.log(b.reindex(idx).ffill()).diff().to_numpy()
            i0 = 3 * 3600
            for k in range(0, 11):
                for rng_, dst in ((slice(i0 + 1, i0 + 300), po), (slice(1, 2 * 3600), pred)):
                    ii = np.arange(rng_.start, rng_.stop)
                    x, y = ra[ii], rb[ii - k]
                    ok = ~np.isnan(x) & ~np.isnan(y)
                    dst[k][0].append(x[ok])
                    dst[k][1].append(y[ok])
        res = {}
        for k in range(0, 11):
            x, y = np.concatenate(po[k][0]), np.concatenate(po[k][1])
            x2, y2 = np.concatenate(pred[k][0]), np.concatenate(pred[k][1])
            res[k] = {"po": round(float(np.corrcoef(x, y)[0, 1]), 3), "pred": round(float(np.corrcoef(x2, y2)[0, 1]), 3), "n_po": len(x)}
        out[c] = res
    return out


def h7(ev):
    from diversitas.config import LeanConfig
    from diversitas.strategy import S_BULL, run_strategy
    from shared.warmup import trim_warmup
    cfg = LeanConfig()
    dnevi = set()
    for t in ev["t0"]:
        dnevi.add(t.normalize())
        dnevi.add(t.normalize() + DAY)
    rows = []
    for c in ("BTC", "ETH", "SOL", "BNB", "LINK", "HYPE"):
        px = pd.read_parquet(ROOT / "testing" / "data" / "lead_lag" / f"{c}_1d.parquet")
        px.index = pd.DatetimeIndex(pd.to_datetime(px.index, utc=True)).as_unit("ns").normalize()
        df = trim_warmup(run_strategy(px, config=cfg).df)
        ch = df[df["signal_changed"]]
        f20 = 100 * np.log(df["close"].shift(-20) / df["close"])
        for t, row in ch.iterrows():
            rows.append({"kovanec": c, "datum": t, "vrsta": "vstop" if int(row["signal_state"]) == S_BULL else "izstop",
                         "fomc": t in dnevi, "f20": f20.get(t, np.nan)})
    df = pd.DataFrame(rows).dropna()
    out = []
    for v in ("vstop", "izstop"):
        g = df[df.vrsta == v]
        a, b = g[g.fomc]["f20"], g[~g.fomc]["f20"]
        p = stats.mannwhitneyu(a, b, alternative="two-sided").pvalue if len(a) >= 5 else np.nan
        out.append({"vrsta": v, "n_fomc": len(a), "n_ostali": len(b), "f20_fomc_%": round(float(a.mean()), 2) if len(a) else None,
                    "f20_ostali_%": round(float(b.mean()), 2), "p": p})
    return out, df[df.fomc].assign(datum=lambda x: x.datum.dt.strftime("%Y-%m-%d")).to_dict("records")


def h8c():
    x = pd.ExcelFile(D / "sffed" / "USMPD.xlsx").parse("Minutes")
    x["t0"] = pd.to_datetime(x["date_time"]).dt.tz_localize("America/New_York").dt.tz_convert("UTC")
    x = x[(x["t0"] >= pd.Timestamp("2017-01-01", tz="UTC"))]
    rows = []
    vsi = list(x["t0"])
    for c in COINS:
        s = minutni(c) if c != "HYPE" else _hype()
        for _, e in x.iterrows():
            t0 = e["t0"]
            if t0 < s.index[0] + 30 * DAY:
                continue
            rec = {"kovanec": c, "t0": t0, "UST2Y": e["UST2Y"] * 100}
            for w, (a, b) in (("M5", (t0, t0 + 5 * M)), ("M30", (t0 + 5 * M, t0 + 30 * M)), ("H60", (t0, t0 + 60 * M))):
                rec[w] = r(s, a, b, 2 * M)
                pl = []
                for k in (-4, -3, -2, -1, 1, 2, 3, 4):
                    sh = pd.Timedelta(weeks=k)
                    if any(abs((t0 + sh) - z) < 3 * DAY for z in vsi):
                        continue
                    pl.append(r(s, a + sh, b + sh, 2 * M))
                pl = [z for z in pl if not np.isnan(z)]
                rec[w + "_pl_abs"] = float(np.median(np.abs(pl))) if len(pl) >= 3 else np.nan
            rows.append(rec)
    Mn = pd.DataFrame(rows)
    res = []
    for c in COINS:
        g = Mn[Mn.kovanec == c]
        for w in ("M5", "M30"):
            lr = np.log(np.abs(g[w]) / g[w + "_pl_abs"]).replace([np.inf, -np.inf], np.nan).dropna()
            if len(lr) >= 5:
                res.append({"kovanec": c, "okno": w, "n": len(lr), "mediana_razmerja": round(float(np.exp(lr.median())), 2), "p": sign_perm(lr.to_numpy())})
        gg = g.dropna(subset=["H60", "UST2Y"])
        if len(gg) >= 8:
            b, se, t, p, _ = ols_hc1(gg["H60"], gg[["UST2Y"]])
            res.append({"kovanec": c, "okno": "H60~UST2Y", "n": len(gg), "b": round(float(b[1]), 4), "t": round(float(t[1]), 2), "p": float(p[1])})
    df = pd.DataFrame(res)
    df["q"] = bh(df["p"])
    return df


def po_primerih(R, ev):
    Z = R.merge(ev[["datum", "primer", "skupina", "napovedano", "sprememba_bt", "skupno", "cilj_me"]], on="datum")
    out = {}
    for kl in ("primer", "skupina", "napovedano"):
        rows = []
        for (c, k), g in Z[Z[kl] != ""].groupby(["kovanec", kl]):
            rec = {"kovanec": c, kl: k, "n": len(g)}
            for w in ("P60", "S10", "M5", "M30", "PK", "H60", "DAN", "D1", "D7", "D30"):
                if g[w].notna().sum() == 0:
                    continue
                if len(g) >= 5:
                    rec[w + "_povp"] = round(float(g[w].mean()), 3)
                    rec[w + "_med"] = round(float(g[w].median()), 3)
                    if w in ("M5", "M30", "PK"):
                        lr = razmerje(g, w).dropna()
                        rec[w + "_razm"] = round(float(np.exp(lr.median())), 2) if len(lr) else None
                else:
                    rec[w + "_posamezno"] = [round(float(v), 2) if v == v else None for v in g[w]]
            if len(g) < 5:
                rec["datumi"] = list(g["datum"])
            rows.append(rec)
        out[kl] = rows
    return out, Z


def pot_povprecna(ev):
    """Povprečna pot BTC od -60 do +120 min po primerih, minutno, v %."""
    s = minutni("BTC")
    out = {}
    for k, g in ev.groupby("primer"):
        poti = []
        for _, e in g.iterrows():
            idx = pd.date_range(e["t0"] - 60 * M, e["t0"] + 120 * M, freq="min", tz="UTC")
            p0 = cena(s, e["t0"], 2 * M)
            v = s.reindex(idx).ffill()
            if p0 == p0 and v.notna().all():
                poti.append(100 * np.log(v.to_numpy() / p0))
        if poti:
            A = np.vstack(poti)
            out[k] = {"n": len(poti), "povp": np.round(A.mean(0), 3).tolist(), "abs_povp": np.round(np.abs(A).mean(0), 3).tolist()}
    return out


def main() -> int:
    ev = dogodki()
    print("\n  izračun oken")
    R = izracun(ev)
    res = {"dogodki": ev.assign(t0=ev.t0.astype(str)).to_dict("records")}

    print("\nH1  nemir po objavi: mediana razmerja |r| proti običajnemu")
    t1 = h1(R)
    print(t1.pivot(index="kovanec", columns="okno", values="mediana_razmerja").reindex(columns=["S1", "S10", "S60", "M5", "M30", "PK", "DAN"]).to_string())
    print("   q < 0,05:", t1[t1.q < .05][["kovanec", "okno"]].values.tolist())
    res["H1"] = t1.to_dict("records")

    sp = R[R.kovanec == "BTC"][["t50", "t90", "R60s", "H60_pl_abs"]].dropna(subset=["R60s"])
    vel = sp[sp.R60s.abs() > sp.H60_pl_abs]
    res["hitrost_BTC"] = {"n": len(vel), "t50_med_s": float(vel.t50.median()), "t90_med_s": float(vel.t90.median()),
                          "t50_kvartili": vel.t50.quantile([.25, .75]).tolist(), "t90_kvartili": vel.t90.quantile([.25, .75]).tolist()}
    print("\n  hitrost BTC (dogodki z |r 60 min| nad običajnim):", res["hitrost_BTC"])
    hitr = {}
    for c in SEK:
        g = R[(R.kovanec == c)].dropna(subset=["R60s"])
        g = g[g.R60s.abs() > g.H60_pl_abs]
        hitr[c] = {"n": len(g), "t50": float(g.t50.median()), "t90": float(g.t90.median())}
    res["hitrost"] = hitr
    print("  hitrost po kovancih:", hitr)

    print("\nH2  r[0, 60 min) na skupno presenečenje (UST2Y, bt)")
    t2 = reg_presenecenje(R, ev)
    t2["q"] = bh(t2["p_skupno"])
    print(t2.to_string(index=False))
    res["H2"] = t2.to_dict("records")
    t2b = reg_presenecenje(R, ev, izloci=lambda g: (g.t0.dt.year == 2022) | ((g.t0.dt.year == 2020) & (g.t0.dt.month == 3)))
    print("   brez 2022 in marca 2020:")
    print(t2b.to_string(index=False))
    res["H2_brez_2020_2022"] = t2b.to_dict("records")
    for w, xc in (("S60", "skupno_st"), ("M5", "skupno_st"), ("M30", "skupno_st"), ("DAN", "skupno"), ("D1", "skupno")):
        tw = reg_presenecenje(R, ev, ycol=w, xcols=(xc,))
        res[f"H2_{w}"] = tw.to_dict("records")
        print(f"   okno {w}: " + ", ".join(f"{x['kovanec']} b {x['b_' + xc]:+.3f} t {x['t_' + xc]:+.2f}" for x in res[f"H2_{w}"]))

    print("\nH3  asimetrija")
    t3 = h3(R, ev)
    print(t3.to_string(index=False))
    res["H3"] = t3.to_dict("records")

    print("\nH4  odziv se ne obdrži (D7, D30 proti običajnemu)")
    t4 = pd.DataFrame(nenormalno(R, "D7", "two") + nenormalno(R, "D30", "two") + nenormalno(R, "D1", "two") + nenormalno(R, "D3", "two"))
    t4["q"] = bh(t4["p"])
    print(t4.to_string(index=False))
    res["H4"] = t4.to_dict("records")

    print("\nH5  pred objavo (PRE24, P60)")
    t5 = pd.DataFrame(nenormalno(R, "PRE24", "greater") + nenormalno(R, "P60", "two"))
    t5["q"] = bh(t5["p"])
    print(t5.to_string(index=False))
    res["H5"] = t5.to_dict("records")

    print("\nH6  alti proti BTC na sekundah po objavi")
    t6 = h6(ev)
    for c, v in t6.items():
        print(f"   {c}: " + " ".join(f"k{k}: {x['po']:+.3f}/{x['pred']:+.3f}" for k, x in v.items()))
    res["H6"] = t6

    print("\nH7  posli Lean na dan objave ali dan po njem")
    t7, sez = h7(ev)
    print(pd.DataFrame(t7).to_string(index=False))
    res["H7"] = t7
    res["H7_posli"] = sez

    print("\nH8a napovedano proti nenapovedano (samo spremembe mere)")
    Z = R.merge(ev[["datum", "napovedano"]], on="datum")
    h8a = []
    for c in COINS:
        for w in ("M5", "M30", "PK"):
            g = Z[(Z.kovanec == c) & (Z.napovedano != "")]
            a = razmerje(g[g.napovedano == "napovedano"], w).dropna()
            b = razmerje(g[g.napovedano == "nenapovedano"], w).dropna()
            rec = {"kovanec": c, "okno": w, "n_nap": len(a), "n_nenap": len(b),
                   "razm_nap": round(float(np.exp(a.median())), 2) if len(a) else None,
                   "razm_nenap": round(float(np.exp(b.median())), 2) if len(b) else None}
            rec["p"] = stats.mannwhitneyu(a, b, alternative="less").pvalue if len(a) >= 5 and len(b) >= 5 else np.nan
            h8a.append(rec)
    h8a = pd.DataFrame(h8a)
    h8a["q"] = bh(h8a["p"])
    print(h8a.to_string(index=False))
    res["H8a"] = h8a.to_dict("records")

    print("\nH8b cilj proti poti (bt), r[0, 60 min)")
    t8 = reg_presenecenje(R, ev, xcols=("cilj", "pot"))
    print(t8.to_string(index=False))
    res["H8b"] = t8.to_dict("records")

    print("\nH8c zapisniki sej")
    t8c = h8c()
    print(t8c.to_string(index=False))
    res["H8c"] = t8c.to_dict("records")

    print("\n  po primerih in skupinah")
    pp, Z = po_primerih(R, ev)
    res["po_primerih"] = pp
    for kl, rows in pp.items():
        print(f"   [{kl}]")
        for x in rows:
            if x["kovanec"] in ("BTC", "ETH", "SOL"):
                print("    ", {k: v for k, v in x.items() if k in ("kovanec", kl, "n", "H60_povp", "H60_med", "M5_razm", "DAN_povp", "D7_povp", "D30_povp", "H60_posamezno", "D7_posamezno", "datumi")})
    res["pot_BTC"] = pot_povprecna(ev)
    R.assign(t0=R.t0.astype(str)).to_csv(D / "okna.csv", index=False)
    OUT.write_text(json.dumps(res, indent=1, default=str, ensure_ascii=False), encoding="utf-8")
    print(f"\n  zapisano: {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
