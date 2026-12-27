"""Revizija analize obresti (obresti_analiza.py). Kontrole, ki v prvem zagonu niso bile.

    python testing/scripts/obresti_revizija.py

R1  čas: pri vsakem dogodku, kje v [-10, +10 min] je največji |1 s premik| BTC
R2  luknje: delež sekund z manjkajočo ceno v [-5, +60 min]
R3  H2 samo na hold-outu (od 2025-04-01) in po obdobjih 2017-19 / 2020-22 / 2023-26
R4  robustnost H2: Spearman, brez 5 najvplivnejših dogodkov (Cook), mediana regresija
R5  hitrost proti isti uri na običajne dni (minutno, ±1..4 tedne): ali je profil
    obresti_hitrost.py posledica primerjave z mirnejšimi dopoldanskimi urami
R6  kripto in delnice: BTC r[0,60) na spremembo S&P 500 v oknu USMPD in na UST2Y skupaj
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from testing.scripts.obresti_analiza import (D, DAY, LOCI, M, S, H_, SEK, cena, dogodki, minutni,  # noqa: E402
                                             ols_hc1, r, sekundni)

res: dict = {}


def r1_r2(ev):
    print("R1/R2  čas največjega skoka in luknje (BTC, sekunde)")
    rows = []
    for _, e in ev.iterrows():
        s = sekundni("BTC", e["datum"])
        if s is None:
            continue
        t0 = e["t0"]
        idx = pd.date_range(t0 - 10 * M, t0 + 60 * M, freq="s", tz="UTC")
        raw = s.reindex(idx)
        luk = float(raw[(raw.index >= t0 - 5 * M)].isna().mean())
        lr = np.abs(np.log(raw.ffill()).diff())
        okno = lr[(lr.index >= t0 - 10 * M) & (lr.index < t0 + 10 * M)]
        tmax = (okno.idxmax() - t0).total_seconds() if okno.notna().any() else np.nan
        rows.append({"datum": e["datum"], "t_max_s": tmax, "luknje": round(luk, 3)})
    df = pd.DataFrame(rows)
    v = df["t_max_s"]
    print(f"   dogodkov {len(df)}; največji skok v [0, +120 s): {int(((v >= 0) & (v < 120)).sum())}, "
          f"pred objavo: {int((v < 0).sum())}, po 120 s: {int((v >= 120).sum())}")
    print("   največji skok pred objavo:", df[v < 0][["datum", "t_max_s"]].values.tolist())
    print(f"   luknje: mediana {df.luknje.median():.3f}, največ {df.luknje.max():.3f} ({df.loc[df.luknje.idxmax(), 'datum']})")
    print("   dogodki z > 20 % manjkajočih sekund:", df[df.luknje > 0.2][["datum", "luknje"]].values.tolist())
    res["R1R2"] = df.to_dict("records")


def r3_r4(ev):
    R = pd.read_csv(D / "okna.csv")
    Z = R.merge(ev[["datum", "skupno", "t0"]], on="datum", suffixes=("", "_e"))
    Z["t0"] = pd.to_datetime(Z["t0_e"], utc=True)
    print("\nR3  H2 po obdobjih: b (t), r[0,60 min) na skupno presenečenje")
    res["R3"] = {}
    obd = {"2017-19": (2017, 2019), "2020-22": (2020, 2022), "2023-26": (2023, 2026)}
    for c in ("BTC", "ETH", "BNB", "SOL", "LINK"):
        g = Z[Z.kovanec == c].dropna(subset=["H60", "skupno"])
        vrst = {}
        h = g[g.t0 >= LOCI]
        b, se, t, p, _ = ols_hc1(h["H60"], h[["skupno"]])
        vrst["holdout"] = (round(float(b[1]), 3), round(float(t[1]), 2), len(h))
        for ime, (a, z) in obd.items():
            m = g[(g.t0.dt.year >= a) & (g.t0.dt.year <= z)]
            if len(m) >= 8:
                b, se, t, p, _ = ols_hc1(m["H60"], m[["skupno"]])
                vrst[ime] = (round(float(b[1]), 3), round(float(t[1]), 2), len(m))
        res["R3"][c] = vrst
        print(f"   {c}: " + "  ".join(f"{k} {v[0]:+.3f} ({v[1]:+.1f}, n={v[2]})" for k, v in vrst.items()))

    print("\nR4  robustnost: Spearman, brez 5 najvplivnejših (Cook), mediana regresija")
    res["R4"] = {}
    for c in ("BTC", "ETH", "BNB", "SOL", "LINK"):
        g = Z[Z.kovanec == c].dropna(subset=["H60", "skupno"]).reset_index(drop=True)
        rho, prho = stats.spearmanr(g["skupno"], g["H60"])
        X = np.column_stack([np.ones(len(g)), g["skupno"]])
        b = np.linalg.lstsq(X, g["H60"], rcond=None)[0]
        e = g["H60"] - X @ b
        h = np.einsum("ij,jk,ik->i", X, np.linalg.inv(X.T @ X), X)
        cook = e ** 2 / (2 * (e ** 2).mean()) * h / (1 - h) ** 2
        g2 = g.drop(index=np.argsort(cook.to_numpy())[-5:])
        b2, _, t2, _, _ = ols_hc1(g2["H60"], g2[["skupno"]])
        # mediana regresija (iterativno utežena)
        y = g["H60"].to_numpy()
        bb = np.asarray(b, float).copy()
        for _ in range(200):
            w = 1 / np.maximum(np.abs(y - X @ bb), 1e-6)
            bb = np.linalg.solve((X.T * w) @ X, (X.T * w) @ y)
        izl = g.loc[np.argsort(cook.to_numpy())[-5:], "datum"].tolist()
        res["R4"][c] = {"spearman": round(float(rho), 3), "p_spearman": float(prho), "b_brez5": round(float(b2[1]), 3),
                        "t_brez5": round(float(t2[1]), 2), "b_mediana": round(float(bb[1]), 3), "izlocni": izl}
        print(f"   {c}: Spearman {rho:+.3f} (p {prho:.4f}) | brez 5 {b2[1]:+.3f} (t {t2[1]:+.2f}) | mediana {bb[1]:+.3f} | izločeni {izl}")


def r5(ev):
    print("\nR5  hitrost proti isti uri na običajne dni (BTC, minutno, mediana razmerja)")
    s = minutni("BTC")
    vsi = list(ev["t0"])
    kosi = [(0, 1), (1, 2), (2, 5), (5, 10), (10, 20), (20, 30), (30, 45), (45, 60), (60, 90), (90, 180)]
    A = []
    for _, e in ev.iterrows():
        t0 = e["t0"]
        def prof(t):
            idx = pd.date_range(t - M, t + 180 * M, freq="min", tz="UTC")
            v = s.reindex(idx)
            lr = np.abs(np.log(v).diff().to_numpy()[1:]) * 100
            return np.array([np.nanmean(lr[a:b]) for a, b in kosi])
        ev_p = prof(t0)
        pl = []
        for k in (-4, -3, -2, -1, 1, 2, 3, 4):
            t = t0 + pd.Timedelta(weeks=k)
            if any(abs(t - x) < 3 * DAY for x in vsi):
                continue
            pl.append(prof(t))
        if len(pl) >= 3:
            A.append(ev_p / np.nanmedian(np.vstack(pl), 0))
    A = np.vstack(A)
    med = np.round(np.nanmedian(A, 0), 2)
    res["R5"] = {"kosi_min": kosi, "mediana": med.tolist(), "n": len(A)}
    print("   " + "  ".join(f"{a}-{b} min: {m}" for (a, b), m in zip(kosi, med)), f"(n={len(A)})")


def r6(ev):
    print("\nR6  kripto in delnice v oknu objave")
    me = pd.ExcelFile(D / "sffed" / "USMPD.xlsx").parse("Monetary Events")
    me["datum"] = pd.to_datetime(me["Date"]).dt.strftime("%Y-%m-%d")
    R = pd.read_csv(D / "okna.csv")
    Z = R.merge(me[["datum", "SP500", "UST2Y"]], on="datum")
    Z["UST2Y"] *= 100
    # brez marca 2020: nedelja 2020-03-15 (S&P terminske −8 %, BTC +13 %) je edini dogodek z
    # obratnim predznakom delnic in kripta in sam obrne naklon; 2020-03-03 je izredna seja
    Z = Z[~Z["datum"].isin(["2020-03-03", "2020-03-15"])]
    res["R6"] = {}
    for c in ("BTC", "ETH", "SOL"):
        g = Z[Z.kovanec == c].dropna(subset=["H60", "SP500", "UST2Y"])
        b1, _, t1, _, _ = ols_hc1(g["H60"], g[["SP500"]])
        b2, _, t2, _, _ = ols_hc1(g["H60"], g[["SP500", "UST2Y"]])
        bs, _, ts, _, _ = ols_hc1(g["SP500"], g[["UST2Y"]])
        res["R6"][c] = {"n": len(g), "b_SP500": round(float(b1[1]), 3), "t_SP500": round(float(t1[1]), 2),
                        "skupaj_b_SP500": round(float(b2[1]), 3), "skupaj_t_SP500": round(float(t2[1]), 2),
                        "skupaj_b_UST2Y": round(float(b2[2]), 3), "skupaj_t_UST2Y": round(float(t2[2]), 2),
                        "SP500_na_UST2Y_b": round(float(bs[1]), 3), "SP500_na_UST2Y_t": round(float(ts[1]), 2)}
        print(f"   {c}: {res['R6'][c]}")


def r6_usklajeno(ev):
    """R6 z enakim oknom za kripto in delnice: okno USMPD Monetary Events je od 10 min pred
    izjavo do 60 min po začetku tiskovne konference (izjava +90 min), brez konference +20 min."""
    print("\nR6u  kripto in delnice, isto okno kot USMPD (brez marca 2020)")
    me = pd.read_excel(D / "sffed" / "USMPD.xlsx", sheet_name="Monetary Events")
    me["datum"] = pd.to_datetime(me["Date"]).dt.strftime("%Y-%m-%d")
    Z = ev.merge(me[["datum", "SP500", "UST2Y", "PC"]], on="datum")
    Z = Z[~Z["datum"].isin(["2020-03-03", "2020-03-15"])]
    res["R6_usklajeno"] = {}
    for c in ("BTC", "ETH", "BNB", "SOL", "LINK"):
        s = minutni(c)
        rows = []
        for _, e in Z.iterrows():
            a, b = e["t0"] - 10 * M, e["t0"] + (90 if e["PC"] == 1 else 20) * M
            if s.index[0] > a:
                continue
            pa, pb = s.asof(a), s.asof(b)
            if pd.notna(pa) and pd.notna(pb):
                rows.append((np.log(pb / pa) * 100, e["SP500"], e["UST2Y"] * 100))
        A = pd.DataFrame(rows, columns=["r", "SP500", "UST2Y"])
        b1, _, t1, _, _ = ols_hc1(A["r"], A[["SP500"]])
        b2, _, t2, _, _ = ols_hc1(A["r"], A[["SP500", "UST2Y"]])
        res["R6_usklajeno"][c] = {"n": len(A), "b_SP500": round(float(b1[1]), 4), "t_SP500": round(float(t1[1]), 2),
                                  "skupaj_b_SP500": round(float(b2[1]), 3), "skupaj_t_SP500": round(float(t2[1]), 2),
                                  "skupaj_b_UST2Y": round(float(b2[2]), 3), "skupaj_t_UST2Y": round(float(t2[2]), 2)}
        print(f"   {c}: {res['R6_usklajeno'][c]}")


def main() -> int:
    ev = dogodki()
    if "--brez-r1" not in sys.argv:
        r1_r2(ev)
    r3_r4(ev)
    r5(ev)
    r6(ev)
    r6_usklajeno(ev)
    (ROOT / "testing" / "data" / "obresti_revizija.json").write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
