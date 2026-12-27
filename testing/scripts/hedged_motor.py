"""Skupni motor za test tretjega stanja HEDGED (nacrt_hedged_vstop.md).

Strategija Lean ostane nespremenjena: isti signal BULL/BEAR, isti izstopi.
Doda se le vmesna stopnja pozicije, ko je signal BEAR in velja kandidat za
HEDGED. Vse se odloca ob zakljucku dneva t in velja od dneva t+1, tako kot
prev_signal_state v produkciji.

Kandidati (ob zakljucku dneva, samo ko je signal BEAR):
    H1  bull_condition drzi, strategija caka le na potrditev ali premor
    H2  zakljucek nad pasom tracklina (above_tl)
    H3  vsaj 3 od 4: above_tl, track_rising_window, regime_ok, donchian_ok
    H4  hitri signal noter: 20-dnevni donos > 0 (Goulding, Harvey, Mazzoleni,
        stanje "Rebound": pocasni signal ven, hitri noter). 20 je obstojeca
        dolzina Donchiana, ne nov parameter.
"""
from __future__ import annotations

import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "lean"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from diversitas.config import LeanConfig  # noqa: E402
from diversitas.strategy import S_BULL, position, run_strategy, traded_fraction  # noqa: E402
from shared.warmup import trim_warmup  # noqa: E402
from testing.scripts import alti_po_btc_signalu as ab  # noqa: E402
from testing.scripts.alti_parametri2 import sortino  # noqa: E402

CFG = LeanConfig()
FLOOR = CFG.bear_alloc_pct / 100.0
FEE = ab.FEE
UTEZI = ab.UTEZI
SREDSTVA = list(UTEZI)
VAL = pd.Timestamp("2023-06-01", tz="UTC")
HOLDOUT = ab.HOLDOUT
SVEZE = ab.SVEZE


def nalozi():
    px = ab.cene()
    tr = {s: trim_warmup(run_strategy(px[s], config=CFG).df) for s in SREDSTVA}
    return px, tr


def kandidati(df: pd.DataFrame) -> dict[str, np.ndarray]:
    bear = (df["signal_state"] != S_BULL).to_numpy()
    k = (df["above_tl"].astype(int) + df["track_rising_window"].astype(int)
         + df["regime_ok"].astype(int) + df["donchian_ok"].astype(int)).to_numpy()
    r20 = (df["close"] / df["close"].shift(CFG.donchian_period) - 1).to_numpy()
    return {
        "H1": bear & df["bull_condition"].fillna(False).to_numpy(),
        "H2": bear & df["above_tl"].fillna(False).to_numpy(),
        "H3": bear & (k >= 3),
        "H4": bear & np.nan_to_num(r20 > 0, nan=False).astype(bool),
    }


def pot(df: pd.DataFrame, hedge: np.ndarray | None, h: float = 0.5,
        floor: float = FLOOR) -> tuple[pd.Series, pd.Series]:
    """Pozicija in posli s tremi stopnjami: 1 / h / floor.

    hedge je stanje ob zakljucku dneva t; velja od t+1, tako kot signal.
    Brez hedge in pri floor = FLOOR mora vrniti tocno produkcijsko pot.
    Med stanji se ne uravnava: drzan delez drsi s ceno, posel je le ob
    spremembi stopnje.
    """
    prev = df["prev_signal_state"].to_numpy()
    bull = prev == S_BULL
    if hedge is None:
        hg = np.zeros(len(df), bool)
    else:
        hg = np.r_[False, hedge[:-1]] & ~bull
    cilj = np.where(bull, 1.0, np.where(hg, h, floor))
    r = df["close"].pct_change()
    if "prev_close" in df.columns and pd.notna(df["prev_close"].iloc[0]):
        r.iloc[0] = df["close"].iloc[0] / df["prev_close"].iloc[0] - 1.0
    ret = r.fillna(0.0).to_numpy(float)
    n = len(df)
    held = np.empty(n)
    traded = np.zeros(n)
    va, vc = cilj[0], 1.0 - cilj[0]
    lev = cilj[0]
    for i in range(n):
        if cilj[i] != lev:
            tot = va + vc
            t = cilj[i] * tot
            traded[i] = abs(t - va) / tot
            va, vc = t, tot - t
            lev = cilj[i]
        tot = va + vc
        held[i] = va / tot
        va *= 1.0 + ret[i]
    return pd.Series(held, index=df.index), pd.Series(traded, index=df.index)


def neto(df, pos, trd, fee=FEE) -> pd.Series:
    r = df["close"].pct_change().fillna(0.0)
    if "prev_close" in df.columns and pd.notna(df["prev_close"].iloc[0]):
        r.iloc[0] = df["close"].iloc[0] / df["prev_close"].iloc[0] - 1.0
    return pos * r - trd * fee / 100.0


def preveri_kontrolo(tr) -> None:
    for s, df in tr.items():
        p0, t0 = position(df, CFG), traded_fraction(df, CFG).fillna(0.0)
        p1, t1 = pot(df, None)
        assert np.allclose(p0.to_numpy(), p1.to_numpy()), s
        assert np.allclose(t0.to_numpy(), t1.to_numpy()), s


def metrike(r: pd.Series, pos: pd.Series | None = None, trd: pd.Series | None = None) -> dict:
    x = r.to_numpy(float)
    if len(x) < 30:
        return {}
    eq = np.cumprod(1 + x)
    dd = eq / np.maximum.accumulate(eq) - 1
    cagr = eq[-1] ** (365 / len(x)) - 1
    sd = x.std(ddof=1)
    o = {"sortino": round(float(sortino(x)), 3),
         "sharpe": round(float(x.mean() / sd * np.sqrt(365)) if sd > 0 else np.nan, 3),
         "cagr": round(cagr * 100, 1), "maxdd": round(dd.min() * 100, 1),
         "calmar": round(cagr / abs(dd.min()), 2) if dd.min() < 0 else np.nan,
         "ulcer": round(float(np.sqrt(np.mean((dd * 100) ** 2))), 1),
         "mult": round(float(eq[-1]), 2), "dni": len(x)}
    if pos is not None:
        o["izpost"] = round(float(pos.mean() * 100), 1)
    if trd is not None:
        o["promet"] = round(float(trd.sum()), 1)
        o["posli"] = int((trd > 0).sum())
    return o


def zajem(r_asset: pd.Series, pos: pd.Series) -> dict:
    up = r_asset > 0
    a = r_asset.to_numpy(float)
    p = pos.to_numpy(float)
    u = (a[up] * p[up]).sum() / a[up].sum()
    d = (a[~up] * p[~up]).sum() / a[~up].sum()
    return {"zajem_gor": round(u * 100, 1), "zajem_dol": round(d * 100, 1),
            "izpost": round(p.mean() * 100, 1),
            "razmerje": round(u / d, 2) if d > 0 else np.nan}
