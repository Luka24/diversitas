"""Testi negotovosti za HEDGED »BTC že v trendu« (testing/nacrt_negotovost.md, brez vol).

    python testing/scripts/negotovost_hedged.py [--poti N]

Kandidati: danes (K0), BTC že v trendu 25 % (H25), 50 % (H50). Vse s produkcijsko
kodo (run_strategy, position, traded_fraction), brez MIX in brez ciljanja
volatilnosti. Izhod: testing/data/negotovost_hedged.json
"""
from __future__ import annotations

import argparse
import itertools
import json
import math
import time
from dataclasses import replace

import numpy as np
import pandas as pd

import zadnjih5
from hedged_motor import ROOT, S_BULL, ab
from hedged_robustnost import boot_idx, oos_cene
from hedged_tretji import dodatne_cene
from zadnjih5 import DO, OD, POL, UTEZI, T, calmar, knjiga, plosca
from diversitas.config import LeanConfig  # noqa: E402
from diversitas.strategy import position, run_strategy, traded_fraction  # noqa: E402
from shared.warmup import trim_warmup  # noqa: E402

OUT = ROOT / "testing" / "data" / "negotovost_hedged.json"
BASE = replace(LeanConfig(), alt_btc_mix=False, use_vol_sizing=False, alt_btc_hedged=True)
K0 = replace(BASE, alt_btc_hedged=False)
PCT = [25, 33, 50, 67, 75, 100]
KAND = {"danes": K0, "H25": replace(BASE, hedged_pct=25.0), "H50": replace(BASE, hedged_pct=50.0)}
START = T("2017-01-01")


def sleeves(px, cfgs, btc):
    """{cfg_name: {sym: (pos, trd, df)}} z enim zagonom signala na sredstvo."""
    out = {k: {} for k in cfgs}
    for s, d in px.items():
        df = trim_warmup(run_strategy(d, btc_daily=None if s == "BTC" else btc, config=BASE).df)
        for k, c in cfgs.items():
            out[k][s] = (position(df, c), traded_fraction(df, c), df)
    return out


def met(r):
    p = plosca(r)
    return {"konec": round(float(np.prod(1 + r)) * 10000), "cagr": float(p["cagr"]), "maxdd": float(p["maxdd"]),
            "calmar": float(p["calmar"])}


def book_ret(rok, px, od, do, fee=0.30, delay=0):
    if delay:
        rok = {s: (p.shift(delay).bfill(), t.shift(delay).fillna(0.0), df) for s, (p, t, df) in rok.items()}
    old = zadnjih5.FEE
    zadnjih5.FEE = fee
    try:
        r, iz = knjiga(rok, px, UTEZI, od, do)
    finally:
        zadnjih5.FEE = old
    return r, iz


def sleeve_ret(pos, trd, df, fee=0.30):
    ret = df["close"].pct_change().fillna(0.0)
    return pos * ret - trd * fee / 100.0


# ------------------------------------------------------------------ test 1
def mehanizem(px_all, btc_sig):
    """Ali alti še sledijo BTC: po vstopu BTC, ali alt vstopi v 60 dneh, zamik, donos vmes."""
    bs = btc_sig
    entries = bs.index[(bs == S_BULL) & (bs.shift(1) != S_BULL)]
    rows = []
    for s, df in px_all.items():
        if s == "BTC":
            continue
        sig = df["signal_state"]
        for e in entries:
            if e not in sig.index or e < sig.index[0] + pd.Timedelta(days=30):
                continue
            if sig.loc[e] == S_BULL:
                continue
            win = sig.loc[e:e + pd.Timedelta(days=60)]
            btc_win = bs.loc[e:e + pd.Timedelta(days=60)]
            hit = win.index[(win == S_BULL).to_numpy()]
            ok = len(hit) > 0
            end = hit[0] if ok else win.index[-1]
            r = float(df["close"].loc[end] / df["close"].loc[e] - 1) if end in df.index else np.nan
            rows.append({"alt": s, "datum": e, "leto": e.year, "sledi": ok,
                         "zamik": (end - e).days if ok else None, "donos": r})
    t = pd.DataFrame(rows)
    obd = {"2017–19": (2017, 2019), "2020–21": (2020, 2021), "2022–23": (2022, 2023), "2024–26": (2024, 2026)}
    out = {}
    for nm, (a, b) in obd.items():
        x = t[(t["leto"] >= a) & (t["leto"] <= b)]
        if len(x) == 0:
            continue
        out[nm] = {"primerov": int(len(x)), "sledi_pct": round(float(x["sledi"].mean()) * 100, 1),
                   "zamik_med": float(x.loc[x["sledi"], "zamik"].median()) if x["sledi"].any() else None,
                   "donos_med_pct": round(float(x["donos"].median()) * 100, 1),
                   "donos_ko_sledi_med_pct": round(float(x.loc[x["sledi"], "donos"].median()) * 100, 1) if x["sledi"].any() else None}
    return out


# ------------------------------------------------------------------ test 2
def kovanci(raw, btc):
    per = {}
    for s, d in raw.items():
        try:
            df = trim_warmup(run_strategy(d, btc_daily=btc, config=BASE).df)
        except Exception:  # noqa: BLE001
            continue
        if len(df) < 365:
            continue
        r0p, r0t = position(df, K0), traded_fraction(df, K0)
        bull = (df["prev_signal_state"] == S_BULL)
        per[s] = {"df": df, "danes": sleeve_ret(r0p, r0t, df)}
        izp0 = float(r0p.mean())
        for k in ("H25", "H50"):
            c = KAND[k]
            p, t = position(df, c), traded_fraction(df, c)
            per[s][k] = sleeve_ret(p, t, df)
            share_bear = max(1e-6, 1 - float(bull.mean()))
            fl = min(0.9, 0.05 + (float(p.mean()) - izp0) / share_bear)
            kc = replace(K0, bear_alloc_pct=fl * 100)
            per[s][k + "_kontrola"] = sleeve_ret(position(df, kc), traded_fraction(df, kc), df)
    return per


def kovanci_povzetek(per, od, rng, nboot=1000):
    imena = [s for s, v in per.items() if v["df"].index[0] <= od]
    res = {"kovancev": len(imena)}
    idx = None
    for s in imena:
        i = per[s]["danes"].index
        i = i[(i >= od) & (i <= DO)]
        idx = i if idx is None else idx.intersection(i)
    M = {k: np.column_stack([per[s][k].reindex(idx).fillna(0.0).to_numpy() for s in imena])
         for k in ("danes", "H25", "H50", "H25_kontrola", "H50_kontrola")}

    def cal_cols(X):
        eq = np.cumprod(1 + X, axis=0)
        dd = (eq / np.maximum.accumulate(eq, axis=0) - 1).min(axis=0)
        cagr = eq[-1] ** (365 / X.shape[0]) - 1
        return np.where(dd < 0, cagr / np.abs(dd), np.nan)

    for k in ("H25", "H50"):
        for ref in ("danes", k + "_kontrola"):
            d = cal_cols(M[k]) - cal_cols(M[ref])
            bs = []
            for _ in range(nboot):
                ii = boot_idx(len(idx), rng)
                bs.append(np.nanmean(cal_cols(M[k][ii]) - cal_cols(M[ref][ii])))
            bs = np.array(bs)
            res[f"{k} proti {'danes' if ref == 'danes' else 'kontroli'}"] = {
                "boljsi": f"{int(np.sum(d > 0))}/{int(np.sum(np.isfinite(d)))}",
                "povprecje": round(float(np.nanmean(d)), 3),
                "mediana": round(float(np.nanmedian(d)), 3),
                "iz90": [round(float(np.percentile(bs, 5)), 3), round(float(np.percentile(bs, 95)), 3)],
                "P_pozitivno": round(float((bs > 0).mean()), 3)}
    return res


# ------------------------------------------------------------------ test 3
def sinteticne(px, poti, rng, blok=20, leta=5):
    syms = ["BTC", "ETH", "BNB", "LINK"]
    w = {"BTC": 0.5, "ETH": 0.5 / 3, "BNB": 0.5 / 3, "LINK": 0.5 / 3}
    idx = px["BTC"].index
    for s in syms:
        idx = idx.intersection(px[s].index)
    rel = {}
    for s in syms:
        d = px[s].reindex(idx)
        pc = d["close"].shift(1)
        rel[s] = np.column_stack([(d[c] / pc).to_numpy() for c in ("open", "high", "low", "close")])[1:]
        rel[s + "_v"] = d["volume"].to_numpy()[1:]
    n_src = len(idx) - 1
    n = 365 * (leta + 1)
    p_new = 1.0 / blok
    out = {k: [] for k in KAND}
    for _ in range(poti):
        ii = np.empty(n, int)
        j = rng.integers(n_src)
        for t in range(n):
            if t > 0 and rng.random() < p_new:
                j = rng.integers(n_src)
            else:
                j = (j + 1) % n_src if t > 0 else j
            ii[t] = j
        dates = pd.date_range("2000-01-01", periods=n, freq="D", tz="UTC")
        bars = {}
        for s in syms:
            r = rel[s][ii]
            close = 100.0 * np.cumprod(r[:, 3])
            prev = np.r_[100.0, close[:-1]]
            o, h, l_ = prev * r[:, 0], prev * r[:, 1], prev * r[:, 2]
            h = np.maximum.reduce([h, o, close])
            l_ = np.minimum.reduce([l_, o, close])
            bars[s] = pd.DataFrame({"open": o, "high": h, "low": l_, "close": close, "volume": rel[s + "_v"][ii]}, index=dates)
        ev0 = dates[365]
        vals = {k: 0.0 for k in KAND}
        sl = {}
        for s in syms:
            df = trim_warmup(run_strategy(bars[s], btc_daily=None if s == "BTC" else bars["BTC"], config=BASE).df)
            df = df[df.index >= ev0]
            ret = df["close"].pct_change().fillna(0.0)
            for k, c in KAND.items():
                pos, trd = position(df, c), traded_fraction(df, c)
                sl.setdefault(k, []).append(w[s] * (1 + pos * ret - trd * 0.003).cumprod())
        for k in KAND:
            eq = sum(sl[k]).to_numpy()
            dd = (eq / np.maximum.accumulate(eq) - 1).min()
            cagr = eq[-1] ** (365 / len(eq)) - 1
            out[k].append((cagr * 100, dd * 100, cagr / abs(dd) if dd < 0 else np.nan))
    A = {k: np.array(v) for k, v in out.items()}
    res = {"poti": poti, "blok": blok, "sredstva": "BTC 50 %, ETH/BNB/LINK po 16,7 %"}
    for k in ("H25", "H50"):
        dc = A[k][:, 0] - A["danes"][:, 0]
        dd = A[k][:, 1] - A["danes"][:, 1]
        dcal = A[k][:, 2] - A["danes"][:, 2]
        res[k] = {"vec_donosa_delez": round(float((dc > 0).mean()) * 100, 1),
                  "plitvejsi_padec_delez": round(float((dd > 0).mean()) * 100, 1),
                  "boljsi_calmar_delez": round(float((dcal > 0).mean()) * 100, 1),
                  "donos_razlika_med": round(float(np.median(dc)), 2),
                  "padec_razlika_med": round(float(np.median(dd)), 2),
                  "padec_razlika_5pct_rep": round(float(np.percentile(dd, 5)), 2),
                  "donos_razlika_5pct_rep": round(float(np.percentile(dc, 5)), 2)}
    res["danes_med"] = {"cagr": round(float(np.median(A["danes"][:, 0])), 1), "maxdd": round(float(np.median(A["danes"][:, 1])), 1)}
    return res


# ------------------------------------------------------------------ test 6
def pbo_cscv(R, n_blokov=16, n_komb=2000, rng=None):
    """R: dni x razlicice. Delez kombinacij, kjer je zmagovalec ucnega dela v testnem pod mediano."""
    n = R.shape[0] // n_blokov * n_blokov
    B = np.array_split(np.arange(n), n_blokov)
    komb = list(itertools.combinations(range(n_blokov), n_blokov // 2))
    if len(komb) > n_komb:
        komb = [komb[i] for i in rng.choice(len(komb), n_komb, replace=False)]
    slabo = 0
    for c in komb:
        tr = np.concatenate([B[i] for i in c])
        te = np.concatenate([B[i] for i in range(n_blokov) if i not in c])
        f = lambda X: X.mean(0) / (X.std(0) + 1e-12)  # noqa: E731
        best = int(np.argmax(f(R[tr])))
        rank = (f(R[te]) < f(R[te])[best]).sum() / (R.shape[1] - 1)
        slabo += rank < 0.5
    return round(slabo / len(komb), 3)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--poti", type=int, default=300)
    a = ap.parse_args()
    rng = np.random.default_rng(7)
    t0 = time.time()
    px = ab.cene()
    btc = px["BTC"]
    res = {}

    # knjiga, vse nastavitve
    cfgs = {"danes": K0} | {f"H{p}": replace(BASE, hedged_pct=float(p)) for p in PCT}
    rok = sleeves(px, cfgs, btc)
    okna = {"od 2017": START, "zadnjih 5 let": OD, "zadnji 2,5 leti": POL}
    res["knjiga"] = {k: {o: met(book_ret(rok[k], px, od, DO)[0]) for o, od in okna.items()} for k in cfgs}
    print("knjiga ok", round(time.time() - t0))

    # test 1
    sig = {s: v[2] for s, v in rok["danes"].items()}
    raw = {**oos_cene(), **dodatne_cene()}
    for s, d in raw.items():
        try:
            sig[s] = trim_warmup(run_strategy(d, config=K0).df)
        except Exception:  # noqa: BLE001
            pass
    res["mehanizem"] = mehanizem(sig, rok["danes"]["BTC"][2]["signal_state"])
    print("mehanizem ok", round(time.time() - t0))

    # test 2
    per = kovanci(raw, btc)
    res["kovanci_5let"] = kovanci_povzetek(per, OD, rng)
    res["kovanci_od2019"] = kovanci_povzetek(per, T("2019-06-01"), rng)
    print("kovanci ok", round(time.time() - t0))

    # test 5: drseca okna
    st = {}
    starts = pd.date_range(START, DO - pd.Timedelta(days=730), freq="QS", tz="UTC")
    for k in ("H25", "H50"):
        bc = bd = 0
        for s0 in starts:
            e = s0 + pd.Timedelta(days=730)
            a0, a1 = met(book_ret(rok["danes"], px, s0, e)[0]), met(book_ret(rok[k], px, s0, e)[0])
            bc += a1["calmar"] >= a0["calmar"]
            bd += a1["maxdd"] >= a0["maxdd"]
        st[k] = {"oken": len(starts), "boljsi_calmar": int(bc), "ne_globlji_padec": int(bd)}
    res["drseca_okna"] = st

    # test 6
    R = np.column_stack([book_ret(rok[k], px, START, DO)[0].to_numpy() for k in cfgs])
    res["pbo_cscv"] = pbo_cscv(R, rng=rng)
    imena = [k for k in cfgs if k != "danes"]
    X0 = R[:, 0]
    d = {k: calmar(R[:, i + 1]) - calmar(X0) for i, k in enumerate(imena)}
    Tm = []
    for _ in range(1000):
        ii = boot_idx(len(X0), rng)
        f0 = calmar(X0[ii])
        Tm.append(max(calmar(R[ii, i + 1]) - f0 - d[k] for i, k in enumerate(imena)))
    best = max(d, key=d.get)
    res["test_resnicnosti"] = {"najboljsa": best, "d_calmar": round(float(d[best]), 3),
                               "p": round(float((np.array(Tm) >= d[best]).mean()), 3)}
    print("pbo ok", round(time.time() - t0))

    # test 7: stroski, zamik, posli
    s7 = {}
    for k in ("danes", "H25", "H50"):
        s7[k] = {f"provizija {f}": met(book_ret(rok[k], px, OD, DO, fee=f)[0]) for f in (0.3, 0.5, 1.0)}
        s7[k]["izvedba dan kasneje"] = met(book_ret(rok[k], px, OD, DO, delay=1)[0])
        s7[k]["posli_na_kovanec_na_leto"] = {
            s: round(int((v[1][(v[1].index >= OD)] > 1e-6).sum()) / (len(v[1][v[1].index >= OD]) / 365), 1)
            for s, v in rok[k].items()}
    res["stroski"] = s7

    # test 3
    res["sinteticne"] = sinteticne(px, a.poti, rng)
    print("sinteticne ok", round(time.time() - t0))

    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items()}, ensure_ascii=False, indent=1, default=float)[:12000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
