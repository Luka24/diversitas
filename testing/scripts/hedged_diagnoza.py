"""Korak 2 nacrta hedged_vstop: ali vstopi na altih res zamujajo, in kaj stane zgodnji znak.

    python testing/scripts/hedged_diagnoza.py

Brez nove strategije. Na vsakem sredstvu posebej:
  1  zajem rasti in padcev proti izpostavljenosti (binarni signal)
  2  vstopi: dni in donos od dna do vstopa, donos 20 dni pred in po vstopu/izstopu
  3  kateri pogoj se izpolni zadnji, in koliko caka stroj stanj (potrditev, premor)
  4  kandidati za HEDGED: epizode, delez, ki preide v BULL, donos med epizodo

Izhod: testing/data/hedged_diagnoza.json
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from hedged_motor import CFG, ROOT, S_BULL, kandidati, nalozi, zajem

OUT = ROOT / "testing" / "data" / "hedged_diagnoza.json"
POGOJI = ["donchian_ok", "track_rising_window", "regime_ok", "ni_blowoff"]


def zacetek_niza(b: np.ndarray, i: int) -> int:
    j = i
    while j > 0 and b[j - 1]:
        j -= 1
    return j


def epizode(mask: np.ndarray):
    out, i, n = [], 0, len(mask)
    while i < n:
        if mask[i]:
            j = i
            while j + 1 < n and mask[j + 1]:
                j += 1
            out.append((i, j))
            i = j + 1
        else:
            i += 1
    return out


def analiziraj(df: pd.DataFrame) -> dict:
    c = df["close"].to_numpy(float)
    ret = df["close"].pct_change().fillna(0.0)
    sig = df["signal_state"].to_numpy()
    bull_prev = (df["prev_signal_state"] == S_BULL)
    out = {"od": str(df.index[0].date()), "do": str(df.index[-1].date()), "dni": len(df)}
    out["zajem"] = zajem(ret, bull_prev.astype(float))

    vstopi = [i for i in range(1, len(sig)) if sig[i] == S_BULL and sig[i - 1] != S_BULL]
    izstopi = [i for i in range(1, len(sig)) if sig[i] != S_BULL and sig[i - 1] == S_BULL]
    pog = {"donchian_ok": df["donchian_ok"].to_numpy(bool),
           "track_rising_window": df["track_rising_window"].to_numpy(bool),
           "regime_ok": df["regime_ok"].to_numpy(bool),
           "ni_blowoff": (~df["blowoff"].fillna(False)).to_numpy(bool)}
    bc = df["bull_condition"].to_numpy(bool)
    zadnji, cakanje, rows = {k: 0 for k in POGOJI}, [], []
    for i in vstopi:
        prej = [x for x in izstopi if x < i]
        a = prej[-1] if prej else max(0, i - 120)
        dno = a + int(np.argmin(c[a:i + 1]))
        zac = {k: zacetek_niza(v, i) for k, v in pog.items()}
        zadnji[max(zac, key=zac.get)] += 1
        bc0 = zacetek_niza(bc, i)
        cak = i - (bc0 + CFG.confirm_bars - 1)
        cakanje.append(cak)
        r_pred = c[i] / c[max(0, i - 20)] - 1
        r_po = c[min(len(c) - 1, i + 20)] / c[i] - 1
        rows.append({"datum": str(df.index[i].date()), "dni_od_dna": i - dno,
                     "donos_od_dna": round((c[i] / c[dno] - 1) * 100, 1),
                     "cakanje_stroja": cak, "pred20": round(r_pred * 100, 1),
                     "po20": round(r_po * 100, 1)})
    ix = []
    for i in izstopi:
        ix.append({"pred20": c[i] / c[max(0, i - 20)] - 1, "po20": c[min(len(c) - 1, i + 20)] / c[i] - 1})
    R = pd.DataFrame(rows)
    out["vstopi"] = {
        "stevilo": len(vstopi),
        "dni_od_dna_povp": round(R.dni_od_dna.mean(), 1) if len(R) else None,
        "dni_od_dna_med": float(R.dni_od_dna.median()) if len(R) else None,
        "donos_od_dna_med": float(R.donos_od_dna.median()) if len(R) else None,
        "donos_od_dna_povp": round(R.donos_od_dna.mean(), 1) if len(R) else None,
        "pred20_povp": round(R.pred20.mean(), 1) if len(R) else None,
        "po20_povp": round(R.po20.mean(), 1) if len(R) else None,
        "zadnji_pogoj": zadnji,
        "cakanje_stroja_povp": round(float(np.mean(cakanje)), 1) if cakanje else None,
        "cakanje_stroja_vec_kot_0": int(sum(x > 0 for x in cakanje)),
        "seznam": rows,
    }
    out["izstopi"] = {"stevilo": len(izstopi),
                      "pred20_povp": round(np.mean([x["pred20"] for x in ix]) * 100, 1) if ix else None,
                      "po20_povp": round(np.mean([x["po20"] for x in ix]) * 100, 1) if ix else None}

    K = kandidati(df)
    lr = np.log1p(ret.to_numpy(float))
    out["kandidati"] = {}
    for ime, m in K.items():
        ep = epizode(m)
        pret, neuspeh, uspeh = [], 0, 0
        for a, b in ep:
            # pozicija velja od a+1 do b+1 (odlocitev ob zakljucku)
            hi = min(len(lr) - 1, b + 1)
            r_ep = float(np.expm1(lr[a + 1:hi + 1].sum())) if a + 1 <= hi else 0.0
            prešel = b + 1 < len(sig) and sig[b + 1] == S_BULL
            uspeh += prešel
            neuspeh += not prešel
            pret.append((prešel, r_ep))
        rp = [r for p, r in pret if p]
        rn = [r for p, r in pret if not p]
        out["kandidati"][ime] = {
            "delez_dni": round(float(m.mean()) * 100, 1),
            "epizod": len(ep), "preide_v_bull": uspeh, "brez": neuspeh,
            "donos_ko_preide_povp": round(np.mean(rp) * 100, 1) if rp else None,
            "donos_brez_povp": round(np.mean(rn) * 100, 1) if rn else None,
            "donos_vse_vsota_log": round(float(sum(np.log1p(r) for _, r in pret)) * 100, 1),
        }
    return out


def main() -> int:
    px, tr = nalozi()
    res = {}
    for s, df in tr.items():
        for oznaka, d in (("vse", df), ("od2021", df[df.index >= pd.Timestamp("2021-01-01", tz="UTC")])):
            if len(d) < 200:
                continue
            a = analiziraj(d)
            res.setdefault(s, {})[oznaka] = a
            z, v, k = a["zajem"], a["vstopi"], a["kandidati"]
            print(f"\n== {s} {oznaka} {a['od']} -> {a['do']}")
            print(f"  zajem gor {z['zajem_gor']} dol {z['zajem_dol']} izpost {z['izpost']} razm {z['razmerje']}")
            print(f"  vstopov {v['stevilo']}: od dna povp {v['dni_od_dna_povp']} d (med {v['dni_od_dna_med']}), "
                  f"donos od dna med {v['donos_od_dna_med']} % povp {v['donos_od_dna_povp']} %; "
                  f"pred20 {v['pred20_povp']} po20 {v['po20_povp']}")
            print(f"  izstopi pred20 {a['izstopi']['pred20_povp']} po20 {a['izstopi']['po20_povp']}")
            print(f"  zadnji pogoj {v['zadnji_pogoj']}; cakanje stroja povp {v['cakanje_stroja_povp']} "
                  f"(>0 pri {v['cakanje_stroja_vec_kot_0']})")
            for ime, x in k.items():
                print(f"  {ime}: dni {x['delez_dni']} % ep {x['epizod']} -> bull {x['preide_v_bull']} "
                      f"brez {x['brez']} | r preide {x['donos_ko_preide_povp']} r brez {x['donos_brez_povp']} "
                      f"vsota log {x['donos_vse_vsota_log']}")
    OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False, default=float), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
