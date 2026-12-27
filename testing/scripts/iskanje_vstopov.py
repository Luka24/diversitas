"""Široko iskanje pravočasnejših vstopov (testing/nacrt_iskanje_vstopov.md).

Lokalno, enkrat (zamrzne cene, da vsi zagoni delajo na istih podatkih):
    python testing/scripts/iskanje_vstopov.py zamrzni

Na vozlišču (en kos mreže):
    python testing/scripts/iskanje_vstopov.py racunaj --kos 0 --kosov 64 --procesov 32

Enota dela je ena nastavitev osnovnega vstopa (mreža A). Zanjo se strategija
požene enkrat na sredstvo, vsi zgodnji delni vstopi (B x delež x izhod) pa se
izračunajo kot plast nad njo z vektorskim izračunom rokava.

Izhod na kos: testing/data/iskanje/rezultati/kos_XXXX.npz
"""
from __future__ import annotations

import argparse
import itertools
import json
import os
import pickle
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
for _p in (ROOT, ROOT / "lean"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from diversitas.config import LeanConfig  # noqa: E402
from diversitas.strategy import S_BULL, run_strategy  # noqa: E402
from shared.warmup import trim_warmup  # noqa: E402

DATA = ROOT / "testing" / "data" / "iskanje"
KNJIGA = {"BTC": 0.5, "ETH": 0.1, "SOL": 0.1, "BNB": 0.1, "LINK": 0.1, "HYPE": 0.1}
FEE = 0.003
FLOOR = 0.05
TZ = "UTC"
OKNA = {"izbira": ("2021-12-01", "2025-11-30"), "preverba": ("2025-12-01", "2026-11-21"),
        "3let": ("2023-12-01", "2026-11-21"), "5let": ("2021-12-01", "2026-11-21")}
MERILA = ["ujeto", "dni_do_pol", "ujetih_vzponov", "lazni_na_leto", "lazni_izguba", "posli_na_leto", "cagr", "maxdd"]

# ---------------------------------------------------------------- mreže
A_GRID = [dict(donchian_period=dp, donchian_top_frac=tf, track_slope_bars=sb, confirm_bars=cb, reentry_hold=rh)
          for dp, tf, sb, cb, rh in itertools.product([10, 15, 20, 30], [0.6, 0.75, 0.9], [5, 10, 15], [1, 2, 3], [0, 15])]
B_LIST = ([("btc", {})] + [("razmerje", {"n": n}) for n in (20, 40, 60)]
          + [("kratki_donchian", {"n": n, "q": q}) for n in (5, 10, 15) for q in (0.75, 0.9)]
          + [("ema", {"l": l}) for l in (10, 20, 50)] + [("visji_dno", {})]
          + [("volumen", {"k": k}) for k in (1.5, 2.0, 3.0)] + [("umiritev", {"q": q}) for q in (0.8, 1.0)]
          + [("btc+razmerje", {"n": 20}), ("btc+kratki_donchian", {"n": 10, "q": 0.75}),
             ("btc+ema", {"l": 20}), ("btc+volumen", {"k": 2.0})])
DELEZI = [0.25, 0.5]
IZHODI = ["znak", "t20", "t40"]
OVERLAYS = [None] + [(bi, d, iz) for bi in range(len(B_LIST)) for d in DELEZI for iz in IZHODI]


def opis_overlay(o):
    if o is None:
        return "brez"
    b, p = B_LIST[o[0]]
    return f"{b} {p} {int(o[1] * 100)}% {o[2]}"


# ---------------------------------------------------------------- podatki
def zamrzni() -> None:
    sys.path.insert(0, str(ROOT / "testing" / "scripts"))
    from hedged_motor import ab
    from hedged_robustnost import oos_cene
    from hedged_tretji import dodatne_cene
    px = ab.cene()
    oos = {k: v for k, v in {**oos_cene(), **dodatne_cene()}.items() if k not in px}
    DATA.mkdir(parents=True, exist_ok=True)
    with open(DATA / "cene.pkl", "wb") as f:
        pickle.dump({"knjiga": px, "oos": oos}, f)
    meta = {"knjiga": list(px), "oos": list(oos), "A": len(A_GRID), "overlays": len(OVERLAYS),
            "kombinacij": len(A_GRID) * len(OVERLAYS)}
    (DATA / "meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    print(meta)


_CENE = None


def cene():
    global _CENE
    if _CENE is None:
        with open(DATA / "cene.pkl", "rb") as f:
            _CENE = pickle.load(f)
    return _CENE


# ---------------------------------------------------------------- znaki
def maske(df: pd.DataFrame, btc_close: pd.Series, btc_bull: pd.Series, je_btc: bool) -> dict:
    c, h, l_, v = df["close"], df["high"], df["low"], df["volume"]
    lr = np.log(c).diff()
    out = {}
    bb = btc_bull.reindex(df.index).ffill().fillna(False).astype(bool)
    bc = btc_close.reindex(df.index).ffill()
    f = pd.Series(False, index=df.index)
    for i, (name, p) in enumerate(B_LIST):
        if name == "btc":
            m = f if je_btc else bb
        elif name.startswith("razmerje"):
            r = c / bc
            m = f if je_btc else r > r.rolling(p["n"]).max().shift(1)
        elif name.startswith("kratki_donchian"):
            hi, lo = h.rolling(p["n"]).max(), l_.rolling(p["n"]).min()
            m = (c - lo) / (hi - lo) > p["q"]
        elif name == "ema":
            e = c.ewm(span=p["l"], adjust=False).mean()
            m = (c > e) & (e > e.shift(5))
        elif name == "visji_dno":
            m = (l_.rolling(20).min() > l_.shift(20).rolling(40).min()) & (c >= h.rolling(10).max().shift(1))
        elif name == "volumen":
            m = (v > p["k"] * v.rolling(20).mean()) & (c > c.shift(1))
        elif name == "umiritev":
            m = (lr.rolling(20).std() < p["q"] * lr.rolling(60).std()) & (c > c.shift(20))
        else:  # btc+X
            sub = name.split("+")[1]
            j = next(k for k, (nm, pp) in enumerate(B_LIST) if nm == sub and pp == p)
            m = f if je_btc else (bb & pd.Series(out[j], index=df.index))
        out[i] = m.fillna(False).to_numpy(bool)
    return out


def lepljiva(m: np.ndarray, bull: np.ndarray, close: np.ndarray, dni: int, stop: float = -0.10) -> np.ndarray:
    """Delni vstop ob vzponu znaka, drži do `dni`, do polnega vstopa ali do -10 %."""
    n = len(m)
    out = np.zeros(n, bool)
    i = 0
    while i < n:
        if m[i] and not bull[i] and (i == 0 or not m[i - 1]):
            # Pozicija na dan j se odloči ob zaključku dneva j-1: vstopna cena je
            # zaključek dneva pred vstopom, izguba se meri do včerajšnjega zaključka.
            p0 = close[i - 1] if i > 0 else close[i]
            j = i
            while j < n and j - i < dni and not bull[j] and (j == i or close[j - 1] / p0 - 1 > stop):
                out[j] = True
                j += 1
            i = max(j, i + 1)
        else:
            i += 1
    return out


# ---------------------------------------------------------------- rokav
def rokav(level: np.ndarray, r: np.ndarray):
    """Dnevni donos rokava in posli, z drsenjem med posli (kot produkcija)."""
    n = len(level)
    ch = np.r_[True, level[1:] != level[:-1]]
    seg = np.cumsum(ch) - 1
    starts = np.flatnonzero(ch)
    lr = np.log1p(r)
    cs = np.cumsum(lr)
    base = np.r_[0.0, cs][starts][seg]           # cs pred začetkom segmenta
    G = np.exp(cs - base)
    L = level
    fac = L * G + 1 - L
    prev = np.r_[1.0, fac[:-1]]
    prev[starts] = 1.0
    sr = fac / prev - 1
    # posli na začetku segmentov
    trd = np.zeros(n)
    for k in range(1, len(starts)):
        s = starts[k]
        Lp, Gp = level[s - 1], G[s - 1]
        held = Lp * Gp / (Lp * Gp + 1 - Lp)
        trd[s] = abs(level[s] - held)
    return sr - trd * FEE, trd


def donosi(df: pd.DataFrame) -> np.ndarray:
    r = df["close"].pct_change().to_numpy(float).copy()
    if "prev_close" in df.columns and pd.notna(df["prev_close"].iloc[0]):
        r[0] = df["close"].iloc[0] / df["prev_close"].iloc[0] - 1.0
    return np.nan_to_num(r)


def vzponi(close: np.ndarray, gor=0.30, dol=0.20):
    out = []
    t_i, t_p = 0, close[0]
    pk_i = None
    for i, p in enumerate(close):
        if pk_i is None:
            if p < t_p:
                t_i, t_p = i, p
            elif p >= t_p * (1 + gor):
                pk_i = i
        else:
            if p > close[pk_i]:
                pk_i = i
            elif p <= close[pk_i] * (1 - dol):
                out.append((t_i, pk_i))
                t_i, t_p, pk_i = i, p, None
    if pk_i is not None:
        out.append((t_i, pk_i))
    return out


def merila(level, r, close, idx, od, do, sr, trd):
    m = (idx >= od) & (idx <= do)
    if m.sum() < 120:
        return None
    L, rr, cc = level[m], r[m], close[m]
    sr, trd = sr[m], trd[m]
    let = m.sum() / 365.0
    eq = np.cumprod(1 + sr)
    dd = (eq / np.maximum.accumulate(eq) - 1).min()
    cagr = eq[-1] ** (1 / let) - 1
    uj, dni, ujetih = [], [], 0
    sw = vzponi(cc)
    for a, b in sw:
        tot = np.log1p(rr[a + 1:b + 1]).sum()
        if tot <= 0:
            continue
        uj.append(np.log1p(L[a + 1:b + 1] * rr[a + 1:b + 1]).sum() / tot)
        k = np.flatnonzero(L[a:b + 1] >= 0.5)
        dni.append(k[0] if len(k) else b - a)
        ujetih += len(k) > 0
    vh = np.flatnonzero((L[1:] > FLOOR + 1e-9) & (L[:-1] <= FLOOR + 1e-9)) + 1
    laz = [cc[min(i + 30, len(cc) - 1)] / cc[i] - 1 for i in vh if i + 30 < len(cc)]
    laz = [x for x in laz if x < 0]
    return [np.mean(uj) if uj else np.nan, np.median(dni) if dni else np.nan,
            ujetih / len(sw) if sw else np.nan, len(laz) / let, np.mean(laz) if laz else 0.0,
            (trd > 1e-6).sum() / let, cagr, dd]


# ---------------------------------------------------------------- en A
def obdelaj_A(ai: int):
    t0 = time.time()
    C = cene()
    cfg = replace(LeanConfig(), alt_btc_mix=False, use_vol_sizing=False, alt_btc_hedged=False, **A_GRID[ai])
    vsa = {**C["knjiga"], **C["oos"]}
    sim = list(vsa)
    dfs = {}
    for s in sim:
        try:
            dfs[s] = trim_warmup(run_strategy(vsa[s], config=cfg).df)
        except Exception:  # noqa: BLE001
            dfs[s] = None
    btc = dfs["BTC"]
    btc_bull = btc["signal_state"] == S_BULL
    okna = {k: (pd.Timestamp(a, tz=TZ), pd.Timestamp(b, tz=TZ)) for k, (a, b) in OKNA.items()}
    R = np.full((len(OVERLAYS), len(sim), len(okna), len(MERILA)), np.nan, np.float32)
    iz0, iz1 = okna["izbira"]
    dni_iz = pd.date_range(iz0, iz1, freq="D")
    for si, s in enumerate(sim):
        df = dfs[s]
        if df is None or len(df) < 200:
            continue
        idx = df.index
        close = df["close"].to_numpy(float)
        r = donosi(df)
        bull = (df["prev_signal_state"] == S_BULL).to_numpy()
        mk = maske(df, btc["close"], btc_bull, s == "BTC")
        lep = {}
        for oi, o in enumerate(OVERLAYS):
            if o is None:
                part = np.zeros(len(df), bool)
                frac = 0.0
            else:
                bi, frac, izh = o
                act = np.r_[False, mk[bi][:-1]]          # znak ob zaključku t velja od t+1
                if izh == "znak":
                    part = act & ~bull
                else:
                    key = (bi, izh)
                    if key not in lep:
                        lep[key] = lepljiva(act, bull, close, int(izh[1:]))
                    part = lep[key]
            level = np.where(bull, 1.0, np.where(part, frac, FLOOR))
            sr, trd = rokav(level, r)
            for wi, (od, do) in enumerate(okna.values()):
                res = merila(level, r, close, idx, od, do, sr, trd)
                if res is not None:
                    R[oi, si, wi] = res
    # knjiga: vrednost = vsota uteži x kumulativa rokava, brez uravnavanja
    return ai, R, sim, time.time() - t0, dfs_book_returns(ai, dfs, btc, btc_bull, dni_iz)


def dfs_book_returns(ai, dfs, btc, btc_bull, dni):
    """Dnevni donos knjige v oknu izbire za vse plasti (za PBO in Calmar knjige)."""
    out = np.zeros((len(OVERLAYS), len(dni)), np.float32)
    vals = np.zeros((len(OVERLAYS), len(dni)))
    for s, w in KNJIGA.items():
        df = dfs.get(s)
        if df is None:
            vals += w
            continue
        idx = df.index
        close = df["close"].to_numpy(float)
        r = donosi(df)
        bull = (df["prev_signal_state"] == S_BULL).to_numpy()
        mk = maske(df, btc["close"], btc_bull, s == "BTC")
        m = (idx >= dni[0]) & (idx <= dni[-1])
        lep = {}
        for oi, o in enumerate(OVERLAYS):
            if o is None:
                part, frac = np.zeros(len(df), bool), 0.0
            else:
                bi, frac, izh = o
                act = np.r_[False, mk[bi][:-1]]
                if izh == "znak":
                    part = act & ~bull
                else:
                    if (bi, izh) not in lep:
                        lep[(bi, izh)] = lepljiva(act, bull, close, int(izh[1:]))
                    part = lep[(bi, izh)]
            level = np.where(bull, 1.0, np.where(part, frac, FLOOR))
            sr, _ = rokav(level, r)
            s_ = pd.Series(sr[m], index=idx[m]).reindex(dni).fillna(0.0).to_numpy()
            vals[oi] += w * np.cumprod(1 + s_)
    out[:, 0] = vals[:, 0] - 1
    out[:, 1:] = vals[:, 1:] / vals[:, :-1] - 1
    return out


def racunaj(kos: int, kosov: int, procesov: int) -> None:
    moje = [i for i in range(len(A_GRID)) if i % kosov == kos]
    izh = DATA / "rezultati"
    izh.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    R_all, K_all, ids = [], [], []
    sim = None
    with ProcessPoolExecutor(max_workers=procesov) as ex:
        for ai, R, sim_, dt, K in ex.map(obdelaj_A, moje):
            R_all.append(R)
            K_all.append(K)
            ids.append(ai)
            sim = sim_
            print(f"A {ai} ({len(ids)}/{len(moje)}) {dt:.1f} s, skupaj {time.time() - t0:.0f} s", flush=True)
    np.savez_compressed(izh / f"kos_{kos:04d}.npz", R=np.stack(R_all), K=np.stack(K_all), A=np.array(ids),
                        sredstva=np.array(sim), okna=np.array(list(OKNA)), merila=np.array(MERILA))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("ukaz", choices=["zamrzni", "racunaj", "cas"])
    ap.add_argument("--kos", type=int, default=0)
    ap.add_argument("--kosov", type=int, default=1)
    ap.add_argument("--procesov", type=int, default=os.cpu_count() or 1)
    a = ap.parse_args()
    if a.ukaz == "zamrzni":
        zamrzni()
    elif a.ukaz == "cas":
        ai = A_GRID.index(dict(donchian_period=20, donchian_top_frac=0.75, track_slope_bars=10, confirm_bars=3, reentry_hold=15))
        t = time.time()
        _, R, sim, dt, K = obdelaj_A(ai)
        print(f"ena nastavitev A: {time.time() - t:.1f} s, sredstev {len(sim)}, plasti {len(OVERLAYS)}")
        print(f"cela mreža: {len(A_GRID)} x {dt:.0f} s = {len(A_GRID) * dt / 3600:.1f} CPU-ur")
        o0 = R[0]
        print("osnova knjiga, izbira:", {MERILA[j]: float(np.nanmean(o0[:6, 0, j])) for j in range(len(MERILA))})
    else:
        racunaj(a.kos, a.kosov, a.procesov)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
