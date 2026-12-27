"""Alti po BTC signalu namesto po lastnem.

    python testing/scripts/alti_po_btc_signalu.py

OD KOD IDEJA
Analiza vodenja in zaostajanja (lead_lag.py) ni nasla nobenega uporabnega
statisticnega zamika: ne dnevno, ne urno, ne od makra. Je pa v delu 5 pokazala,
da ima vsak od ETH, SOL, BNB, LINK visji Sortino, ce trguje po BTC-jevem Lean
signalu kot po svojem, tako v nacrtovalnem oknu kot v hold-outu. HYPE ne.

To ni zamik cene, ampak razmerje signal/sum: BTC je najmanj hrupna serija v
skupini, alt pa svoj trend kaze z vec laznimi preboji. Isti trend, cistejsi
odcitek.

Ta skripta to preveri na ravni KNJIGE, tako kot jo racuna dashboard sestave.

════════════════════════════════════════════════════════════════════════════
VNAPREJ ZAPISANO MERILO  --  zapisano PRED prvim zagonom

Knjiga: BTC 50 %, ETH, SOL, BNB, LINK, HYPE po 10 %, fiksni rokavi brez
uravnavanja, dno 5 %, 0,30 % na stran. Alt vstopi v knjigo sele, ko bi imel
svoj signal (po ogrevanju), v OBEH razlicicah enako, da BTC signal ne dobi
prednosti zgodnejsega vstopa.

PRIMARNA primerjava: B (alti po BTC signalu) proti A (danes).
Sprejeta je, ce velja vse:
  1  celo okno: d Sortino > 0 in spodnja meja 90 % blok-bootstrap IZ > 0
  2  hold-out (od 2025-04-01): d Sortino >= 0
  3  svez hold-out (od 2026-08-31, podatki, ki jih nihce se ni videl):
     samo porocano, premalo dni za sodbo
  4  najhujsi padec knjige se ne poglobi za vec kot 5 odstotnih tock
  5  posamezno: alt po BTC signalu ima visji Sortino kot po svojem pri vsaj
     4 od 5 altov, v nacrtu in v hold-outu loceno

C (100 % BTC) in D (lasten ALI BTC) sta referenca oziroma obcutljivost.
════════════════════════════════════════════════════════════════════════════
"""
from __future__ import annotations

import json
import sys
import warnings
from dataclasses import replace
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
from shared.data_source import fetch_candles  # noqa: E402
from shared.warmup import trim_warmup  # noqa: E402
from testing.scripts.alti_parametri2 import sortino  # noqa: E402

FEE, PPY = 0.30, 365
UTEZI = {"BTC": 0.50, "ETH": 0.10, "SOL": 0.10, "BNB": 0.10, "LINK": 0.10, "HYPE": 0.10}
ALTI = [k for k in UTEZI if k != "BTC"]
VIRI = {"BTC": "coinbase", "ETH": "coinbase", "SOL": "coinbase", "LINK": "coinbase",
        "BNB": "yahoo", "HYPE": "hyperliquid"}       # isto kot dashboard sestave
HOLDOUT = pd.Timestamp("2025-04-01", tz="UTC")
SVEZE = pd.Timestamp("2026-08-31", tz="UTC")        # po zadnjem baru cene_alti.pkl
D = ROOT / "testing" / "data" / "lead_lag"
OUT = ROOT / "testing" / "data" / "alti_po_btc_signalu.json"


def cene() -> dict:
    sm = dict(LeanConfig().symbol_map)
    for s in ("SOL", "LINK"):
        sm.setdefault(s, {"coinbase": f"{s}-USD", "yahoo": f"{s}-USD"})
    sm["HYPE"] = {"hyperliquid": "HYPE"}
    sm.setdefault("BNB", {"yahoo": "BNB-USD"})
    cfg = replace(LeanConfig(), symbol_map=sm)
    out = {}
    today = pd.Timestamp.now(tz="UTC").normalize()
    for s, vir in VIRI.items():
        p = D / f"{s}_1d.parquet"
        if p.exists():
            out[s] = pd.read_parquet(p)
            continue
        df = fetch_candles(s, "1d", bars=4000, config=cfg, prefer=vir, strict=True)
        idx = df.index if df.index.tz is not None else df.index.tz_localize("UTC")
        df.index = idx
        df = df[df.index < today]                 # brez nezaprte svece
        df.to_parquet(p)
        out[s] = df
    return out


def poti(px: dict) -> tuple[dict, dict]:
    """Pozicije in posli po sredstvih za razlicici A in B."""
    cfg = LeanConfig()
    tr = {s: trim_warmup(run_strategy(px[s], config=cfg).df) for s in UTEZI}
    btc_prev = tr["BTC"]["prev_signal_state"]
    A, B = {}, {}
    for s, df in tr.items():
        A[s] = (position(df, cfg), traded_fraction(df, cfg).fillna(0.0), df)
        if s == "BTC":
            B[s] = A[s]
            continue
        dfb = df.copy()
        dfb["prev_signal_state"] = btc_prev.reindex(dfb.index)
        dfb["signal_state"] = dfb["prev_signal_state"].shift(-1)
        B[s] = (position(dfb, cfg), traded_fraction(dfb, cfg).fillna(0.0), dfb)
    D_ = {}
    for s, df in tr.items():
        if s == "BTC":
            D_[s] = A[s]
            continue
        dfd = df.copy()
        own = df["prev_signal_state"] == S_BULL
        btc = btc_prev.reindex(df.index) == S_BULL
        dfd["prev_signal_state"] = np.where(own | btc, S_BULL, 3)
        D_[s] = (position(dfd, cfg), traded_fraction(dfd, cfg).fillna(0.0), dfd)
    return {"A": A, "B": B, "D": D_}, tr


def knjiga(var: dict, px: dict, utezi: dict, idx: pd.DatetimeIndex) -> tuple[pd.Series, pd.Series]:
    """Fiksni rokavi, brez uravnavanja; rokav brez signala je gotovina."""
    syms = list(utezi)
    E = np.array([utezi[s] for s in syms], float)
    E = E / E.sum()
    P = np.column_stack([var[s][0].reindex(idx).fillna(0.0).to_numpy() for s in syms])
    O = np.column_stack([var[s][1].reindex(idx).fillna(0.0).to_numpy() for s in syms])
    R = np.column_stack([px[s]["close"].pct_change().reindex(idx).fillna(0.0).to_numpy() for s in syms])
    pot = np.empty(len(idx))
    izp = np.empty(len(idx))
    for i in range(len(idx)):
        izp[i] = float((E * P[i]).sum() / E.sum())
        E = E * (1.0 + P[i] * R[i] - O[i] * FEE / 100.0)
        pot[i] = E.sum()
    r = np.r_[pot[0] - 1.0, pot[1:] / pot[:-1] - 1.0]
    return pd.Series(r, index=idx), pd.Series(izp, index=idx)


def panel(r: pd.Series) -> dict:
    r = r.to_numpy(float)
    if len(r) < 30:
        return {}
    eq = np.cumprod(1 + r)
    dd = eq / np.maximum.accumulate(eq) - 1
    return {"sortino": round(sortino(r), 3), "cagr": round((eq[-1] ** (PPY / len(r)) - 1) * 100, 1),
            "maxdd": round(dd.min() * 100, 1), "mult": round(float(eq[-1]), 2), "dni": len(r)}


def ci(a: pd.Series, b: pd.Series, n_boot=2000, blok=20, seme=7) -> tuple[float, float, float]:
    """PARNI stacionarni blok-bootstrap RAZLIKE SORTINOV.

    Ne `blok_bootstrap(a - b)` iz alti_parametri2: ta vrne Sortino serije
    razlik (dolg a, kratek b), kar je druga kolicina, in njen interval na
    tem testu ni vseboval niti tockovne ocene (d +0,05, IZ [+0,10, +1,96]).
    Tu se oba niza vzorcita z ISTIMI indeksi in se primerja Sortino z Sortinom.
    """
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
    lo, hi = np.nanpercentile(out, [5, 95])
    return float(d), float(lo), float(hi)


def main() -> int:
    px = cene()
    for s in UTEZI:
        print(f"  {s:5s} {VIRI[s]:12s} {px[s].index[0].date()} -> {px[s].index[-1].date()}  {len(px[s])} dni")
    var, tr = poti(px)
    idx = tr["BTC"].index
    idx = idx[idx >= tr["ETH"].index[0]]          # knjiga zacne, ko obstaja prvi alt
    print(f"\n  okno {idx[0].date()} -> {idx[-1].date()}, {len(idx)} dni\n")

    ser, izp = {}, {}
    for ime, v in (("A danes (lastni signali)", var["A"]), ("B alti po BTC signalu", var["B"]),
                   ("D alti: lasten ALI BTC", var["D"])):
        ser[ime], izp[ime] = knjiga(v, px, UTEZI, idx)
    ser["C 100 % BTC"], izp["C 100 % BTC"] = knjiga(var["A"], px, {"BTC": 1.0}, idx)

    okna = {"celo": idx, "nacrt": idx[idx < HOLDOUT], "holdout": idx[idx >= HOLDOUT],
            "svez (od 2026-08-31)": idx[idx >= SVEZE]}
    for y in range(2023, 2027):
        okna[str(y)] = idx[idx.year == y]
    res = {"okno": [str(idx[0].date()), str(idx[-1].date())], "knjiga": {}, "d": {}, "posamezno": {}}
    A, B = "A danes (lastni signali)", "B alti po BTC signalu"
    for o, ii in okna.items():
        print(f"  [{o}]  {ii[0].date()} -> {ii[-1].date()}")
        res["knjiga"][o] = {}
        for ime in ser:
            m = panel(ser[ime].reindex(ii))
            m["v_trgu"] = round(float(izp[ime].reindex(ii).mean() * 100), 1)
            res["knjiga"][o][ime] = m
            print(f"     {ime:28s} Sortino {m['sortino']:6.3f}  CAGR {m['cagr']:6.1f} %  "
                  f"MaxDD {m['maxdd']:6.1f} %  {m['mult']:7.2f}x  v trgu {m['v_trgu']:4.1f} %")
        if len(ii) > 60:
            d, lo, hi = ci(ser[B].reindex(ii), ser[A].reindex(ii))
            d2, lo2, hi2 = ci(ser[B].reindex(ii), ser["C 100 % BTC"].reindex(ii))
            res["d"][o] = {"B-A": [d, lo, hi], "B-C": [d2, lo2, hi2]}
            print(f"     d Sortino B-A {d:+.3f} [{lo:+.3f}, {hi:+.3f}]   B-C {d2:+.3f} [{lo2:+.3f}, {hi2:+.3f}]")
        print()

    # posamezno: rokav 100 % v altu
    print("  POSAMEZNO (alt sam, 100 %): Sortino lasten -> po BTC signalu, d [90 % IZ]")
    for s in ALTI:
        res["posamezno"][s] = {}
        for o in ("celo", "nacrt", "holdout"):
            ii = okna[o]
            ii = ii[ii >= tr[s].index[0]]
            if len(ii) < 120:
                continue
            ra, _ = knjiga(var["A"], px, {s: 1.0}, ii)
            rb, _ = knjiga(var["B"], px, {s: 1.0}, ii)
            d, lo, hi = ci(rb, ra)
            res["posamezno"][s][o] = {"lasten": sortino(ra.to_numpy()), "btc": sortino(rb.to_numpy()),
                                      "d": d, "lo": lo, "hi": hi, "dni": len(ii)}
            print(f"     {s:5s} {o:8s} {sortino(ra.to_numpy()):6.3f} -> {sortino(rb.to_numpy()):6.3f}"
                  f"   d {d:+.3f} [{lo:+.3f}, {hi:+.3f}]  n={len(ii)}")

    # sodba
    c, h = res["d"]["celo"]["B-A"], res["d"]["holdout"]["B-A"]
    dd_a, dd_b = res["knjiga"]["celo"][A]["maxdd"], res["knjiga"]["celo"][B]["maxdd"]
    zmag_n = sum(1 for s in ALTI if res["posamezno"][s].get("nacrt", {}).get("d", -1) > 0)
    nn = sum(1 for s in ALTI if "nacrt" in res["posamezno"][s])
    zmag_h = sum(1 for s in ALTI if res["posamezno"][s].get("holdout", {}).get("d", -1) > 0)
    nh = sum(1 for s in ALTI if "holdout" in res["posamezno"][s])
    pogoji = {
        "1 celo okno, IZ > 0": c[0] > 0 and c[1] > 0,
        "2 holdout d >= 0": h[0] >= 0,
        "4 padec ne globlji za > 5 pp": dd_b >= dd_a - 5.0,
        f"5 posamezno nacrt {zmag_n}/{nn}, holdout {zmag_h}/{nh} (>= 4 od 5)":
            zmag_n >= min(4, nn) and zmag_h >= min(4, nh),
    }
    print("\n  SODBA PO VNAPREJ ZAPISANEM MERILU")
    for k, v in pogoji.items():
        print(f"     {k:52s} {'DA' if v else 'NE'}")
    print(f"     padec A {dd_a} %, B {dd_b} %")
    sprejeta = all(pogoji.values())
    print(f"\n  -> {'SPREJETA' if sprejeta else 'ZAVRNJENA'}")
    res["sodba"] = {k: bool(v) for k, v in pogoji.items()} | {"sprejeta": sprejeta}
    OUT.write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    print(f"\n  zapisano: {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
