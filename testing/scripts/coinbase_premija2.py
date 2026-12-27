"""Coinbase premija, druga, temeljitejsa analiza.

    python testing/scripts/coinbase_premija2.py

Prva analiza (coinbase_premija.py) je uporabila en posnetek cene ob polnoci UTC.
Ta se z urnim povprecjem dneva ujema le s korelacijo 0,62, torej je posnetek
hrupen. Tu:

  P1  urna premija za celo obdobje od 2021-05 (Coinbase BTC-USD, Coinbase USDT-USD,
      Binance BTC-USDT, vse urno), zamrznjeno v testing/data/celovita/*_1h_od2021.parquet
  P2  tri meritve dnevne premije: posnetek ob polnoci, povprecje 24 ur, povprecje
      ameriskih ur (14-21 UTC, ko je odprta ameriska borza)
  P3  brez popravka za USDT (kot vecina javnih grafov) proti s popravkom
  P4  napoved 7-dnevnega donosa: prekrivajoce (HAC), neprekrivajoce (7 zamikov),
      nadzor za pretekli 1-, 7- in 30-dnevni donos in trend
  P5  po polletjih in brez 2026
  P6  pravila na BTC rokavu Lean, vsako posebej, parni bootstrap:
        vstop   Lean vstopi sele, ko je 7-dnevna premija > 0
        izstop  Lean izstopi tudi, ko je 7-dnevna premija < 0 (in ostane zunaj, dokler ni > 0)
        oboje
      plus samostojno pravilo "BTC, ko je 7-dnevna premija > 0, sicer gotovina"
  P7  placebo: premija iz nakljucno premesanih tednov (napoved mora izginiti)

Merilo za "uporabno" je zapisano tu, pred zagonom: pravilo mora v nacrtu IN
hold-outu dati d Sortino > 0, v obeh vsaj 70 % bootstrap ponovitev nad 0.
Napovedni test mora pri neprekrivajocih tednih dati povprecni t > 2 v obeh oknih.
Ker je bil hold-out ze viden v prvi analizi, tudi uspeh tu ni cist dokaz.
"""
from __future__ import annotations

import json
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import requests

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "lean"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from diversitas.config import LeanConfig  # noqa: E402
from diversitas.strategy import position, run_strategy, traded_fraction  # noqa: E402
from shared.data_source import _binance_fetch  # noqa: E402
from shared.warmup import trim_warmup  # noqa: E402
from testing.scripts.alti_parametri2 import sortino  # noqa: E402
from testing.scripts.celovita_analiza import C, COINS, _ns, dnevne, nw_lags, ols_hac, okna  # noqa: E402

OUT = ROOT / "testing" / "data" / "coinbase_premija2.json"
FEE = 0.0030
OD = pd.Timestamp("2021-05-04", tz="UTC")
DO = pd.Timestamp("2026-11-22", tz="UTC")
UA = {"User-Agent": "Mozilla/5.0 (research script)"}


def cb_1h(prod: str, od: pd.Timestamp, do: pd.Timestamp) -> pd.DataFrame:
    rows, t = {}, od
    while t < do:
        t2 = min(t + pd.Timedelta(hours=300), do)
        for i in range(4):
            try:
                r = requests.get(f"https://api.exchange.coinbase.com/products/{prod}/candles", headers=UA, timeout=30,
                                 params={"granularity": 3600, "start": t.isoformat(), "end": t2.isoformat()})
                if r.status_code == 200:
                    break
            except requests.RequestException:
                pass
            time.sleep(2 + 2 * i)
        for x in r.json():
            rows[int(x[0])] = x[4]
        t = t2
        time.sleep(0.15)
    s = pd.Series(rows).sort_index()
    s.index = pd.to_datetime(s.index, unit="s", utc=True)
    return s[(s.index >= od) & (s.index < do)].rename("close").to_frame()


def urni() -> pd.DataFrame:
    out = {}
    for ime, f in (("cb", lambda: cb_1h("BTC-USD", OD, DO)), ("usdt", lambda: cb_1h("USDT-USD", OD, DO)),
                   ("bn", lambda: _binance_fetch("BTCUSDT", "1h", int((DO - OD) / pd.Timedelta(hours=1)) + 200)[["close"]])):
        p = C / f"{ime}_1h_od2021.parquet"
        if not p.exists():
            df = f()
            df = df[(df.index >= OD) & (df.index < DO)]
            df.to_parquet(p)
            print(f"   zamrznjeno {p.name}: {len(df)} ur")
        out[ime] = _ns(pd.read_parquet(p))["close"]
    return pd.DataFrame(out)


def boot(a: pd.Series, b: pd.Series, n_boot=2000, blok=20, seme=7):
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
    return round(float(d), 3), round(float(np.mean(out > 0)), 3)


def nonoverlap_t(y: pd.Series, x: pd.Series, ctrl: list[pd.Series], idx) -> dict:
    res = {"nacrt": [], "holdout": []}
    for off in range(7):
        sel = idx[off::7]
        Z = pd.concat([y.reindex(sel).rename("y"), x.reindex(sel).rename("x")] +
                      [c.reindex(sel).rename(f"c{i}") for i, c in enumerate(ctrl)], axis=1).dropna()
        for o, m in okna(Z.index).items():
            z = Z[m]
            if len(z) < 40:
                continue
            _, t, _ = ols_hac(z["y"], z.drop(columns="y"), 2)
            res[o].append(float(t[1]))
    return {o: round(float(np.mean(v)), 2) if v else None for o, v in res.items()}


def main() -> int:
    res: dict = {}
    print("P1  urni podatki")
    h = urni().dropna()
    print(f"   {h.index[0]} -> {h.index[-1]}, {len(h)} ur s vsemi tremi cenami")
    ph = h["cb"] / (h["bn"] * h["usdt"]) - 1
    ph_raw = h["cb"] / h["bn"] - 1
    # posamezne ure z ocitno napacno ceno (izpad borze) izlocimo
    ph = ph[ph.abs() < 0.02]
    ph_raw = ph_raw.reindex(ph.index)
    dan = ph.index.floor("D")
    us = (ph.index.hour >= 14) & (ph.index.hour < 21) & (ph.index.dayofweek < 5)

    px = dnevne()
    idx = px.index
    r = np.log(px).diff()
    fwd7 = sum(r.shift(-h_) for h_ in range(1, 8))
    meritve = {
        "posnetek_polnoc": ph[ph.index.hour == 0].groupby(ph[ph.index.hour == 0].index.floor("D") - pd.Timedelta(days=1)).mean(),
        "povprecje_24h": ph.groupby(dan).mean(),
        "ameriske_ure": ph[us].groupby(ph[us].index.floor("D")).mean(),
        "brez_usdt_24h": ph_raw.groupby(dan).mean(),
    }
    # ameriske ure: za vikend in praznike nosimo zadnjo vrednost naprej (znano ob zaprtju dneva)
    meritve = {k: v.reindex(idx) for k, v in meritve.items()}
    meritve["ameriske_ure"] = meritve["ameriske_ure"].ffill(limit=4)
    print("   korelacije med meritvami:")
    print(pd.DataFrame(meritve).corr().round(2).to_string())
    print("   povprecje (%):", {k: round(float(v.mean() * 100), 4) for k, v in meritve.items()})

    print("\nP2-P4  napoved 7-dnevnega donosa: t za premijo (prekrivajoce HAC / neprekrivajoce povp. 7 zamikov)")
    print("        kontrole: donos dneva, 7 dni, 30 dni, BTC nad 200-dnevnim")
    nad = (px["BTC"] > px["BTC"].rolling(200).mean()).astype(float)
    res["napoved"] = {}
    for ime, x in meritve.items():
        x7 = x.rolling(7, min_periods=5).mean()
        for zgl, xx in (("dan", x), ("7d_povp", x7)):
            vrst = {}
            for s in COINS:
                ctrl = [r[s], np.log(px[s]).diff(7), np.log(px[s]).diff(30), nad]
                Z = pd.concat([fwd7[s].rename("y"), xx.rename("x")] + [c.rename(f"c{i}") for i, c in enumerate(ctrl)], axis=1).dropna()
                hac = {}
                for o, m in okna(Z.index).items():
                    z = Z[m]
                    _, t, _ = ols_hac(z["y"], z.drop(columns="y"), max(nw_lags(len(z)), 14))
                    hac[o] = round(float(t[1]), 2)
                no = nonoverlap_t(fwd7[s], xx, [np.log(px[s]).diff(7), np.log(px[s]).diff(30), nad], idx)
                vrst[s] = {"hac": hac, "neprekr": no}
            res["napoved"][f"{ime}|{zgl}"] = vrst
            print(f"   {ime:16s} {zgl:7s} " + "  ".join(
                f"{s}: {v['hac']['nacrt']:+.1f}/{v['hac']['holdout']:+.1f} | {v['neprekr']['nacrt']:+.1f}/{v['neprekr']['holdout']:+.1f}"
                for s, v in vrst.items()))

    best = meritve["povprecje_24h"].rolling(7, min_periods=5).mean()
    print("\nP5  po polletjih, 7-dnevno povprecje 24h premije, BTC in povprecje vseh petih (t, HAC 14)")
    res["polletja"] = {}
    for y in range(2021, 2027):
        for hlf in (1, 2):
            m = (idx.year == y) & ((idx.month <= 6) if hlf == 1 else (idx.month > 6))
            ts = []
            for s in COINS:
                Z = pd.concat({"y": fwd7[s], "x": best, "c": np.log(px[s]).diff(7)}, axis=1)[m].dropna()
                if len(Z) < 90:
                    continue
                _, t, _ = ols_hac(Z["y"], Z[["x", "c"]], 14)
                ts.append(float(t[1]))
            if ts:
                res["polletja"][f"{y}H{hlf}"] = [round(x, 2) for x in ts]
                print(f"   {y} H{hlf}: BTC {ts[0]:+.2f}, povp. {np.mean(ts):+.2f}")
    Zx = pd.concat({"y": fwd7["BTC"], "x": best, "c": np.log(px["BTC"]).diff(7)}, axis=1).dropna()
    for ime, m in (("brez 2026", Zx.index.year < 2026), ("samo 2026", Zx.index.year == 2026)):
        _, t, _ = ols_hac(Zx["y"][m], Zx[["x", "c"]][m], 14)
        res[f"btc_{ime}"] = round(float(t[1]), 2)
        print(f"   BTC {ime}: t {t[1]:+.2f}")

    print("\nP6  pravila na BTC rokavu (7-dnevno povprecje 24h premije, znano ob prejsnjem zaprtju)")
    cfg = LeanConfig()
    btc = _ns(pd.read_parquet(ROOT / "testing" / "data" / "lead_lag" / "BTC_1d.parquet"))
    btc.index = btc.index.normalize()
    df = trim_warmup(run_strategy(btc, config=cfg).df)
    pos = position(df, cfg)
    tf = traded_fraction(df, cfg).fillna(0.0)
    ret = df["close"].pct_change().fillna(0.0)
    p7 = best.reindex(df.index).shift(1)
    floor = cfg.bear_alloc_pct / 100
    lean_on = (pos > 0.5).to_numpy()
    p7v = p7.to_numpy()
    def walk(entry_gate: bool, exit_gate: bool):
        out = np.empty(len(df))
        held = False
        for i in range(len(df)):
            want = lean_on[i]
            ok = (p7v[i] > 0) if not np.isnan(p7v[i]) else True
            if not want:
                held = False
            elif not held:
                held = ok if entry_gate else True
            else:
                if exit_gate and not ok:
                    held = False
            out[i] = 1.0 if held else floor
        return pd.Series(out, index=df.index)
    def net(pp):
        return pp * ret - pp.diff().abs().fillna(0.0) * FEE
    lean = pos * ret - tf * FEE
    pravila = {"vstop": walk(True, False), "izstop": walk(False, True), "oboje": walk(True, True)}
    samo = pd.Series(np.where(p7 > 0, 1.0, 0.0), index=df.index)
    bh = ret.copy()
    m0 = p7.notna() & (df.index >= OD + pd.Timedelta(days=8))
    res["pravila"] = {}
    for ime, pp in pravila.items():
        res["pravila"][ime] = {}
        for o, m in okna(df.index).items():
            mm = m & m0
            d, share = boot(net(pp)[mm], lean[mm])
            res["pravila"][ime][o] = {"lean": round(sortino(lean[mm].to_numpy()), 3), "pravilo": round(sortino(net(pp)[mm].to_numpy()), 3),
                                      "d": d, "delez_d>0": share, "v_trgu_%": round(float((pp[mm] > .5).mean() * 100), 1),
                                      "posegov": int(((pp[mm] > .5) != (pos[mm] > .5)).sum())}
        print(f"   {ime:7s} " + "   ".join(f"{o}: Lean {v['lean']:.2f} -> {v['pravilo']:.2f}, d {v['d']:+.2f}, P(d>0) {v['delez_d>0']:.0%}, drugacnih dni {v['posegov']}"
                                         for o, v in res["pravila"][ime].items()))
    res["samostojno"] = {}
    for o, m in okna(df.index).items():
        mm = m & m0
        e_s, e_b, e_l = (1 + net(samo)[mm]).prod(), (1 + bh[mm]).prod(), (1 + lean[mm]).prod()
        res["samostojno"][o] = {"premija_sam": round(sortino(net(samo)[mm].to_numpy()), 3), "drzanje": round(sortino(bh[mm].to_numpy()), 3),
                                "lean": round(sortino(lean[mm].to_numpy()), 3),
                                "posli": int((samo[mm].diff().abs() > 0).sum()),
                                "donos_x": [round(float(e_s), 2), round(float(e_b), 2), round(float(e_l), 2)]}
        print(f"   samostojno {o}: {res['samostojno'][o]}")

    print("\nP7  placebo: premija premesana po tednih (100 ponovitev), BTC, celo obdobje")
    Z = pd.concat({"y": fwd7["BTC"], "x": best, "c": np.log(px["BTC"]).diff(7)}, axis=1).dropna()
    _, t0, _ = ols_hac(Z["y"], Z[["x", "c"]], 14)
    rng = np.random.default_rng(3)
    wk = (Z.index - Z.index[0]).days // 7
    tedni = np.unique(wk)
    ts = []
    for _ in range(100):
        perm = dict(zip(tedni, rng.permutation(tedni)))
        xs = Z["x"].groupby(wk).apply(lambda s: s.to_numpy())
        nov = np.concatenate([np.resize(xs[perm[w]], (wk == w).sum()) for w in tedni])
        Zp = Z.copy()
        Zp["x"] = nov
        _, t, _ = ols_hac(Zp["y"], Zp[["x", "c"]], 14)
        ts.append(float(t[1]))
    res["placebo"] = {"t_pravi": round(float(t0[1]), 2), "t_placebo_95": round(float(np.percentile(np.abs(ts), 95)), 2),
                      "delez_|t|>=pravi": round(float(np.mean(np.abs(ts) >= abs(t0[1]))), 3)}
    print("  ", res["placebo"])
    OUT.write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    print(f"\n  zapisano: {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
