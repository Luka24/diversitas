"""Ali je izhod »BTC pod MA50« overfiting? Merila, zapisana pred izračunom:
(a) sosednje dolžine 40-75 in potrditev 3 dni morajo biti vsaj tako dobre kot osnova v obeh obdobjih;
(b) učinek mora ostati pozitiven brez najboljše BTC epizode;
(c) permutacijski test (dnevi izhoda premešani med epizodami) p <= 0,10 tudi po popravku za izbor (max po mreži).
Izhod: testing/data/ma50_preverba.json"""
import json
from concurrent.futures import ProcessPoolExecutor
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
CFG = replace(P.B, use_vol_sizing=True)
MA = (20, 30, 40, 50, 60, 75, 100)
V = {"brez hedged": (0, None), "OSNOVA": (40, None), "ZLOM": (40, "Z")}
V |= {f"MA{m}/{k}d": (40, (m, k)) for k in (1, 3) for m in MA}
V |= {"30 dni": (30, None), "30 dni + MA50/1d": (30, (50, 1))}
PRAVILA = [k for k, v in V.items() if v[0] == 40 and v[1]]
G = {}


def init():
    px, oos = ab.cene(), I.cene()["oos"]
    fb = S.compute_features(px["BTC"], None, P.B); c = fb["close"]
    pot = lambda m, k: (m.astype(int).rolling(k).sum() >= k).shift(1).fillna(False).astype(bool)
    x = {"Z": pot(c < fb["trackline"] * .97, 3)}
    x |= {(m, k): pot(c < c.rolling(m).mean(), k) for m in MA for k in (1, 3)}
    G.update(px=px, src={**{"k:" + s: d for s, d in px.items()}, **{"o:" + s: d for s, d in oos.items()}}, bp=P.btc_prev(px["BTC"]), x=x, fb=fb)


def dela(ime):
    try:
        df, own, a, _ = D.stanja(G["src"][ime], G["bp"], ime == "k:BTC")
    except ValueError:
        return ime, None, []
    ix, n = df.index, len(df); jb = ime == "k:BTC"
    btc = df["bp"].to_numpy(bool); X = {k: z.reindex(ix).ffill().fillna(False).to_numpy(bool) for k, z in G["x"].items()}
    r = df["close"].pct_change().fillna(0.).to_numpy(); out, ep = {}, []
    st = [] if jb else [i for i in range(n) if btc[i] and not own[i] and (i == 0 or not btc[i - 1])]
    for k, (dni, iz) in V.items():
        m, konec = np.zeros(n, bool), 0
        for i in st if dni else []:
            if i < konec: continue
            j = i
            while j < n and j - i < dni and not own[j] and not (j > i and iz and X[iz][j]): j += 1
            m[i:j] = True; konec = j
            if k == "OSNOVA": ep.append((ime, ix[i], r[i:j]))
        if k == "OSNOVA" and not jb: assert (m == a).all(), ime
        df["lvl"] = np.where(own, 1., np.where(m, .75, F)); out[k] = S._sleeve_path(df, CFG)
    return ime, (ix, r, out), ep


if __name__ == "__main__":
    init(); px = G["px"]
    with ProcessPoolExecutor(5, initializer=init) as ex:
        rr = list(ex.map(dela, list(G["src"])))
    R = {a: b for a, b, _ in rr if b}; EP = [e for *_, x in rr for e in x]
    res = {k: {} for k in V}
    for k in V:
        rk = {s: tuple(pd.Series(z, R["k:" + s][0]) for z in R["k:" + s][2][k]) for s in px}
        for w, od in {"5l": P.OD5, "2017": T("2017-01-01")}.items():
            q = plosca(knjiga(rk, px, UTEZI, od, DO)[0]); res[k][w] = [round(float(q["cagr"]), 1), round(float(q["maxdd"]), 1)]
    rng = np.random.default_rng(7)
    for w, (od, do) in {"n5l": (P.OD5, DO), "n1921": (T("2019-01-01"), P.PRED)}.items():
        idx = pd.date_range(od, do, freq="D"); sy = [s for s in R if s[0] == "o" and R[s][0][0] <= max(od, T("2020-07-01"))]
        W = np.zeros((len(sy), 1000)); W[np.array([rng.choice(len(sy), 5, replace=False) for _ in range(1000)]).T, np.arange(1000)] = .1
        kr = lambda k, s: np.cumprod(1 + pd.Series(R[s][2][k][0] * R[s][1] - R[s][2][k][1] * .003, R[s][0]).reindex(idx).fillna(0.).to_numpy())
        for k in V:
            eq = np.column_stack([kr(k, s) for s in sy]) @ W + .5 * kr(k, "k:BTC")[:, None]
            res[k][w] = [round(float(np.median((eq[-1] ** (365 / len(idx)) - 1) * 100)), 1), round(float(np.median((eq / np.maximum.accumulate(eq, axis=0) - 1).min(axis=0)) * 100), 1)]
    # epizode: preostali donos (povprečje kovancev), če prodamo na dan q
    E = {}
    for _, z, x in EP: E.setdefault(z, []).append(x)
    zac = [z for z in sorted(E) if len(E[z]) >= 1]
    H = np.zeros((len(zac), 41))
    for a, z in enumerate(zac):
        for q in range(41): H[a, q] = 100 * np.mean([np.prod(1 + x[q:]) - 1 if q < len(x) else 0. for x in E[z]])
    ixb = G["fb"].index; Q = {}
    for k in PRAVILA:
        s = G["x"][V[k][1]].to_numpy(); v = []
        for z in zac:
            i = ixb.get_loc(z); h = np.flatnonzero(s[i + 1:i + 40]); v.append(int(h[0]) + 1 if len(h) else 40)
        Q[k] = np.array(v)
    A = np.arange(len(zac)); ogn = {k: -H[A, q] for k, q in Q.items()}      # + = prodaja je pomagala
    real = {k: v.mean() for k, v in ogn.items()}
    per = [rng.permutation(len(zac)) for _ in range(5000)]
    PM = np.array([[-H[A, Q[k][p]].mean() for k in PRAVILA] for p in per])
    sd, mu = PM.std(axis=0), PM.mean(axis=0); mx = ((PM - mu) / sd).max(axis=1)
    test = {k: {"korist": round(real[k], 2), "brez najboljše": round((ogn[k].sum() - ogn[k].max()) / (len(zac) - 1), 2), "prodaj": int((Q[k] < 40).sum()),
                "pomagala": int((ogn[k] > .5).sum()), "škodila": int((ogn[k] < -.5).sum()), "p": round(float((PM[:, i] >= real[k]).mean()), 3),
                "p izbor": round(float((mx >= (real[k] - mu[i]) / sd[i]).mean()), 3)} for i, k in enumerate(PRAVILA)}
    dog = [{"začetek": str(z.date()), "kovancev": len(E[z]), "MA50 dan": int(Q["MA50/1d"][a]), "korist MA50": round(float(ogn["MA50/1d"][a]), 1), "zlom dan": int(Q["ZLOM"][a]), "korist zlom": round(float(ogn["ZLOM"][a]), 1)} for a, z in enumerate(zac)]
    json.dump({"razlicice": res, "test": test, "epizode": dog}, open(ROOT / "testing/data/ma50_preverba.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(pd.DataFrame(res).T.map(lambda x: f"{x[0]}/{x[1]}").to_string()); print(pd.DataFrame(test).T.to_string()); print(pd.DataFrame(dog).to_string())
    fb = G["fb"]; y = pd.DataFrame({"BTC": fb["close"], "TL": fb["trackline"], "TL-3%": fb["trackline"] * .97, "MA50": fb["close"].rolling(50).mean(), "BNB": px["BNB"]["close"], "ETH": px["ETH"]["close"]})
    print(y.loc["2020-02-01":"2020-03-14"].round(2).to_string())
