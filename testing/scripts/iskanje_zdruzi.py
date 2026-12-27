"""Združi kose iskanja vstopov in izbere kandidate (testing/nacrt_iskanje_vstopov.md, del 5).

    python testing/scripts/iskanje_zdruzi.py

1. Sito na oknu izbire (2021-12 .. 2025-11): posli <= 17 na kovanec, padec knjige
   ne globlji od osnove za več kot 3 točke, pravočasnost na knjigi boljša.
2. Kovanci izven knjige: ujeti del vzpona boljši pri >= 70 % kovancev.
3. Plato: sosednje nastavitve A z isto plastjo imajo vsaj 80 % izboljšave.
4. PBO (CSCV, 16 blokov) čez celo mrežo, na dnevnih donosih knjige.
5. Finalisti: knjiga na zadnjih 12 mesecih (preverba), 3 in 5 let.
Izhod: testing/data/iskanje/zdruzeno.json
"""
from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import iskanje_vstopov as I  # noqa: E402

DATA = I.DATA


def nalozi():
    kosi = sorted((DATA / "rezultati").glob("kos_*.npz"))
    R, K, A = [], [], []
    for k in kosi:
        z = np.load(k, allow_pickle=False)
        R.append(z["R"]); K.append(z["K"]); A.append(z["A"])
        sred, okna, mer = list(z["sredstva"]), list(z["okna"]), list(z["merila"])
    A = np.concatenate(A)
    o = np.argsort(A)
    return np.concatenate(R)[o], np.concatenate(K)[o], A[o], sred, okna, mer


def knjiga_met(k):
    eq = np.cumprod(1 + k.astype(float), axis=-1)
    dd = (eq / np.maximum.accumulate(eq, axis=-1) - 1).min(axis=-1)
    cagr = eq[..., -1] ** (365 / k.shape[-1]) - 1
    return cagr, dd, np.where(dd < 0, cagr / np.abs(dd), np.nan)


def pbo(K2, n_blokov=16, n_komb=1000, rng=None):
    T = K2.shape[1] // n_blokov * n_blokov
    X = K2[:, :T].astype(float).reshape(K2.shape[0], n_blokov, -1)
    s1, s2, n = X.sum(2), (X ** 2).sum(2), X.shape[2]
    komb = list(itertools.combinations(range(n_blokov), n_blokov // 2))
    komb = [komb[i] for i in rng.choice(len(komb), min(n_komb, len(komb)), replace=False)]
    slabo = 0
    for c in komb:
        m = np.zeros(n_blokov, bool); m[list(c)] = True

        def sh(mask):
            a, b, N = s1[:, mask].sum(1), s2[:, mask].sum(1), n * mask.sum()
            mu = a / N
            return mu / np.sqrt(np.maximum(b / N - mu ** 2, 1e-18))
        tr, te = sh(m), sh(~m)
        best = int(np.nanargmax(tr))
        slabo += (te < te[best]).mean() < 0.5
    return slabo / len(komb)


def finalist(ai_grid: int, io: int) -> dict:
    """Knjiga za izbrano nastavitev A in plast na oknih preverba, 3 in 5 let."""
    from dataclasses import replace
    from diversitas.config import LeanConfig
    from diversitas.strategy import S_BULL, run_strategy
    from shared.warmup import trim_warmup
    C = I.cene()
    cfg = replace(LeanConfig(), alt_btc_mix=False, use_vol_sizing=False, alt_btc_hedged=False, **I.A_GRID[ai_grid])
    dfs = {s: trim_warmup(run_strategy(C["knjiga"][s], config=cfg).df) for s in I.KNJIGA}
    btc = dfs["BTC"]
    bb = btc["signal_state"] == S_BULL
    o = I.OVERLAYS[io]
    out = {}
    for ok in ("preverba", "3let", "5let"):
        od, do = (pd.Timestamp(x, tz=I.TZ) for x in I.OKNA[ok])
        dni = pd.date_range(od, do, freq="D")
        val = np.zeros(len(dni))
        posli = {}
        for s, w in I.KNJIGA.items():
            df = dfs[s]
            idx, close, r = df.index, df["close"].to_numpy(float), I.donosi(df)
            bull = (df["prev_signal_state"] == S_BULL).to_numpy()
            if o is None:
                part, frac = np.zeros(len(df), bool), 0.0
            else:
                bi, frac, izh = o
                act = np.r_[False, I.maske(df, btc["close"], bb, s == "BTC")[bi][:-1]]
                part = act & ~bull if izh == "znak" else I.lepljiva(act, bull, close, int(izh[1:]))
            level = np.where(bull, 1.0, np.where(part, frac, I.FLOOR))
            sr, trd = I.rokav(level, r)
            m = (idx >= od) & (idx <= do)
            val += w * np.cumprod(1 + pd.Series(sr[m], index=idx[m]).reindex(dni).fillna(0.0).to_numpy())
            posli[s] = round(float((trd[m] > 1e-6).sum()) / (m.sum() / 365), 1)
        dd = (val / np.maximum.accumulate(val) - 1).min()
        cagr = val[-1] ** (365 / len(val)) - 1
        out[ok] = {"cagr": round(cagr * 100, 1), "maxdd": round(dd * 100, 1), "posli": posli}
    return out


def main() -> int:
    rng = np.random.default_rng(11)
    R, K, A, sred, okna, mer = nalozi()
    nA, nO = R.shape[0], R.shape[1]
    print("naloženo", R.shape, K.shape)
    j = {m: i for i, m in enumerate(mer)}
    w_iz = okna.index("izbira")
    knj = [sred.index(s) for s in I.KNJIGA]
    oos = [i for i, s in enumerate(sred) if s not in I.KNJIGA]
    a0 = I.A_GRID.index(dict(donchian_period=20, donchian_top_frac=0.75, track_slope_bars=10, confirm_bars=3, reentry_hold=15))
    a0 = int(np.flatnonzero(A == a0)[0])

    cagr, dd, cal = knjiga_met(K)                     # nA x nO
    Ri = R[:, :, :, w_iz, :]                          # nA x nO x nS x nM
    uj_k = np.nanmean(Ri[:, :, knj, j["ujeto"]], axis=2)
    dni_k = np.nanmean(Ri[:, :, knj, j["dni_do_pol"]], axis=2)
    laz_k = np.nanmean(Ri[:, :, knj, j["lazni_na_leto"]], axis=2)
    posli_max = np.nanmax(Ri[:, :, :, j["posli_na_leto"]], axis=2)
    uj_oos = Ri[:, :, oos, j["ujeto"]]
    d_oos = uj_oos - uj_oos[a0, 0][None, None, :]
    oos_delez = np.nanmean(np.where(np.isfinite(d_oos), d_oos > 0, np.nan), axis=2)
    cal_oos = Ri[:, :, oos, j["cagr"]] / np.abs(Ri[:, :, oos, j["maxdd"]])
    oos_cal_delez = np.nanmean(np.where(np.isfinite(cal_oos), cal_oos > cal_oos[a0, 0][None, None, :], np.nan), axis=2)

    b = dict(cagr=cagr[a0, 0], dd=dd[a0, 0], cal=cal[a0, 0], uj=uj_k[a0, 0], dni=dni_k[a0, 0], laz=laz_k[a0, 0])
    sito = ((posli_max <= 17) & (dd >= b["dd"] - 0.03) & (uj_k > b["uj"]) & (dni_k <= b["dni"]))
    sito2 = sito & (oos_delez >= 0.7)

    # plato: sosedje v A (en parameter en korak) z isto plastjo
    vrednosti = {k: sorted({g[k] for g in I.A_GRID}) for k in I.A_GRID[0]}
    a_pos = {int(a): i for i, a in enumerate(A)}

    def sosedje(ai):
        g = I.A_GRID[ai]
        out = []
        for k, vals in vrednosti.items():
            i = vals.index(g[k])
            for di in (-1, 1):
                if 0 <= i + di < len(vals):
                    h = dict(g); h[k] = vals[i + di]
                    out.append(a_pos.get(I.A_GRID.index(h)))
        return [x for x in out if x is not None]

    izb = []
    for ia, io in zip(*np.nonzero(sito2)):
        izb_uj = uj_k[ia, io] - b["uj"]
        s = sosedje(int(A[ia]))
        sos = np.array([uj_k[x, io] - b["uj"] for x in s])
        plato = float(np.mean(sos >= 0.8 * izb_uj)) if len(sos) else 0.0
        izb.append(dict(A=I.A_GRID[int(A[ia])], plast=I.opis_overlay(I.OVERLAYS[io]), ia=int(ia), io=int(io),
                        ujeto=round(float(uj_k[ia, io]), 3), dni_do_pol=round(float(dni_k[ia, io]), 1),
                        lazni_na_leto=round(float(laz_k[ia, io]), 2), posli_max=round(float(posli_max[ia, io]), 1),
                        cagr=round(float(cagr[ia, io]) * 100, 1), maxdd=round(float(dd[ia, io]) * 100, 1),
                        calmar=round(float(cal[ia, io]), 2), oos_ujeto_boljsi=round(float(oos_delez[ia, io]), 2),
                        oos_calmar_boljsi=round(float(oos_cal_delez[ia, io]), 2), plato=round(plato, 2)))
    izb = [x for x in izb if x["plato"] >= 0.8]
    izb.sort(key=lambda x: (-x["ujeto"], x["dni_do_pol"]))

    res = {"osnova": {k: round(float(v), 3) for k, v in b.items()},
           "kombinacij": int(nA * nO), "skozi_sito": int(sito.sum()), "skozi_oos": int(sito2.sum()),
           "skozi_plato": len(izb), "pbo": round(pbo(K.reshape(nA * nO, -1), rng=rng), 3),
           "kandidati": izb[:30]}
    res["finalisti"] = {"osnova": finalist(I.A_GRID.index(I.A_GRID[int(A[a0])]), 0)}
    for x in izb[:5]:
        res["finalisti"][f"{x['plast']} | {x['A']}"] = finalist(int(A[x["ia"]]), x["io"])
    (DATA / "zdruzeno.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "kandidati"}, ensure_ascii=False))
    for x in izb[:15]:
        print(x)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
