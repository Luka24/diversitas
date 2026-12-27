"""Drugi nacini preverjanja kandidatov iz hedged_vstop, poleg 90 % intervala.

    python testing/scripts/hedged_robustnost.py

A  Zunaj vesolja: iste razlicice na 12 kovancih, ki pri nacrtovanju niso bili
   uporabljeni (Binance). Ce je ucinek pravi, se mora pokazati tudi tam.
B  Placebo: maska HEDGED, kroznega zamaknjena za nakljucen zamik. Ohrani
   pogostost in trajanje stanj, unici casovno povezavo s trgom. Ce prava
   razlicica ni boljsa od vecine placebov, je ucinek le "vec v trgu".
C  Test resnicnosti (White, Hansen) cez vseh 21 razlicic tega kroga: ali je
   najboljsa razlicica boljsa, kot bi pricakovali od najboljse izmed 21
   nakljucnih. Popravi za iskanje.
D  Doslednost: znakovni (binomski) test po letih in po sredstvih.
E  Rotacija altov (nova ideja):
   R1  alt sme vstopiti le, ce je razmerje alt/BTC nad svojim 75-dnevnim
       tracklinom (75 je obstojeci track_period). Izstopi nespremenjeni.
   R2  denar altov v skupnem loncu: 50 % knjige se enakomerno razdeli med alte,
       ki so v BULL. Brez novega parametra.

Izhod: testing/data/hedged_robustnost.json
"""
from __future__ import annotations

import json
from dataclasses import replace
from math import comb

import numpy as np
import pandas as pd

from hedged_motor import (CFG, FLOOR, HOLDOUT, ROOT, S_BULL, SREDSTVA, UTEZI, VAL, ab,
                          kandidati, metrike, nalozi, neto, pot, sortino)
from hedged_volt import pot_vol
from hedged_vstop import kontrola_enaka_izp
from diversitas.strategy import compute_features, run_state_machine, run_strategy  # noqa: E402
from shared.data_source import fetch_candles  # noqa: E402
from shared.indicators import highest, lowest  # noqa: E402
from shared.warmup import trim_warmup  # noqa: E402

OUT = ROOT / "testing" / "data" / "hedged_robustnost.json"
OOS_DIR = ROOT / "testing" / "data" / "hedged_oos"
OOS = ["XRP", "ADA", "DOGE", "LTC", "TRX", "ETC", "XLM", "ATOM", "DOT", "AVAX", "NEAR", "BCH"]
ALTI = [s for s in SREDSTVA if s != "BTC"]


def boot_idx(n, rng, blok=20):
    idx = np.empty(n, dtype=np.int64)
    i = 0
    while i < n:
        z = rng.integers(0, n)
        d = min(rng.geometric(1 / blok), n - i)
        idx[i:i + d] = (z + np.arange(d)) % n
        i += d
    return idx


def binom_p(k, n):
    """Enostranski: P(X >= k) pri p = 0,5."""
    return sum(comb(n, j) for j in range(k, n + 1)) / 2 ** n


def h5_maska(df, btc_bull):
    bb = btc_bull.reindex(df.index).fillna(False).to_numpy()
    return (df["signal_state"] != S_BULL).to_numpy() & bb


def oos_cene():
    OOS_DIR.mkdir(parents=True, exist_ok=True)
    sm = dict(CFG.symbol_map)
    for s in OOS:
        sm.setdefault(s, {"binance": f"{s}USDT"})
    cfg = replace(CFG, symbol_map=sm)
    out = {}
    for s in OOS:
        p = OOS_DIR / f"{s}.parquet"
        if p.exists():
            out[s] = pd.read_parquet(p)
            continue
        try:
            df = fetch_candles(s, "1d", bars=4000, config=cfg, prefer="binance", strict=True)
        except Exception as e:  # noqa: BLE001
            print("  ni podatkov", s, e)
            continue
        if df.index.tz is None:
            df.index = df.index.tz_localize("UTC")
        df = df[df.index < pd.Timestamp("2026-11-22", tz="UTC")]
        df.to_parquet(p)
        out[s] = df
    return out


def r1_strategija(df_raw, btc_raw):
    """R1: vstop le, ce je razmerje alt/BTC nad svojim 75-dnevnim tracklinom."""
    f = compute_features(df_raw, None, CFG)
    b = btc_raw["close"].reindex(f.index).ffill()
    ratio = f["close"] / b
    tl = (highest(ratio, CFG.track_period) + lowest(ratio, CFG.track_period)) / 2
    f["bull_condition"] = f["bull_condition"] & (ratio > tl).fillna(False)
    return trim_warmup(run_state_machine(f, CFG))


def knjiga_lonec(tr, px, idx, fee=ab.FEE):
    """R2: BTC rokav 50 % kot danes; 50 % altov v skupnem loncu.

    V loncu se vsak dan cilj: alti v BULL si enakomerno razdelijo lonec, alti v
    BEAR drzijo dno 5 % svojega petinskega dela. Trguje se samo, ko se spremeni
    mnozica altov v BULL; vmes drsi s ceno.
    """
    R = {s: px[s]["close"].pct_change().reindex(idx).fillna(0.0).to_numpy() for s in SREDSTVA}
    bull = {s: (tr[s]["prev_signal_state"] == S_BULL).reindex(idx).fillna(False).to_numpy() for s in ALTI}
    obst = {s: tr[s]["prev_signal_state"].reindex(idx).notna().to_numpy() for s in ALTI}
    pb, tb = pot(tr["BTC"], None)
    pb = pb.reindex(idx).fillna(0.0).to_numpy()
    tbt = tb.reindex(idx).fillna(0.0).to_numpy()
    vb_a, vb_c = 0.5 * pb[0], 0.5 * (1 - pb[0])
    hold = {s: 0.0 for s in ALTI}
    cash = 0.5
    prev_set = None
    out, izp = np.empty(len(idx)), np.empty(len(idx))
    for i in range(len(idx)):
        # BTC rokav: posel po produkcijski poti
        tot_b = vb_a + vb_c
        if tbt[i] > 0:
            t = pb[i] * tot_b
            cost = abs(t - vb_a) * fee / 100
            vb_a, vb_c = t, tot_b - t - cost
        av = [s for s in ALTI if obst[s][i]]
        cur = tuple(s for s in av if bull[s][i])
        pool = cash + sum(hold.values())
        if cur != prev_set:
            n_av = max(len(av), 1)
            tgt = {}
            for s in ALTI:
                if s not in av:
                    tgt[s] = 0.0
                elif s in cur:
                    tgt[s] = None
                else:
                    tgt[s] = pool / n_av * FLOOR
            rest = pool - sum(v for v in tgt.values() if v is not None)
            for s in cur:
                tgt[s] = rest / len(cur)
            promet = sum(abs(tgt[s] - hold[s]) for s in ALTI)
            hold = dict(tgt)
            cash = pool - sum(hold.values()) - promet * fee / 100
            prev_set = cur
        before = vb_a + vb_c + cash + sum(hold.values())
        izp[i] = (vb_a + sum(hold.values())) / before
        vb_a *= 1 + R["BTC"][i]
        for s in ALTI:
            hold[s] *= 1 + R[s][i]
        after = vb_a + vb_c + cash + sum(hold.values())
        out[i] = after / before - 1
    return pd.Series(out, index=idx), pd.Series(izp, index=idx)


def main() -> int:
    px, tr = nalozi()
    idx = tr["BTC"].index
    idx = idx[idx >= tr["ETH"].index[0]]
    btc_bull = tr["BTC"]["signal_state"] == S_BULL
    K = {s: kandidati(df) for s, df in tr.items()}
    base = {s: pot(df, None) + (df,) for s, df in tr.items()}
    r0, iz0 = ab.knjiga(base, px, UTEZI, idx)
    res = {}

    # ---------- vse razlicice kroga, za C ----------
    var = {}
    for kje, kje_s in (("alti", ALTI), ("vsi", SREDSTVA)):
        for v in ("H1", "H2", "H3", "H4"):
            for h in ((0.33, 0.5, 0.67) if kje == "alti" else (0.5,)):
                rok = {s: (pot(df, K[s][v], h=h) + (df,) if s in kje_s else base[s]) for s, df in tr.items()}
                var[f"{kje}_{v}_{int(h * 100)}"] = ab.knjiga(rok, px, UTEZI, idx)[0]
    rok5 = {s: (pot(df, h5_maska(df, btc_bull)) + (df,) if s in ALTI else base[s]) for s, df in tr.items()}
    var["H5"] = ab.knjiga(rok5, px, UTEZI, idx)[0]
    rok6 = {s: (pot(df, K[s]["H3"] & h5_maska(df, btc_bull)) + (df,) if s in ALTI else base[s]) for s, df in tr.items()}
    var["H6"] = ab.knjiga(rok6, px, UTEZI, idx)[0]
    for X in (0.5, 0.7, 0.9):
        var[f"V{int(X * 100)}"] = ab.knjiga({s: pot_vol(df, X) + (df,) for s, df in tr.items()}, px, UTEZI, idx)[0]

    # ---------- C: test resnicnosti ----------
    imena = list(var)
    x0 = r0.to_numpy()
    X = {k: v.to_numpy() for k, v in var.items()}
    d = {k: sortino(X[k]) - sortino(x0) for k in imena}
    rng = np.random.default_rng(3)
    B = 1000
    Tmax = np.empty(B)
    dstar = {k: np.empty(B) for k in imena}
    for b in range(B):
        ii = boot_idx(len(x0), rng)
        s0 = sortino(x0[ii])
        for k in imena:
            dstar[k][b] = sortino(X[k][ii]) - s0
        Tmax[b] = max(dstar[k][b] - d[k] for k in imena)
    best = max(d, key=d.get)
    res["C_resnicnost"] = {
        "stevilo_razlicic": len(imena), "najboljsa": best, "d_najboljsa": round(d[best], 3),
        "p_reality_check": round(float(np.mean(Tmax >= d[best])), 3),
        "p_posamezno": {k: round(float(np.mean(Tmax >= d[k])), 3) for k in sorted(imena, key=d.get, reverse=True)[:6]},
        "d": {k: round(v, 3) for k, v in sorted(d.items(), key=lambda t: -t[1])},
    }
    print("C", json.dumps(res["C_resnicnost"], ensure_ascii=False)[:600])

    # ---------- B: placebo ----------
    res["B_placebo"] = {}
    rng = np.random.default_rng(5)
    for ime, maske in (("H5", {s: h5_maska(tr[s], btc_bull) for s in ALTI}),
                       ("H3", {s: K[s]["H3"] for s in ALTI})):
        dejanski = sortino(var["H5" if ime == "H5" else "alti_H3_50"].to_numpy()) - sortino(x0)
        pl = []
        for _ in range(300):
            rok = dict(base)
            for s in ALTI:
                df = tr[s]
                bear = (df["signal_state"] != S_BULL).to_numpy()
                n = len(df)
                k = int(rng.integers(60, max(61, n - 60)))
                m = np.roll(maske[s], k) & bear
                rok[s] = pot(df, m) + (df,)
            pl.append(sortino(ab.knjiga(rok, px, UTEZI, idx)[0].to_numpy()) - sortino(x0))
        pl = np.array(pl)
        res["B_placebo"][ime] = {"dejanski_d": round(dejanski, 3), "placebo_povp": round(float(pl.mean()), 3),
                                 "placebo_p95": round(float(np.percentile(pl, 95)), 3),
                                 "percentil_dejanskega": round(float((pl < dejanski).mean()) * 100, 1)}
        print("B", ime, res["B_placebo"][ime])

    # ---------- D: doslednost ----------
    res["D_doslednost"] = {}
    leta = [y for y in sorted(set(idx.year)) if (idx.year == y).sum() >= 180]
    for ime in ("H5", "alti_H3_50", "V90"):
        dl = [sortino(var[ime][idx.year == y].to_numpy()) - sortino(r0[idx.year == y].to_numpy()) for y in leta]
        k = sum(v > 0 for v in dl)
        res["D_doslednost"][ime] = {"leta_pozitivna": f"{k}/{len(dl)}", "p_binom": round(binom_p(k, len(dl)), 3)}
    print("D", res["D_doslednost"])

    # ---------- A: zunaj vesolja ----------
    oc = oos_cene()
    rows = {}
    for s, raw in oc.items():
        try:
            df = trim_warmup(run_strategy(raw, config=CFG).df)
        except Exception as e:  # noqa: BLE001
            print("  preskok", s, e)
            continue
        if len(df) < 365:
            continue
        kk = kandidati(df)
        a = metrike(neto(df, *pot(df, None)))
        o = {"od": str(df.index[0].date()), "dni": len(df), "H0": a["sortino"], "H0_dd": a["maxdd"]}
        bb = btc_bull.reindex(df.index).fillna(False)
        dfb = df.copy()
        dfb["prev_signal_state"] = np.where(bb.shift(1, fill_value=False), S_BULL, 3)
        dfd = df.copy()
        dfd["prev_signal_state"] = np.where((df["prev_signal_state"] == S_BULL) | bb.shift(1, fill_value=False), S_BULL, 3)
        p5, t5 = pot(df, h5_maska(df, btc_bull))
        pk, tk, _ = kontrola_enaka_izp(df, float(p5.mean()))
        for ime, (p, t) in (("H3", pot(df, kk["H3"])), ("H5", (p5, t5)),
                            ("V90", pot_vol(df, 0.9)), ("K5", (pk, tk)),
                            ("B_btc", pot(dfb, None)), ("D_ali", pot(dfd, None))):
            r = neto(df, p, t)
            m = metrike(r)
            o[ime] = m["sortino"]
            o[ime + "_dd"] = m["maxdd"]
            if ime in ("H5", "K5"):
                o[ime + "_do2023"] = round(sortino(r[r.index < VAL].to_numpy()), 3)
                o[ime + "_od2023"] = round(sortino(r[r.index >= VAL].to_numpy()), 3)
        r0c = neto(df, *pot(df, None))
        o["H0_do2023"] = round(sortino(r0c[r0c.index < VAL].to_numpy()), 3)
        o["H0_od2023"] = round(sortino(r0c[r0c.index >= VAL].to_numpy()), 3)
        rows[s] = o
        print("A", s, o)
    sv = {}
    for ime in ("H5", "H5_do2023", "H5_od2023"):
        ref = {"H5": "K5", "H5_do2023": "K5_do2023", "H5_od2023": "K5_od2023"}[ime]
        k = sum(1 for o in rows.values() if o[ime] > o[ref])
        sv[ime + "_proti_enaki_izp"] = {"boljsi": f"{k}/{len(rows)}", "p_binom": round(binom_p(k, len(rows)), 3)}
    for ime in ("H5_do2023", "H5_od2023"):
        k = sum(1 for o in rows.values() if o[ime] > o["H0_" + ime.split("_")[1]])
        sv[ime] = {"boljsi": f"{k}/{len(rows)}", "p_binom": round(binom_p(k, len(rows)), 3)}
    for ime in ("H3", "H5", "V90", "K5", "B_btc", "D_ali"):
        k = sum(1 for o in rows.values() if o[ime] > o["H0"])
        kd = sum(1 for o in rows.values() if o[ime + "_dd"] > o["H0_dd"])
        sv[ime] = {"boljsi_sortino": f"{k}/{len(rows)}", "p_binom": round(binom_p(k, len(rows)), 3),
                   "manjsi_padec": f"{kd}/{len(rows)}",
                   "d_mediana": round(float(np.median([o[ime] - o["H0"] for o in rows.values()])), 3)}
    res["A_zunaj_vesolja"] = {"kovanci": rows, "povzetek": sv}
    print("A povzetek", sv)

    # ---------- E: rotacija ----------
    res["E_rotacija"] = {}
    tr1 = dict(tr)
    for s in ALTI:
        tr1[s] = r1_strategija(px[s], px["BTC"])
    rok1 = {s: pot(df, None) + (df,) for s, df in tr1.items()}
    r1, iz1 = ab.knjiga(rok1, px, UTEZI, idx)
    r2, iz2 = knjiga_lonec(tr, px, idx)
    ok = {"celo": idx, "validacija": idx[(idx >= VAL) & (idx < HOLDOUT)], "holdout": idx[idx >= HOLDOUT]}
    for ime, r, iz in (("R1 razmerje alt/BTC", r1, iz1), ("R2 skupni lonec", r2, iz2)):
        o = {on: round(sortino(r.loc[ii].to_numpy()) - sortino(r0.loc[ii].to_numpy()), 3) for on, ii in ok.items()}
        o["ci90"] = [round(v, 3) for v in ab.ci(r, r0)]
        m = metrike(r)
        o.update({"sortino": m["sortino"], "cagr": m["cagr"], "maxdd": m["maxdd"],
                  "izpost": round(float(iz.mean()) * 100, 1), "H0_izpost": round(float(iz0.mean()) * 100, 1)})
        k = float(iz.mean() / iz0.mean())
        o["H0_enaka_izp"] = {"cagr": metrike(r0 * k)["cagr"], "maxdd": metrike(r0 * k)["maxdd"]}
        dl = [sortino(r[idx.year == y].to_numpy()) - sortino(r0[idx.year == y].to_numpy()) for y in leta]
        o["leta_pozitivna"] = f"{sum(v > 0 for v in dl)}/{len(dl)}"
        res["E_rotacija"][ime] = o
        print("E", ime, o)

    OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False, default=float), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
