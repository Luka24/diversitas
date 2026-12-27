"""Spremljanje naprej po vnaprej zapisanem merilu (testing/predreg_spremljanje.md).

    python testing/scripts/spremljanje.py

Vsakic prenese SVEZE cene (nic ne zamrzne) in izpise stanje obeh spremljanih
idej. Pred datumom odlocitve je izpis samo informativen.
"""
from __future__ import annotations

import sys
import warnings
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "lean", ROOT / "testing" / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from diversitas.config import LeanConfig  # noqa: E402
from diversitas.strategy import position, run_strategy, traded_fraction  # noqa: E402
from shared.data_source import _binance_fetch, _coinbase_fetch, fetch_candles  # noqa: E402
from shared.warmup import trim_warmup  # noqa: E402
from testing.scripts.alti_parametri2 import sortino  # noqa: E402
from testing.scripts import alti_po_btc_signalu as ab  # noqa: E402

E_OD = pd.Timestamp("2026-08-31", tz="UTC")
N_OD = pd.Timestamp("2026-11-22", tz="UTC")
ODLOCITEV_1 = pd.Timestamp("2027-05-31", tz="UTC")
PODALJSEK_1 = pd.Timestamp("2027-11-30", tz="UTC")
PREM_OD = pd.Timestamp("2026-11-22", tz="UTC")
ODLOCITEV_2 = pd.Timestamp("2027-11-30", tz="UTC")
FEE = 0.0030


def cene_sveze() -> dict:
    sm = dict(LeanConfig().symbol_map)
    for s in ("SOL", "LINK"):
        sm.setdefault(s, {"coinbase": f"{s}-USD", "yahoo": f"{s}-USD"})
    sm["HYPE"] = {"hyperliquid": "HYPE"}
    sm.setdefault("BNB", {"yahoo": "BNB-USD"})
    cfg = replace(LeanConfig(), symbol_map=sm)
    danes = pd.Timestamp.now(tz="UTC").normalize()
    out = {}
    for s, vir in ab.VIRI.items():
        df = fetch_candles(s, "1d", bars=4000, config=cfg, prefer=vir, strict=True)
        if df.index.tz is None:
            df.index = df.index.tz_localize("UTC")
        out[s] = df[df.index < danes]                # samo zaprte svece
    return out


def boot_delez(a: pd.Series, b: pd.Series, n_boot=2000, blok=20, seme=7) -> tuple[float, float]:
    """Isti parni blok-bootstrap kot ab.ci; vrne d in delez ponovitev z d <= 0."""
    x, y = a.to_numpy(float), b.to_numpy(float)
    d = sortino(x) - sortino(y)
    rng = np.random.default_rng(seme)
    n = len(x)
    out = np.empty(n_boot)
    for k in range(n_boot):
        idx = np.empty(n, dtype=np.int64)
        i = 0
        while i < n:
            zac = rng.integers(0, n)
            dolz = min(rng.geometric(1.0 / blok), n - i)
            idx[i:i + dolz] = (zac + np.arange(dolz)) % n
            i += dolz
        out[k] = sortino(x[idx]) - sortino(y[idx])
    return float(d), float(np.mean(out[~np.isnan(out)] <= 0))


def maxdd(r: pd.Series) -> float:
    e = (1 + r).cumprod()
    return float((e / e.cummax() - 1).min() * 100)


def ideja1(px: dict) -> None:
    var, tr = ab.poti(px)
    idx = tr["BTC"].index
    idx = idx[idx >= tr["ETH"].index[0]]
    A, _ = ab.knjiga(var["A"], px, ab.UTEZI, idx)
    B, _ = ab.knjiga(var["B"], px, ab.UTEZI, idx)
    konec = idx[-1]
    print(f"\n1  ALTI PO BTC SIGNALU   zadnji zaprt dan {konec.date()}, odlocitev {ODLOCITEV_1.date()}")
    res = {}
    for ime, od in (("E", E_OD), ("N", N_OD)):
        ii = idx[(idx >= od) & (idx <= PODALJSEK_1)]
        if len(ii) < 30:
            print(f"   okno {ime}: sele {len(ii)} dni, premalo za Sortino")
            res[ime] = None
            continue
        d, delez = boot_delez(B.reindex(ii), A.reindex(ii))
        ra, rb = float((1 + A.reindex(ii)).prod() - 1) * 100, float((1 + B.reindex(ii)).prod() - 1) * 100
        res[ime] = {"d": d, "delez": delez, "ddA": maxdd(A.reindex(ii)), "ddB": maxdd(B.reindex(ii))}
        print(f"   okno {ime} ({od.date()} -> {ii[-1].date()}, {len(ii)} dni): donos A {ra:+.1f} %, B {rb:+.1f} %; "
              f"d Sortino B-A {d:+.3f}, delez d<=0 {delez * 100:.0f} %; padec A {res[ime]['ddA']:.1f} %, B {res[ime]['ddB']:.1f} %")
    if konec < ODLOCITEV_1:
        print(f"   -> se {(ODLOCITEV_1 - konec).days} dni do odlocitve; izpis je samo informativen")
        return
    e, n = res.get("E"), res.get("N")
    p1 = e is not None and e["d"] > 0
    p2 = n is not None and n["d"] > 0
    p3 = e is not None and e["delez"] < 0.20
    p4 = e is not None and e["ddB"] >= e["ddA"] - 5.0
    print(f"   pogoji: 1 {p1}  2 {p2}  3 {p3}  4 {p4}")
    if p1 and p2 and p3 and p4:
        print("   -> SPREJETA")
    elif p1 and p2 and konec < PODALJSEK_1:
        print(f"   -> PODALJSANA do {PODALJSEK_1.date()}")
    else:
        print("   -> ZAVRNJENA, spremljanje se konca")


def ideja2(px: dict) -> None:
    btc = px["BTC"]
    danes = pd.Timestamp.now(tz="UTC").normalize()
    bn = _binance_fetch("BTCUSDT", "1d", 800)
    us = _coinbase_fetch("USDT-USD", "1d", 800)
    for x in (bn, us):
        if x.index.tz is None:
            x.index = x.index.tz_localize("UTC")
    bn, us = bn[bn.index < danes]["close"], us[us.index < danes]["close"]
    for s_ in (bn, us):
        s_.index = s_.index.normalize()
    cb = btc["close"].copy()
    cb.index = cb.index.normalize()
    prem = cb / (bn.reindex(cb.index) * us.reindex(cb.index)) - 1
    cfg = LeanConfig()
    df = trim_warmup(run_strategy(btc, config=cfg).df)
    df.index = df.index.normalize()
    pos = position(df, cfg)
    tf = traded_fraction(df, cfg).fillna(0.0)
    ret = df["close"].pct_change().fillna(0.0)
    p7 = prem.rolling(7).mean().reindex(df.index)
    ok = p7.shift(1) > 0
    floor = cfg.bear_alloc_pct / 100
    pos_f = pd.Series(np.where(ok, pos, np.minimum(pos, floor)), index=df.index)
    lean = pos * ret - tf * FEE
    filt = pos_f * ret - pos_f.diff().abs().fillna(0.0) * FEE
    ii = df.index[(df.index >= PREM_OD) & (df.index <= ODLOCITEV_2) & p7.notna().to_numpy()]
    print(f"\n2  COINBASE PREMIJA (BTC rokav)   zadnji zaprt dan {df.index[-1].date()}, odlocitev {ODLOCITEV_2.date()}")
    print(f"   zadnja premija {prem.iloc[-1] * 100:+.3f} %, 7-dnevno povprecje {p7.iloc[-1] * 100:+.3f} %")
    if len(ii) < 30:
        print(f"   sele {len(ii)} dni, premalo za Sortino")
        return
    d, delez = boot_delez(filt.reindex(ii), lean.reindex(ii))
    print(f"   {len(ii)} dni: d Sortino filter-Lean {d:+.3f}, delez d<=0 {delez * 100:.0f} %, "
          f"filter posegel {int(((pos > .5) & ~ok).reindex(ii).sum())} dni")
    if df.index[-1] < ODLOCITEV_2:
        print("   -> pred odlocitvijo, samo informativno")
    else:
        print("   ->", "nov test na ravni knjige" if (d > 0 and delez < 0.20) else "ZAVRNJENA")


H5_OD = pd.Timestamp("2026-11-22", tz="UTC")
ODLOCITEV_4 = pd.Timestamp("2027-11-30", tz="UTC")


def ideja4(px: dict) -> None:
    """HEDGED H5 in ciljanje volatilnosti 90 % (predreg_spremljanje.md, 2026-12-14)."""
    from hedged_motor import S_BULL as SB, pot
    from hedged_volt import pot_vol

    cfg = LeanConfig()
    tr = {s: trim_warmup(run_strategy(px[s], config=cfg).df) for s in ab.UTEZI}
    idx = tr["BTC"].index
    idx = idx[idx >= tr["ETH"].index[0]]
    btc_bull = tr["BTC"]["signal_state"] == SB
    A = {s: pot(df, None) + (df,) for s, df in tr.items()}
    H5 = {}
    for s, df in tr.items():
        if s == "BTC":
            H5[s] = A[s]
            continue
        bb = btc_bull.reindex(df.index).fillna(False).to_numpy()
        H5[s] = pot(df, (df["signal_state"] != SB).to_numpy() & bb) + (df,)
    V = {s: pot_vol(df, 0.90) + (df,) for s, df in tr.items()}
    rA, _ = ab.knjiga(A, px, ab.UTEZI, idx)
    rH, _ = ab.knjiga(H5, px, ab.UTEZI, idx)
    rV, _ = ab.knjiga(V, px, ab.UTEZI, idx)
    ii = idx[(idx >= H5_OD) & (idx <= ODLOCITEV_4)]
    print(f"\n4  HEDGED H5 IN CILJANJE VOLATILNOSTI 90 %   zadnji zaprt dan {idx[-1].date()}, odlocitev {ODLOCITEV_4.date()}")
    if len(ii) < 30:
        print(f"   sele {len(ii)} dni, premalo za Sortino")
        return
    a, h, v = rA.reindex(ii), rH.reindex(ii), rV.reindex(ii)
    leto = 365 / len(ii)
    cg = lambda r: float((1 + r).prod() ** leto - 1) * 100  # noqa: E731
    dh, delh = boot_delez(h, a)
    dv, _ = boot_delez(v, a)
    print(f"   {len(ii)} dni | A: donos letno {cg(a):+.1f} %, padec {maxdd(a):.1f} %")
    print(f"   H5: d Sortino {dh:+.3f}, delez d<=0 {delh * 100:.0f} %, padec {maxdd(h):.1f} %")
    print(f"   V90: d Sortino {dv:+.3f}, donos letno {cg(v):+.1f} %, padec {maxdd(v):.1f} %")
    if idx[-1] < ODLOCITEV_4:
        print("   -> pred odlocitvijo, samo informativno")
        return
    # kovanci izven knjige: H5 proti kontroli z enako izpostavljenostjo
    from hedged_robustnost import OOS, h5_maska
    from hedged_vstop import kontrola_enaka_izp
    from hedged_motor import neto
    sm = dict(cfg.symbol_map)
    for s_ in OOS:
        sm.setdefault(s_, {"binance": f"{s_}USDT"})
    cfg_o = replace(cfg, symbol_map=sm)
    zm, n_o = 0, 0
    for s_ in OOS:
        try:
            raw = fetch_candles(s_, "1d", bars=4000, config=cfg_o, prefer="binance", strict=True)
        except Exception:  # noqa: BLE001
            continue
        if raw.index.tz is None:
            raw.index = raw.index.tz_localize("UTC")
        raw = raw[raw.index < pd.Timestamp.now(tz="UTC").normalize()]
        df = trim_warmup(run_strategy(raw, config=cfg).df)
        p5, t5 = pot(df, h5_maska(df, btc_bull))
        pk, tk, _ = kontrola_enaka_izp(df, float(p5.mean()))
        jj = df.index[(df.index >= H5_OD) & (df.index <= ODLOCITEV_4)]
        r5, rk = neto(df, p5, t5).reindex(jj), neto(df, pk, tk).reindex(jj)
        n_o += 1
        zm += sortino(r5.to_numpy()) > sortino(rk.to_numpy())
    print(f"   H5 izven knjige: boljsi od enake izpostavljenosti pri {zm} od {n_o}")
    ok_h = dh >= -0.10 and maxdd(h) >= maxdd(a) - 5 and zm >= 8
    ok_v = maxdd(v) > maxdd(a) and cg(v) >= cg(a) - 3 and dv >= -0.05
    print("   H5 ->", "nov test na zgodovini" if ok_h else "ZAVRNJENA")
    if maxdd(a) > -15:
        print("   V90 -> brez padca knjige 15 %, PODALJSANA za 12 mesecev")
    else:
        print("   V90 ->", "nov test na zgodovini" if ok_v else "ZAVRNJENA")


UVEDBA_OD = pd.Timestamp("2026-12-15", tz="UTC")
UVEDBA_ODLOCITEV = pd.Timestamp("2027-06-15", tz="UTC")
UVEDBA_KONEC = pd.Timestamp("2027-12-15", tz="UTC")


def uvedba(px: dict) -> None:
    """MIX+V90, umaknjen 2026-12-27 po odlocitvi uporabnika; samo za informacijo."""
    novo = replace(LeanConfig(), alt_btc_mix=True, use_vol_sizing=True)
    staro = replace(novo, alt_btc_mix=False, use_vol_sizing=False)

    def knj(cfg):
        rok = {}
        for s_ in ab.UTEZI:
            df = trim_warmup(run_strategy(px[s_], btc_daily=px["BTC"] if s_ != "BTC" else None, config=cfg).df)
            rok[s_] = (position(df, cfg), traded_fraction(df, cfg).fillna(0.0), df)
        i = rok["BTC"][2].index
        i = i[i >= rok["ETH"][2].index[0]]
        return ab.knjiga(rok, px, ab.UTEZI, i)[0]

    rn, rs = knj(novo), knj(staro)
    ii = rn.index[(rn.index >= UVEDBA_OD) & (rn.index <= UVEDBA_KONEC)]
    print(f"\n0  UMAKNJENO MIX+V90, samo informativno (od {UVEDBA_OD.date()}), odlocitev {UVEDBA_ODLOCITEV.date()}")
    if len(ii) < 5:
        print(f"   sele {len(ii)} dni v oknu")
        return
    n, s_ = rn.reindex(ii), rs.reindex(ii)
    leto = 365 / len(ii)
    cn, cs = float((1 + n).prod() ** leto - 1) * 100, float((1 + s_).prod() ** leto - 1) * 100
    dn, ds = maxdd(n), maxdd(s_)
    print(f"   {len(ii)} dni | novo: letno {cn:+.1f} %, padec {dn:.1f} % | staro: letno {cs:+.1f} %, padec {ds:.1f} %")
    if dn < ds - 8:
        print("   -> UMIK TAKOJ: padec novega globlji za vec kot 8 tock")
        return
    if ii[-1] < UVEDBA_ODLOCITEV:
        print("   -> pred odlocitvijo, samo informativno")
        return
    if cn < cs - 5 or dn < ds - 5:
        print("   -> UMIK na staro (pogoj iz predreg_spremljanje.md)")
    else:
        print("   -> ostane, spremljanje do", UVEDBA_KONEC.date())


def main() -> int:
    px = cene_sveze()
    for s, df in px.items():
        print(f"  {s:5s} {ab.VIRI[s]:12s} do {df.index[-1].date()}")
    uvedba(px)
    ideja1(px)
    ideja2(px)
    ideja4(px)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
