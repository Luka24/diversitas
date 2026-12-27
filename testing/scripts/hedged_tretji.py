"""Tretji krog preverjanja H5. Vesolje in razlicice so zapisani PRED zagonom.

    python testing/scripts/hedged_tretji.py

1  Sirse vesolje s propadlimi kovanci (pristranskost prezivelih). Dodatni
   kovanci, izbrani vnaprej, ker so bili veliki v 2018-2021 in so vecinoma
   mocno izgubili: EOS, NEO, IOTA, ZIL, ICX, ONT, QTUM, BAT, ZEC, DASH, VET,
   XTZ, ALGO, THETA, WAVES, LUNC, FTT, COMP, MKR, SNX, YFI, SUSHI, MANA, SAND,
   AXS, CHZ, ENJ, FIL, ICP, UNI, AAVE. Kar Binance ne vrne, se izpusti.
2  Test, ki uposteva povezanost kovancev: casovni blok-bootstrap, kjer se
   ISTI dnevi prevzorcijo za vse kovance hkrati, statistika je povprecje cez
   kovance razlike Sortina (H5 - kontrola z enako izpostavljenostjo).
3  MIX: pozicija = pol po lastnem signalu + pol po BTC signalu (povprecje dveh
   signalov, kot v Goulding, Harvey, Mazzoleni). Ena razlicica, brez parametra.
4  H5 in MIX na knjigi: okna, interval, faze, provizija 0,5 %, brez najboljsega
   leta, delez 33 / 67 %.

Izhod: testing/data/hedged_tretji.json
"""
from __future__ import annotations

import json
from dataclasses import replace

import numpy as np
import pandas as pd

from faze_ciklov import datiraj
from hedged_motor import (CFG, FLOOR, HOLDOUT, ROOT, S_BULL, SVEZE, UTEZI, VAL, ab,
                          metrike, nalozi, neto, pot, sortino)
from hedged_robustnost import OOS, binom_p, boot_idx, h5_maska, oos_cene
from hedged_vstop import kontrola_enaka_izp
from diversitas.strategy import run_strategy  # noqa: E402
from shared.data_source import fetch_candles  # noqa: E402
from shared.warmup import trim_warmup  # noqa: E402

OUT = ROOT / "testing" / "data" / "hedged_tretji.json"
DIR = ROOT / "testing" / "data" / "hedged_oos"
DODATNI = ["EOS", "NEO", "IOTA", "ZIL", "ICX", "ONT", "QTUM", "BAT", "ZEC", "DASH", "VET",
           "XTZ", "ALGO", "THETA", "WAVES", "LUNC", "FTT", "COMP", "MKR", "SNX", "YFI", "SUSHI",
           "MANA", "SAND", "AXS", "CHZ", "ENJ", "FIL", "ICP", "UNI", "AAVE"]
ALTI = [s for s in UTEZI if s != "BTC"]


def dodatne_cene():
    sm = dict(CFG.symbol_map)
    for s in DODATNI:
        sm.setdefault(s, {"binance": f"{s}USDT"})
    cfg = replace(CFG, symbol_map=sm)
    out = {}
    for s in DODATNI:
        p = DIR / f"{s}.parquet"
        if p.exists():
            out[s] = pd.read_parquet(p)
            continue
        try:
            df = fetch_candles(s, "1d", bars=4000, config=cfg, prefer="binance", strict=True)
        except Exception as e:  # noqa: BLE001
            print("  ni podatkov", s, str(e)[:80])
            continue
        if df.index.tz is None:
            df.index = df.index.tz_localize("UTC")
        df = df[df.index < pd.Timestamp("2026-11-22", tz="UTC")]
        df.to_parquet(p)
        out[s] = df
    return out


def mix_pot(df, btc_bull, floor=FLOOR):
    """Pol po lastnem, pol po BTC signalu. Stopnje 1 / 0,5+floor/2 / floor."""
    own = (df["prev_signal_state"] == S_BULL).to_numpy()
    bb = btc_bull.reindex(df.index).fillna(False).shift(1, fill_value=False).to_numpy()
    cilj = np.where(own & bb, 1.0, np.where(own | bb, 0.5 + floor / 2, floor))
    r = df["close"].pct_change().fillna(0.0).to_numpy().copy()
    if "prev_close" in df.columns and pd.notna(df["prev_close"].iloc[0]):
        r[0] = df["close"].iloc[0] / df["prev_close"].iloc[0] - 1.0
    n = len(df)
    held, traded = np.empty(n), np.zeros(n)
    va, vc, lev = cilj[0], 1 - cilj[0], cilj[0]
    for i in range(n):
        if cilj[i] != lev:
            tot = va + vc
            traded[i] = abs(cilj[i] * tot - va) / tot
            va, vc, lev = cilj[i] * tot, tot - cilj[i] * tot, cilj[i]
        held[i] = va / (va + vc)
        va *= 1 + r[i]
    return pd.Series(held, index=df.index), pd.Series(traded, index=df.index)


def main() -> int:
    px, tr = nalozi()
    btc_bull = tr["BTC"]["signal_state"] == S_BULL
    res = {"vesolje_dodatno_vnaprej": DODATNI}

    # ---------- 1 in 2: sirse vesolje ----------
    raw = {**oos_cene(), **dodatne_cene()}
    coins, R = {}, {}
    for s, df_raw in raw.items():
        try:
            df = trim_warmup(run_strategy(df_raw, config=CFG).df)
        except Exception:  # noqa: BLE001
            continue
        if len(df) < 365:
            continue
        p0, t0 = pot(df, None)
        p5, t5 = pot(df, h5_maska(df, btc_bull))
        pk, tk, _ = kontrola_enaka_izp(df, float(p5.mean()))
        pm, tm = mix_pot(df, btc_bull)
        pkm, tkm, _ = kontrola_enaka_izp(df, float(pm.mean()))
        rr = {"H0": neto(df, p0, t0), "H5": neto(df, p5, t5), "K5": neto(df, pk, tk),
              "MIX": neto(df, pm, tm), "KM": neto(df, pkm, tkm)}
        R[s] = pd.DataFrame(rr)
        cena = float(df["close"].iloc[-1] / df["close"].iloc[0])
        coins[s] = {"od": str(df.index[0].date()), "dni": len(df), "cena_konec_proti_zacetku": round(cena, 2),
                    **{k: metrike(v)["sortino"] for k, v in rr.items()},
                    **{k + "_dd": metrike(v)["maxdd"] for k, v in rr.items()}}
    imena = list(coins)
    propadli = [s for s in imena if coins[s]["cena_konec_proti_zacetku"] < 0.2]
    pov = {}
    for a, b in (("H5", "H0"), ("H5", "K5"), ("MIX", "H0"), ("MIX", "KM"), ("MIX", "H5")):
        k = sum(coins[s][a] > coins[s][b] for s in imena)
        kp = sum(coins[s][a] > coins[s][b] for s in propadli)
        pov[f"{a}>{b}"] = {"vsi": f"{k}/{len(imena)}", "p_binom": round(binom_p(k, len(imena)), 4),
                           "propadli": f"{kp}/{len(propadli)}",
                           "d_mediana": round(float(np.median([coins[s][a] - coins[s][b] for s in imena])), 3)}
    res["sirse_vesolje"] = {"stevilo": len(imena), "propadli_pod_20pct": propadli, "povzetek": pov, "kovanci": coins}
    print("sirse vesolje", len(imena), "kovancev, propadlih", len(propadli))
    print(json.dumps(pov, ensure_ascii=False, indent=0))

    # skupni casovni bootstrap: isti dnevi za vse kovance
    vsi_dnevi = sorted(set().union(*[set(x.index) for x in R.values()]))
    vsi_dnevi = pd.DatetimeIndex(vsi_dnevi)
    M = {k: np.full((len(vsi_dnevi), len(imena)), np.nan) for k in ("H5", "K5", "MIX", "KM", "H0")}
    for j, s in enumerate(imena):
        pos = vsi_dnevi.get_indexer(R[s].index)
        for k in M:
            M[k][pos, j] = R[s][k].to_numpy()

    def stat(ii, a, b):
        out = []
        for j in range(len(imena)):
            x, y = M[a][ii, j], M[b][ii, j]
            ok = ~np.isnan(x)
            if ok.sum() > 200:
                out.append(sortino(x[ok]) - sortino(y[ok]))
        return float(np.mean(out))

    rng = np.random.default_rng(13)
    vsi_ii = np.arange(len(vsi_dnevi))
    res["skupni_bootstrap"] = {}
    for a, b in (("H5", "K5"), ("H5", "H0"), ("MIX", "KM"), ("MIX", "H0")):
        d0 = stat(vsi_ii, a, b)
        bs = np.array([stat(boot_idx(len(vsi_dnevi), rng), a, b) for _ in range(500)])
        res["skupni_bootstrap"][f"{a}-{b}"] = {"povp_d": round(d0, 3),
                                               "iz90": [round(float(v), 3) for v in np.percentile(bs, [5, 95])],
                                               "delez_le0": round(float((bs <= 0).mean()), 3)}
        print("skupni bootstrap", a, b, res["skupni_bootstrap"][f"{a}-{b}"])

    # ---------- 3 in 4: knjiga ----------
    idx = tr["BTC"].index
    idx = idx[idx >= tr["ETH"].index[0]]
    base = {s: pot(df, None) + (df,) for s, df in tr.items()}
    faze = [(o, d, v) for o, d, v in datiraj(tr["BTC"]["close"]) if d >= idx[0] and o <= idx[-1]]
    leta = [y for y in sorted(set(idx.year)) if (idx.year == y).sum() >= 180]
    ok = {"celo": idx, "trening": idx[idx < VAL], "validacija": idx[(idx >= VAL) & (idx < HOLDOUT)],
          "holdout": idx[idx >= HOLDOUT], "svez": idx[idx >= SVEZE]}

    def knj(rok, fee=0.3):
        old = ab.FEE
        ab.FEE = fee
        try:
            return ab.knjiga(rok, px, UTEZI, idx)
        finally:
            ab.FEE = old

    r0 = {f: knj(base, f)[0] for f in (0.3, 0.5)}
    res["knjiga"] = {}
    variante = {}
    for h in (0.33, 0.5, 0.67):
        variante[f"H5_{int(h * 100)}"] = {s: (pot(df, h5_maska(df, btc_bull), h=h) + (df,) if s in ALTI else base[s])
                                          for s, df in tr.items()}
    variante["MIX"] = {s: (mix_pot(df, btc_bull) + (df,) if s in ALTI else base[s]) for s, df in tr.items()}
    for ime, rok in variante.items():
        rv, izv = knj(rok)
        rv5, _ = knj(rok, 0.5)
        o = {on: round(sortino(rv.loc[ii].to_numpy()) - sortino(r0[0.3].loc[ii].to_numpy()), 3) for on, ii in ok.items()}
        o["ci90"] = [round(v, 3) for v in ab.ci(rv, r0[0.3])]
        o["fee_0.5"] = round(sortino(rv5.to_numpy()) - sortino(r0[0.5].to_numpy()), 3)
        dl = {y: sortino(rv[idx.year == y].to_numpy()) - sortino(r0[0.3][idx.year == y].to_numpy()) for y in leta}
        naj = max(dl, key=dl.get)
        m = idx.year != naj
        o["brez_najboljsega"] = [int(naj), round(sortino(rv[m].to_numpy()) - sortino(r0[0.3][m].to_numpy()), 3)]
        o["leta"] = {int(y): round(v, 2) for y, v in dl.items()}
        zr = zp = 0
        for od, do, vrsta in faze:
            mm = (idx >= od) & (idx <= do)
            a, b = float(np.prod(1 + rv[mm]) - 1), float(np.prod(1 + r0[0.3][mm]) - 1)
            if a > b:
                zr += vrsta == "rast"
                zp += vrsta != "rast"
        o["faze"] = f"rast {zr}/4, padec {zp}/5"
        mv = metrike(rv)
        o.update({"sortino": mv["sortino"], "cagr": mv["cagr"], "maxdd": mv["maxdd"],
                  "izpost": round(float(izv.mean()) * 100, 1)})
        o["posamezno"] = {s: [metrike(neto(tr[s], *rok[s][:2]))["sortino"], metrike(neto(tr[s], *base[s][:2]))["sortino"]]
                          for s in ALTI}
        res["knjiga"][ime] = o
        print(ime, json.dumps({k: v for k, v in o.items() if k != "posamezno"}, ensure_ascii=False))
    OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False, default=float), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
