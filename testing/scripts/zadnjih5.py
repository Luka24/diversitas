"""Vse moznosti se enkrat, ocenjene na zadnjih petih letih (nacrt_zadnjih_5_let.md).

    python testing/scripts/zadnjih5.py

Signal na celi zgodovini, knjiga se zacne na zacetku vsakega okna s ciljnimi
utezmi (kot vlagatelj, ki zacne takrat). Isti motor kot produkcija: stolpec
vol60_prev iz run_strategy, pas 10 tock, dno se ne skalira.

Izhod: testing/data/zadnjih5.json
"""
from __future__ import annotations

import json
from dataclasses import replace

import numpy as np
import pandas as pd

from faze_ciklov import datiraj
from hedged_motor import ROOT, S_BULL, ab, kandidati, sortino
from hedged_robustnost import binom_p, boot_idx, oos_cene
from hedged_tretji import dodatne_cene
from diversitas.config import LeanConfig  # noqa: E402
from diversitas.strategy import run_strategy  # noqa: E402
from shared.warmup import trim_warmup  # noqa: E402

OUT = ROOT / "testing" / "data" / "zadnjih5.json"
T = lambda s: pd.Timestamp(s, tz="UTC")  # noqa: E731
OD, POL, DO = T("2021-12-01"), T("2024-06-01"), T("2026-11-21")
SVEZ = T("2026-11-22")
UTEZI = dict(ab.UTEZI)
ALTI = [s for s in UTEZI if s != "BTC"]
FEE = 0.30
BASE = replace(LeanConfig(), alt_btc_mix=False, use_vol_sizing=False)


# ---------------------------------------------------------------- motor
def levels(df, kind, btcp=None, cand=None, floor=0.05, h=0.5):
    own = (df["prev_signal_state"] == S_BULL).to_numpy()
    if kind == "own":
        return np.where(own, 1.0, floor)
    b = btcp.reindex(df.index).fillna(False).to_numpy() if btcp is not None else own
    if kind == "btc":
        return np.where(b, 1.0, floor)
    if kind == "ali":
        return np.where(own | b, 1.0, floor)
    if kind == "in":
        return np.where(own & b, 1.0, floor)
    if kind == "mix":
        return np.where(own & b, 1.0, np.where(own | b, 0.5 + floor / 2, floor))
    if kind == "hedge":            # cand = maska ob zakljucku t, velja t+1
        hg = np.r_[False, cand[:-1]] & ~own
        return np.where(own, 1.0, np.where(hg, h, floor))
    raise ValueError(kind)


def pot_lv(df, lev, X=None, floor=0.05, band=0.10):
    """X: None, stevilo (v %) ali niz po dnevih (v %)."""
    r = df["close"].pct_change().fillna(0.0).to_numpy().copy()
    if "prev_close" in df.columns and pd.notna(df["prev_close"].iloc[0]):
        r[0] = df["close"].iloc[0] / df["prev_close"].iloc[0] - 1.0
    if X is not None:
        vol = df["vol60_prev"].to_numpy(float)
        Xa = np.broadcast_to(np.asarray(X, float), vol.shape)
        ok = np.isfinite(vol) & (vol > 0) & np.isfinite(Xa)
        sk = np.ones(len(vol))
        sk[ok] = np.minimum(1.0, Xa[ok] / vol[ok])
        cilj = np.where(lev > floor + 1e-12, lev * sk, lev)
    else:
        cilj = lev
    n = len(df)
    held, trd = np.empty(n), np.zeros(n)
    va, vc, L = cilj[0], 1 - cilj[0], lev[0]
    for i in range(n):
        tot = va + vc
        cur = va / tot
        if lev[i] != L or (X is not None and abs(cilj[i] - cur) > band):
            trd[i] = abs(cilj[i] - cur)
            va, vc, L = cilj[i] * tot, (1 - cilj[i]) * tot, lev[i]
        held[i] = va / (va + vc)
        va *= 1 + r[i]
    return pd.Series(held, index=df.index), pd.Series(trd, index=df.index)


def knjiga(rok, px, utezi, od, do, mesecno=False):
    """Knjiga, ki zacne v `od` s ciljnimi utezmi. Rokav brez podatkov je gotovina."""
    idx = rok["BTC"][0].index
    idx = idx[(idx >= od) & (idx <= do)]
    syms = [s for s in utezi if utezi[s] > 0]
    w = np.array([utezi[s] for s in syms], float)
    w = w / w.sum()
    P = np.column_stack([rok[s][0].reindex(idx).fillna(0.0).to_numpy() for s in syms])
    O = np.column_stack([rok[s][1].reindex(idx).fillna(0.0).to_numpy() for s in syms])
    R = np.column_stack([px[s]["close"].pct_change().reindex(idx).fillna(0.0).to_numpy() for s in syms])
    E = w.copy()
    out, izp = np.empty(len(idx)), np.empty(len(idx))
    mes = idx.month
    for i in range(len(idx)):
        tot0 = E.sum()
        if mesecno and i > 0 and mes[i] != mes[i - 1]:
            cilj = w * tot0
            cost = (np.abs(cilj - E) * P[i]).sum() * FEE / 100
            E = cilj - cost * w
            tot0 = E.sum()
        izp[i] = float((E * P[i]).sum() / tot0)
        E = E * (1 + P[i] * R[i] - O[i] * FEE / 100)
        out[i] = E.sum() / tot0 - 1
    return pd.Series(out, index=idx), pd.Series(izp, index=idx)


# ---------------------------------------------------------------- merila
def plosca(r: pd.Series) -> dict:
    x = r.to_numpy(float)
    if len(x) < 60:
        return {}
    eq = np.cumprod(1 + x)
    dd = eq / np.maximum.accumulate(eq) - 1
    cagr = eq[-1] ** (365 / len(x)) - 1
    pod = naj = 0
    for v in dd:
        pod = pod + 1 if v < 0 else 0
        naj = max(naj, pod)
    s = pd.Series(eq, index=r.index)
    r12 = (s / s.shift(365) - 1).min() if len(s) > 400 else np.nan
    return {"cagr": round(cagr * 100, 1), "maxdd": round(dd.min() * 100, 1),
            "calmar": round(cagr / abs(dd.min()), 2) if dd.min() < 0 else np.nan,
            "sortino": round(float(sortino(x)), 2), "ulcer": round(float(np.sqrt(np.mean((dd * 100) ** 2))), 1),
            "najslabsih12m": round(float(r12) * 100, 1) if np.isfinite(r12) else None,
            "pod_vrhom": int(naj)}


def calmar(x):
    eq = np.cumprod(1 + x)
    dd = (eq / np.maximum.accumulate(eq) - 1).min()
    return (eq[-1] ** (365 / len(x)) - 1) / abs(dd) if dd < 0 else np.nan


# ---------------------------------------------------------------- moznosti
def specifikacije():
    V = {}
    V["osnova"] = {}
    for X in (40, 50, 60, 70, 90):
        V[f"B vol{X}"] = {"X": X}
    V["B vol relativno"] = {"X": "rel"}
    for k in ("btc", "ali", "in", "mix"):
        V[f"C alti {k}"] = {"alt": k}
    V["C alti H5"] = {"alt": "hedge", "cand": "H5"}
    for c in ("H1", "H2", "H3", "H4"):
        V[f"D {c}"] = {"alt": "hedge", "cand": c}
    V["D H5v"] = {"alt": "hedge", "cand": "H5v"}
    V["D premor 0"] = {"cfg": {"reentry_hold": 0}}
    V["D potrditev 1"] = {"cfg": {"confirm_bars": 1}}
    for g in (1, 2, 4, 5):
        V[f"E izstop {g} dni"] = {"cfg": {"exit_grace_bars": g}}
    V["E dno 0"] = {"floor": 0.0}
    V["E dno 10"] = {"floor": 0.10}
    V["F enake utezi"] = {"utezi": {s: 1 / 6 for s in UTEZI}}
    V["F tri sredstva"] = {"utezi": {"BTC": 1 / 3, "ETH": 1 / 3, "SOL": 1 / 3}}
    V["F mesecno uravnavanje"] = {"mesecno": True}
    V["ref MIX+V90 (produkcija)"] = {"alt": "mix", "X": 90}
    return V


def razdeli_vstop(sig, m):
    vst = np.zeros(len(m), bool)
    i, n = 0, len(m)
    while i < n:
        if m[i]:
            j = i
            while j + 1 < n and m[j + 1]:
                j += 1
            if not (i > 0 and sig[i - 1] == S_BULL):
                vst[i:j + 1] = True
            i = j + 1
        else:
            i += 1
    return vst


class Motor:
    def __init__(self, px):
        self.px = px
        self.cache = {}
        self.tr0 = self.strategija({})
        self.btc_sig = self.tr0["BTC"]["signal_state"] == S_BULL
        self.btcp = self.btc_sig.shift(1, fill_value=False)

    def strategija(self, over):
        key = tuple(sorted(over.items()))
        if key not in self.cache:
            cfg = replace(BASE, **over)
            self.cache[key] = {s: trim_warmup(run_strategy(d, config=cfg).df) for s, d in self.px.items()}
        return self.cache[key]

    def rok_sredstvo(self, s, df, spec, btc_sig=None, btcp=None):
        btc_sig = self.btc_sig if btc_sig is None else btc_sig
        btcp = self.btcp if btcp is None else btcp
        floor = spec.get("floor", 0.05)
        alt = spec.get("alt", "own") if s != "BTC" else "own"
        cand = None
        if alt == "hedge":
            c = spec["cand"]
            bear = (df["signal_state"] != S_BULL).to_numpy()
            if c in ("H5", "H5v"):
                m = bear & btc_sig.reindex(df.index).fillna(False).to_numpy()
                if c == "H5v":
                    m = razdeli_vstop(df["signal_state"].to_numpy(), m)
                cand = m
            else:
                cand = kandidati(df)[c]
        lev = levels(df, alt, btcp, cand, floor=floor)
        X = spec.get("X")
        if X == "rel":
            X = df["vol60"].expanding(365).median().shift(1).to_numpy()
        return pot_lv(df, lev, X, floor=floor)

    def rokavi(self, spec):
        tr = self.strategija(spec.get("cfg", {}))
        return {s: self.rok_sredstvo(s, df, spec) + (df,) for s, df in tr.items()}


# ---------------------------------------------------------------- glavno
def main() -> int:
    px = ab.cene()
    M = Motor(px)
    V = specifikacije()
    res = {"okna": {"5 let": [str(OD.date()), str(DO.date())], "prva": [str(OD.date()), str(POL.date())],
                    "druga": [str(POL.date()), str(DO.date())]}, "moznosti": {}}
    rok_c, ser = {}, {}
    for ime, spec in V.items():
        rok = M.rokavi(spec)
        rok_c[ime] = rok
        ut = spec.get("utezi", UTEZI)
        mes = spec.get("mesecno", False)
        r5, iz5 = knjiga(rok, px, ut, OD, DO, mes)
        r1, _ = knjiga(rok, px, ut, OD, POL - pd.Timedelta(days=1), mes)
        r2, _ = knjiga(rok, px, ut, POL, DO, mes)
        rs, _ = knjiga(rok, px, ut, SVEZ, T("2030-01-01"), mes)
        ser[ime] = r5
        leta = {int(y): round(float(np.prod(1 + r5[r5.index.year == y]) - 1) * 100, 1) for y in sorted(set(r5.index.year))}
        res["moznosti"][ime] = {"5 let": plosca(r5), "prva": plosca(r1), "druga": plosca(r2),
                                "svez_donos": round(float(np.prod(1 + rs) - 1) * 100, 1) if len(rs) else None,
                                "izpost": round(float(iz5.mean()) * 100, 1), "leta": leta}
        m = res["moznosti"][ime]
        print(f"{ime:28s} 5l: letno {m['5 let']['cagr']:6.1f} padec {m['5 let']['maxdd']:6.1f} Calmar {m['5 let']['calmar']:5.2f} "
              f"Sortino {m['5 let']['sortino']:5.2f} | 1.pol Calmar {m['prva']['calmar']:5.2f} 2.pol {m['druga']['calmar']:5.2f} "
              f"| izp {m['izpost']:5.1f} | svez {m['svez_donos']}")

    # faze znotraj okna
    faze = [(o, d, v) for o, d, v in datiraj(M.tr0["BTC"]["close"]) if d > OD and o < DO]
    res["faze"] = [[str(max(o, OD).date()), str(min(d, DO).date()), v] for o, d, v in faze]
    b = ser["osnova"]
    for ime, r in ser.items():
        zm = []
        for o, d, v in faze:
            mm = (r.index >= max(o, OD)) & (r.index <= min(d, DO))
            zm.append(round((float(np.prod(1 + r[mm])) - float(np.prod(1 + b[mm]))) * 100, 1))
        res["moznosti"][ime]["faze_razlika_donosa"] = zm

    # enaka izpostavljenost: osnova, skalirana
    i0 = res["moznosti"]["osnova"]["izpost"]
    for ime in ser:
        k = res["moznosti"][ime]["izpost"] / i0
        res["moznosti"][ime]["osnova_enaka_izp"] = plosca(b * k)

    # popravek za iskanje: Calmar in Sortino
    imena = [k for k in ser if k != "osnova"]
    X0 = b.to_numpy()
    Xs = {k: ser[k].reindex(b.index).fillna(0).to_numpy() for k in imena}
    rng = np.random.default_rng(31)
    rc = {}
    for nm, f in (("calmar", calmar), ("sortino", sortino)):
        d = {k: f(Xs[k]) - f(X0) for k in imena}
        Tm = []
        for _ in range(1000):
            ii = boot_idx(len(X0), rng)
            f0 = f(X0[ii])
            Tm.append(max(f(Xs[k][ii]) - f0 - d[k] for k in imena))
        Tm = np.array(Tm)
        rc[nm] = {k: round(float((Tm >= d[k]).mean()), 3) for k in sorted(imena, key=lambda q: -d[q])[:8]}
    res["popravek_za_iskanje_p"] = rc
    print("popravek za iskanje", rc)

    # drseca izbira: vsako leto najboljsa po Calmarju zadnjih 2 let
    drs = {"izbire": {}, "drseca": [], "osnova": []}
    for Y in (2024, 2025, 2026):
        lo, hi = T(f"{Y - 2}-01-01"), T(f"{Y - 1}-12-31")
        best, bv = None, -np.inf
        for ime, spec in V.items():
            if ime.startswith("ref"):
                continue
            r, _ = knjiga(rok_c[ime], px, spec.get("utezi", UTEZI), lo, hi, spec.get("mesecno", False))
            c = calmar(r.to_numpy())
            if c > bv:
                best, bv = ime, c
        spec = V[best]
        ry, _ = knjiga(rok_c[best], px, spec.get("utezi", UTEZI), T(f"{Y}-01-01"), min(T(f"{Y}-12-31"), DO), spec.get("mesecno", False))
        r0, _ = knjiga(rok_c["osnova"], px, UTEZI, T(f"{Y}-01-01"), min(T(f"{Y}-12-31"), DO))
        drs["izbire"][Y] = best
        drs["drseca"].append(ry)
        drs["osnova"].append(r0)
    rd, ro = pd.concat(drs["drseca"]), pd.concat(drs["osnova"])
    res["drseca_izbira"] = {"izbire": drs["izbire"], "drseca": plosca(rd), "osnova": plosca(ro)}
    print("drseca izbira", res["drseca_izbira"])

    # kovanci izven knjige, zadnjih 5 let, moznosti na ravni rokava
    raw = {**oos_cene(), **dodatne_cene()}
    sl = [k for k, s in V.items() if not any(x in s for x in ("utezi", "mesecno")) and not k.startswith("ref") and k != "osnova"
          and not s.get("alt") in ("btc", "ali", "in", "mix", "hedge") or k.startswith("C ") or k.startswith("D H")]
    sl = [k for k in sl if not k.startswith("F")]
    oos = {k: [] for k in sl}
    n_k = 0
    for s, d in raw.items():
        try:
            base_df = trim_warmup(run_strategy(d, config=BASE).df)
        except Exception:  # noqa: BLE001
            continue
        if len(base_df) < 365 or base_df.index[0] > OD:
            continue
        n_k += 1
        w = lambda r: r[(r.index >= OD) & (r.index <= DO)].to_numpy()  # noqa: E731
        ret = base_df["close"].pct_change().fillna(0.0)
        p0, t0 = M.rok_sredstvo("X", base_df, {})
        c0 = calmar(w(p0 * ret - t0 * FEE / 100))
        for k in sl:
            spec = V[k]
            if "cfg" in spec:
                df = trim_warmup(run_strategy(d, config=replace(BASE, **spec["cfg"])).df)
            else:
                df = base_df
            p, t = M.rok_sredstvo("X", df, spec)
            rr = df["close"].pct_change().fillna(0.0)
            oos[k].append(calmar(w(p * rr - t * FEE / 100)) - c0)
    res["izven_knjige"] = {"kovancev": n_k, **{k: {"boljsi": f"{int(np.sum(np.array(v) > 0))}/{len(v)}",
                                                   "mediana_d_calmar": round(float(np.nanmedian(v)), 3)} for k, v in oos.items()}}
    print("izven knjige", n_k, {k: v for k, v in res["izven_knjige"].items() if k != "kovancev"})

    # odlocitev po vnaprej zapisanem merilu
    o = res["moznosti"]["osnova"]
    odl = {}
    for ime, m in res["moznosti"].items():
        if ime == "osnova":
            continue
        k = m["5 let"]
        c1 = k["calmar"] > o["5 let"]["calmar"] and k["maxdd"] >= o["5 let"]["maxdd"]
        c2 = k["cagr"] >= o["5 let"]["cagr"] - 2
        c3 = m["prva"]["calmar"] >= o["prva"]["calmar"] and m["druga"]["calmar"] >= o["druga"]["calmar"]
        iz = res["izven_knjige"].get(ime)
        if iz is None:
            c4 = None
        else:
            a, n = map(int, iz["boljsi"].split("/"))
            c4 = a > n / 2
        odl[ime] = {"1 Calmar in padec": c1, "2 donos": c2, "3 obe polovici": c3, "4 izven knjige": c4,
                    "vse": bool(c1 and c2 and c3 and (c4 is None or c4))}
    res["odlocitev"] = odl
    print("\nprestale:", [k for k, v in odl.items() if v["vse"]])
    OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False, default=float), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
