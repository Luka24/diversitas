"""Test iz testing/nacrt_dva_znaka.md. Izhod: testing/data/dva_znaka.json"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

import iskanje_vstopov as I
import preverba_zgodnji_vstop as P
from diversitas.strategy import S_BULL, compute_features, run_state_machine
from hedged_motor import ROOT, ab, kandidati
from shared.warmup import trim_warmup
from zadnjih5 import DO, UTEZI, T, knjiga, plosca

F = P.FLOOR
G = [50, 60, 70, 80, 90, 100]
VAR = {"danes": (F, F, F)}                      # (samo A, samo B, oba)
for s in G:
    VAR[f"A {s}"] = (s / 100, F, s / 100)
    VAR[f"B {s}"] = (F, s / 100, s / 100)
    VAR[f"oba {s}"] = (F, F, s / 100)
    for t in G:
        if t >= s:
            VAR[f"en {s} / oba {t}"] = (s / 100, s / 100, t / 100)
        if t > s:
            VAR[f"A {s} / oba {t}"] = (s / 100, F, t / 100)


def stanja(d, bp, je_btc=False):
    full = run_state_machine(compute_features(d, None, P.B), P.B)
    full["bp"] = bp.reindex(full.index).ffill().fillna(False).astype(bool)
    full["b"] = pd.Series(kandidati(full)["H3"], index=full.index).shift(1).fillna(False).astype(bool)
    df = trim_warmup(full)
    own = (df["prev_signal_state"] == S_BULL).to_numpy()
    if je_btc:
        z = np.zeros(len(df), bool)
        return df, own, z, z
    a = I.lepljiva(df["bp"].to_numpy(bool), own, df["close"].to_numpy(float), 40, stop=-1.0)
    return df, own, a, df["b"].to_numpy(bool) & ~own


def cilj(own, a, b, v):
    return np.select([own, a & b, a, b], [1.0, v[2], v[0], v[1]], F)


def main():
    px = ab.cene()
    bp = P.btc_prev(px["BTC"])
    res = {"knjiga": {}, "leta": {}, "posli": {}, "drugi": {}, "stanja": {}, "placebo": {}}
    st = {s: stanja(d, bp, s == "BTC") for s, d in px.items()}
    okna = {"12 mes.": T("2025-12-01"), "3 leta": T("2023-12-01"), "5 let": P.OD5, "od 2017": T("2017-01-01")}
    for k, v in VAR.items():
        rk = {s: (*P.pot_cilj(x[0], cilj(*x[1:], v)), x[0]) for s, x in st.items()}
        res["knjiga"][k] = {}
        for o, od in okna.items():
            p = plosca(knjiga(rk, px, UTEZI, od, DO)[0])
            res["knjiga"][k][o] = [round(float(p["cagr"]), 1), round(float(p["maxdd"]), 1)]
        r = knjiga(rk, px, UTEZI, T("2017-01-01"), DO)[0]
        res["leta"][k] = {y: round(float(np.prod(1 + r[r.index.year == y].to_numpy()) - 1) * 100, 1) for y in range(2017, 2027)}
        res["posli"][k] = round(float(np.mean([(x[1][x[1].index >= P.OD5] > 1e-6).sum() / 5 for s, x in rk.items() if s != "BTC"])), 1)

    oos = []
    for s, d in I.cene()["oos"].items():
        try:
            oos.append((s, *stanja(d, bp)))
        except ValueError as e:
            print("izpuščen", s, e)
    acc, don = {}, {q: [] for q in ("nič", "samo A", "samo B", "oba")}
    for s, df, own, a, b in oos:
        r = df["close"].pct_change()
        for q, m in {"nič": ~own & ~a & ~b, "samo A": a & ~b, "samo B": b & ~a, "oba": a & b}.items():
            don[q].append(r.where(m).rename(s))
        pt = {k: P.pot_cilj(df, cilj(own, a, b, v)) for k, v in VAR.items()}
        for o, (od, do) in {"5 let": (P.OD5, DO), "pred 2021-12": (df.index[0], P.PRED)}.items():
            m = {k: P.met(df, *pt[k], od, do) for k in VAR}
            if m["danes"] is None:
                continue
            for k in VAR:
                for ref in ("danes", "A 50"):
                    c, c0 = m[k][0] / abs(m[k][1]), m[ref][0] / abs(m[ref][1])
                    acc.setdefault((k, ref, o), []).append((m[k][0] > m[ref][0], c > c0, m[k][1] - m[ref][1]))
    for (k, ref, o), v in acc.items():
        z = np.array(v, float)
        res["drugi"].setdefault(k, {})[f"{ref}, {o}"] = [round(100 * z[:, 0].mean()), round(100 * z[:, 1].mean()), round(float(np.median(z[:, 2])), 1), len(z)]

    rng = np.random.default_rng(1)
    ci = lambda z: [round(float(y), 2) for y in np.percentile(z, [2.5, 97.5])]
    for o, (od, do) in {"5 let": (P.OD5, DO), "pred 2021-12": (T("2018-01-01"), P.PRED)}.items():
        S, N = {}, {}
        idx = pd.date_range(od, do, freq="D")
        for q, l in don.items():
            m = pd.concat(l, axis=1).reindex(idx)
            S[q], N[q] = m.sum(axis=1).to_numpy(), m.notna().sum(axis=1).to_numpy()
        n, nb = len(idx), int(np.ceil(len(idx) / 20))
        bi = [((rng.integers(0, n, nb)[:, None] + np.arange(20)) % n).ravel()[:n] for _ in range(4000)]
        bs = {q: np.array([S[q][i].sum() / max(N[q][i].sum(), 1) for i in bi]) * 100 for q in don}
        res["stanja"][o] = {q: {"povp_%/dan": round(100 * S[q].sum() / N[q].sum(), 2), "ci": ci(bs[q]),
                                "kovanec_dni": int(N[q].sum()), "dni": int((N[q] > 0).sum())} for q in don}
        for u, w in (("oba", "samo A"), ("oba", "samo B"), ("samo A", "samo B")):
            res["stanja"][o][f"{u} − {w}"] = {"ci": ci(bs[u] - bs[w]), "p_vec": round(float((bs[u] > bs[w]).mean()), 2)}

    # placebo: zamik BTC serije oziroma serije B (po datumih, skupen za vse kovance)
    dat = bp.index
    pos = [(dat.get_indexer(df.index), df, own, b, df["close"].to_numpy(float), df["close"].pct_change().fillna(0).to_numpy()) for _, df, own, a, b in oos]
    BB = np.zeros((len(dat), len(pos)), bool)
    for j, (ix, df, own, b, c, r) in enumerate(pos):
        assert (ix >= 0).all()
        BB[ix, j] = df["b"].to_numpy(bool)

    def stat(kA, kB):
        bA = np.roll(bp.to_numpy(bool), kA)
        out = np.zeros((2, 4))
        for j, (ix, df, own, b, c, r) in enumerate(pos):
            for z, m in ((0, I.lepljiva(bA[ix], own, c, 40, stop=-1.0)), (1, np.roll(df["b"].to_numpy(bool), kB % len(ix)) & ~own)):
                o_ = ~own & ~m
                out[z] += r[m].sum(), m.sum(), r[o_].sum(), o_.sum()
        return [100 * (x[0] / x[1] - x[2] / x[3]) for x in out]

    real = stat(0, 0)
    sh = np.array([stat(k, k) for k in rng.integers(365, len(dat) - 365, 500)])
    for z, q in enumerate("AB"):
        res["placebo"][q] = {"pravi": round(real[z], 3), "mediana": round(float(np.median(sh[:, z])), 3), "p": round(float((sh[:, z] >= real[z]).mean()), 3)}
    (ROOT / "testing/data/dva_znaka.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")

    print("KNJIGA CAGR/DD | posli na alt na leto | 43: [CAGR boljši %, Calmar boljši %, mediana dDD, n]")
    for k in VAR:
        print(f"{k:18s}", " ".join(f"{c:5.1f}/{d:5.1f}" for c, d in res["knjiga"][k].values()), "|", res["posli"][k], "|", *res["drugi"][k].values())
    print("\nLETA")
    for k in ("danes", "A 50", "A 100", "B 50", "B 100", "oba 50", "oba 100", "en 50 / oba 50", "en 50 / oba 100", "A 50 / oba 100"):
        print(f"{k:18s}", *res["leta"][k].values())
    for o, x in res["stanja"].items():
        print("\nSTANJA", o)
        for q, v in x.items():
            print("  ", q, v)
    print("\nPLACEBO", res["placebo"])


if __name__ == "__main__":
    main()
