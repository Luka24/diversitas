"""Test iz testing/nacrt_izhod_zlom.md. Izhod: testing/data/izhod_zlom.json"""
import json
from dataclasses import replace

import numpy as np
import pandas as pd

import dva_znaka as D
import iskanje_vstopov as I
import preverba_zgodnji_vstop as P
from hedged_motor import ROOT, ab
from zadnjih5 import DO, UTEZI, T, knjiga, plosca
import diversitas.strategy as S

F = P.FLOOR
S._levels = lambda df, cfg: df["lvl"].to_numpy(float)
px, oos = ab.cene(), I.cene()["oos"]
bp = P.btc_prev(px["BTC"])
fb = S.compute_features(px["BTC"], None, P.B)
vc = lambda m: m.shift(1).fillna(False).astype(bool)              # včerajšnji zaključek


def zlom(dni, pas):
    pod = fb["close"] < fb["trackline"] * (1 - pas / 100)
    return vc(pod.astype(int).rolling(dni).sum() >= dni)


BX = {f"zlom {d}d/{p}%": zlom(d, p) for d, p in ((3, 3), (1, 3), (2, 3), (5, 3), (3, 0), (3, 5))}
BX["BTC pod MA50"] = vc(fb["close"] < fb["close"].rolling(50).mean())
BC = fb["close"].shift(1)


def maska(o, own, dni, izhod):
    btc, c, n = o["btc"], o["c"], o["n"]
    out = np.zeros(n, bool); i = 0
    while i < n:
        if not (btc[i] and not own[i] and (i == 0 or not btc[i - 1])):
            i += 1; continue
        j, p0, vrh = i, c[i - 1] if i else c[i], 0.
        while j < n and j - i < dni and not own[j]:
            vrh = max(vrh, o["bc"][j])
            if j > i and any((k in o["x"] and o["x"][k][j]) or (k == "BTC izstop" and not btc[j]) or (k == "alt zlom" and o["az"][j])
                   or (k.startswith("BTC vrh") and o["bc"][j] / vrh - 1 <= -int(k.split()[-1]) / 100)
                   or (k.startswith("izguba") and c[j - 1] / p0 - 1 <= -int(k.split()[-1]) / 100) for k in izhod):
                break
            out[j] = True; j += 1
        i = max(j, i + 1)
    return out


Z = "zlom 3d/3%"
# ime: (delež, dni, izhodi, V)
V = {"brez hedged": (F, 0, (), 90), "OSNOVA": (.75, 40, (), 90), "ZLOM": (.75, 40, (Z,), 90)}
for k in list(BX)[1:] + ["BTC izstop", "alt zlom", "BTC vrh 10", "BTC vrh 15", "BTC vrh 20", "izguba 10", "izguba 15", "izguba 20", "izguba 25"]:
    V[k] = (.75, 40, (k,), 90)
V["zlom BTC ali alta"] = (.75, 40, (Z, "alt zlom"), 90)
for s, d, v in [(.5, 40, 90), (1., 40, 90), (.75, 20, 90), (.75, 30, 90), (.75, 60, 90), (.75, 90, 90), (.75, 9999, 90), (.75, 40, 120), (.75, 40, 0)]:
    for z in ((), (Z,)):
        V[f"{int(s * 100)} %, {'brez meje' if d > 999 else str(d) + ' dni'}, V{v or '-'}{', ZLOM' if z else ''}"] = (s, d, z, v)

R, EP = {}, []
for pre, src in (("k:", px), ("o:", oos)):
    for s, d in src.items():
        jb = pre + s == "k:BTC"
        try:
            df, own, a, _ = D.stanja(d, bp, jb)
        except ValueError:
            continue
        ix = df.index; al = lambda z: z.reindex(ix).ffill().fillna(False).to_numpy(bool)
        fa = S.compute_features(d, None, P.B)
        o = {"btc": df["bp"].to_numpy(bool) if not jb else np.zeros(len(df), bool), "c": df["close"].to_numpy(float), "n": len(df),
             "bc": BC.reindex(ix).ffill().to_numpy(float), "x": {k: al(z) for k, z in BX.items()},
             "az": al(vc(fa["below_tl"].fillna(False).astype(int).rolling(3).sum() >= 3))}
        r = df["close"].pct_change().fillna(0.).to_numpy(); out, M = {}, {}
        for k, (sh, dni, iz, v) in V.items():
            m = maska(o, own, dni, iz) if dni else np.zeros(len(df), bool)
            M[k] = m; df["lvl"] = np.where(own, 1., np.where(m, sh, F))
            out[k] = S._sleeve_path(df, replace(P.B, use_vol_sizing=v > 0, target_vol_pct=float(v or 90)))
        if not jb: assert (M["OSNOVA"] == a).all(), s
        R[pre + s] = (ix, r, out)
        m = M["OSNOVA"]; st = np.flatnonzero(m & ~(np.r_[False, m[:-1]] & ~(o["btc"] & ~np.r_[False, o["btc"][:-1]] & ~np.r_[False, m[:-1]])))
        for i in st:
            j = i
            while j < len(m) and m[j]: j += 1
            z = M["ZLOM"][i:j]; q = i + (int(np.argmin(z)) if not z.all() else j - i)
            EP.append((pre + s, ix[i], j - i, ix[q] if q < j else None, r[i:j], q - i))
okna = {"12m": T("2025-12-01"), "3l": T("2023-12-01"), "5l": P.OD5, "2017": T("2017-01-01")}
res = {k: {} for k in V}; dn = {}
for k in V:
    rk = {s: tuple(pd.Series(z, R["k:" + s][0]) for z in R["k:" + s][2][k]) for s in px}
    for w, od in okna.items():
        r = knjiga(rk, px, UTEZI, od, DO)[0]; q = plosca(r); res[k][w] = [round(float(q["cagr"]), 1), round(float(q["maxdd"]), 1)]
    dn[k] = r
    res[k]["leta"] = [round(float(np.prod(1 + r[r.index.year == y].to_numpy()) - 1) * 100, 1) for y in range(2017, 2027)]
    res[k]["posli"] = round(float(np.mean([(rk[s][1][rk[s][1].index >= P.OD5] > 1e-6).sum() / 5 for s in px if s != "BTC"])), 1)
rng = np.random.default_rng(7)
for w, (od, do) in {"5l": (P.OD5, DO), "2019-21": (T("2019-01-01"), P.PRED)}.items():
    idx = pd.date_range(od, do, freq="D"); sy = [s for s in R if s[0] == "o" and R[s][0][0] <= max(od, T("2020-07-01"))]
    W = np.zeros((len(sy), 1000)); W[np.array([rng.choice(len(sy), 5, replace=False) for _ in range(1000)]).T, np.arange(1000)] = .1
    kr = lambda k, s: np.cumprod(1 + pd.Series(R[s][2][k][0] * R[s][1] - R[s][2][k][1] * .003, R[s][0]).reindex(idx).fillna(0.).to_numpy())
    X = {}
    for k in V:
        eq = np.column_stack([kr(k, s) for s in sy]) @ W + .5 * kr(k, "k:BTC")[:, None]
        X[k] = (eq[-1] ** (365 / len(idx)) - 1) * 100, (eq / np.maximum.accumulate(eq, axis=0) - 1).min(axis=0) * 100
    for k in V:
        ref = k.replace(", ZLOM", "") if ", ZLOM" in k else "OSNOVA"
        c, dd = X[k]; e = 1e-6
        res[k]["nak " + w] = [round(float(np.median(c)), 1), round(float(np.median(dd)), 1), round(float(np.percentile(dd, 5)), 1),
                              round(100 * float((c > X[ref][0] + e).mean())), round(100 * float((c < X[ref][0] - e).mean())), round(100 * float((dd > X[ref][1] + e).mean())), round(100 * float((dd < X[ref][1] - e).mean()))]
# dogodki
E = pd.DataFrame(EP, columns=["s", "zac", "dni", "prodaja", "r", "q"])
E["po"] = [100 * (np.prod(1 + x[q:]) - 1) if q < len(x) else np.nan for x, q in zip(E.r, E.q)]
E["cela"] = [100 * (np.prod(1 + x) - 1) for x in E.r]; E["z_zlom"] = [100 * (np.prod(1 + x[:q]) - 1) for x, q in zip(E.r, E.q)]
g = E.dropna(subset=["prodaja"]).groupby("prodaja").agg(n=("s", "size"), knj=("s", lambda x: sum(v[0] == "k" for v in x)), dni_ostalo=("dni", "median"), med=("po", "median"), povp=("po", "mean"), naj=("po", "max"), zac=("zac", "max")).round(1)
real = g["med"].mean()
# placebo: iz epizod, ki so imele prodajo, in iz vseh: naključen dan, mediana kovancev do konca
eps = {z: x for z, x in E[E.zac >= T("2018-01-01")].groupby("zac")}; keys = list(eps)
def nakl(keys_, m):
    v = []
    for z in rng.choice(len(keys_), m, replace=False):
        x = eps[keys_[z]]; q = int(rng.integers(1, max(2, int(x.dni.max()))))
        y = [100 * (np.prod(1 + rr[q:]) - 1) for rr in x.r if len(rr) > q]
        v.append(np.median(y) if y else 0.)
    return np.mean(v)
pl = np.array([nakl(keys, min(len(g), len(keys))) for _ in range(4000)])
loo = {str(d.date()): round(float(g.drop(d)["med"].mean()), 1) for d in g.index}
extra = {"dogodki": {str(d.date()): {**v, "zac": str(v["zac"].date())} for d, v in g.to_dict("index").items()}, "povprečje median": round(float(real), 1), "brez enega": loo,
         "placebo": {"mediana": round(float(np.median(pl)), 1), "p": round(float((pl <= real).mean()), 3)},
         "epizode kovancev": {a: {"n": len(E), "med": round(float(E[c].median()), 1), "5pct": round(float(E[c].quantile(.05)), 1), "min": round(float(E[c].min()), 1), "pod -20%": round(100 * float((E[c] < -20).mean()), 1)} for a, c in (("osnova", "cela"), ("ZLOM", "z_zlom"))}}
(ROOT / "testing/data/izhod_zlom.json").write_text(json.dumps({"razlicice": res, **extra}, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
print("knjiga 12m 3l 5l 2017 | posli | nak 5l, nak 2019-21: [med CAGR, med DD, 5pct DD, % višji, % nižji CAGR, % plitvejši, % globlji]")
for k, v in res.items():
    print(f"{k:30s}", " ".join(f"{v[w][0]:5.1f}/{v[w][1]:5.1f}" for w in okna), "|", v["posli"], "|", v["nak 5l"], v["nak 2019-21"])
for k in ("OSNOVA", "ZLOM", "BTC izstop"): print(k, res[k]["leta"])
print(g.to_string()); [print(a, b) for a, b in extra.items() if a != "dogodki"]
print(E[E.s.str.startswith("k:")].dropna(subset=["prodaja"])[["s", "zac", "prodaja", "dni", "q", "po"]].round(1).to_string())
