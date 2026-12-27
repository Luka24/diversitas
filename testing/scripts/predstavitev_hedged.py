"""Podatki za predstavitev o HEDGED (zgodnejsi vstop pri altih).

    python testing/scripts/predstavitev_hedged.py

Ne izmisli nicesar novega: knjigo racuna z istim motorjem kot zadnjih5.py,
diagnozo in kovance izven knjige bere iz obstojecih JSON. Na novo izracuna le
- izbiro dveh ETH epizod po pravilu (zadnja uspela in zadnja lazna H5 epizoda),
- krivulje knjige in kumulativno razmerje H5 / danes skozi cas.

Izhod: testing/data/predstavitev_hedged.json
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from hedged_motor import ROOT, S_BULL, ab, kandidati
from zadnjih5 import DO, OD, POL, UTEZI, Motor, T, knjiga, plosca

D = ROOT / "testing" / "data"
OUT = D / "predstavitev_hedged.json"
START = T("2017-01-01")
SREDSTVA = ["BTC", "ETH", "SOL", "BNB", "LINK", "HYPE"]


def tedensko(s: pd.Series) -> list:
    s = s.resample("W").last().dropna()
    return [[str(i.date()), round(float(v), 4)] for i, v in s.items()]


def epizode(m: np.ndarray) -> list[tuple[int, int]]:
    out, i, n = [], 0, len(m)
    while i < n:
        if m[i]:
            j = i
            while j + 1 < n and m[j + 1]:
                j += 1
            out.append((i, j))
            i = j + 1
        else:
            i += 1
    return out


def main() -> int:
    res: dict = {}

    # ---------------------------------------------------------- diagnoza
    dg = json.loads((D / "hedged_diagnoza.json").read_text(encoding="utf-8"))
    res["zamuda"] = {s: {"dni": dg[s]["vse"]["vstopi"]["dni_od_dna_med"],
                         "rast": dg[s]["vse"]["vstopi"]["donos_od_dna_med"],
                         "vstopov": dg[s]["vse"]["vstopi"]["stevilo"]} for s in SREDSTVA}
    zp, cak, nv = {}, 0, 0
    for s in SREDSTVA:
        v = dg[s]["vse"]["vstopi"]
        for k, c in v["zadnji_pogoj"].items():
            zp[k] = zp.get(k, 0) + c
        cak += v["cakanje_stroja_vec_kot_0"]
        nv += v["stevilo"]
    res["zadnji_pogoj"] = zp
    res["cakanje_stroja"] = {"zamaknjenih": cak, "vstopov": nv}
    kand = {}
    for h in ("H1", "H2", "H3", "H4"):
        ep = pre = 0
        du = dl = 0.0
        for s in SREDSTVA:
            k = dg[s]["vse"]["kandidati"][h]
            ep += k["epizod"]
            pre += k["preide_v_bull"]
            du += (k["donos_ko_preide_povp"] or 0) * k["preide_v_bull"]
            dl += (k["donos_brez_povp"] or 0) * k["brez"]
        kand[h] = {"epizod": ep, "preide": int(pre), "delez": round(pre / ep * 100),
                   "donos_uspeh": round(du / pre, 1), "donos_lazni": round(dl / (ep - pre), 1)}
    res["kandidati"] = kand

    # ---------------------------------------------------------- knjiga
    px = ab.cene()
    M = Motor(px)
    V = {"danes": {}, "H1": {"alt": "hedge", "cand": "H1"}, "H2": {"alt": "hedge", "cand": "H2"},
         "H3": {"alt": "hedge", "cand": "H3"}, "H4": {"alt": "hedge", "cand": "H4"},
         "H5": {"alt": "hedge", "cand": "H5"}, "H5v": {"alt": "hedge", "cand": "H5v"}}
    okna = {"od 2017": (START, DO), "zadnjih 5 let": (OD, DO), "zadnji 2,5 leti": (POL, DO)}
    ser, met, leta = {}, {}, {}
    for ime, spec in V.items():
        rok = M.rokavi(spec)
        met[ime] = {}
        for o, (a, b) in okna.items():
            r, iz = knjiga(rok, px, UTEZI, a, b)
            p = plosca(r)
            met[ime][o] = {k: float(p[k]) for k in ("cagr", "maxdd", "calmar")} | {"izp": round(float(iz.mean()) * 100, 1)}
            if o == "od 2017":
                ser[ime] = r
        r = ser[ime]
        leta[ime] = {int(y): round(float(np.prod(1 + r[r.index.year == y]) - 1) * 100, 1)
                     for y in sorted(set(r.index.year))}
    res["knjiga"] = met
    res["leta"] = leta
    res["krivulje"] = {k: tedensko((1 + v).cumprod()) for k, v in ser.items() if k in ("danes", "H1", "H2", "H3", "H4", "H5")}
    res["razmerje_H5"] = tedensko((1 + ser["H5"]).cumprod() / (1 + ser["danes"]).cumprod())
    res["razmerje_H3"] = tedensko((1 + ser["H3"]).cumprod() / (1 + ser["danes"]).cumprod())

    # ---------------------------------------------------------- ETH epizode
    df = M.strategija({})["ETH"]
    btc = M.btc_sig.reindex(df.index).fillna(False).to_numpy()
    sig = df["signal_state"].to_numpy()
    bear = sig != S_BULL
    h5 = bear & btc
    kk = kandidati(df)
    eps = epizode(h5)
    uspele = [(i, j) for i, j in eps if j + 1 < len(df) and sig[j + 1] == S_BULL and j - i >= 9
              and not (i > 0 and sig[i - 1] == S_BULL)]
    lazne = [(i, j) for i, j in eps if not (j + 1 < len(df) and sig[j + 1] == S_BULL) and j - i >= 9
             and not (i > 0 and sig[i - 1] == S_BULL)]
    pos0 = np.where(df["prev_signal_state"].to_numpy() == S_BULL, 1.0, 0.05)
    hg = np.r_[False, h5[:-1]] & (pos0 < 1)
    pos5 = np.where(pos0 == 1, 1.0, np.where(hg, 0.5, 0.05))

    def izrez(i, j, pred=40, po=45):
        a, b = max(0, i - pred), min(len(df) - 1, j + po)
        sl = slice(a, b + 1)
        c = df["close"].iloc[sl]
        dno_i = int(np.argmin(df["close"].iloc[max(0, i - pred):j + 2].to_numpy())) + max(0, i - pred)
        vstop = j + 1 if j + 1 < len(df) and sig[j + 1] == S_BULL else None
        return {"datumi": [str(x.date()) for x in c.index], "cena": [round(float(x), 2) for x in c],
                "danes": pos0[sl].round(3).tolist(), "H5": pos5[sl].round(3).tolist(),
                "btc_bull": btc[sl].astype(int).tolist(), "eth_bull": (sig[sl] == S_BULL).astype(int).tolist(),
                **{h: kk[h][sl].astype(int).tolist() for h in kk},
                "zacetek_h5": str(df.index[i].date()), "konec_h5": str(df.index[j].date()),
                "dno": str(df.index[dno_i].date()), "dno_cena": round(float(df["close"].iloc[dno_i]), 2),
                "vstop": str(df.index[vstop].date()) if vstop is not None else None,
                "vstop_cena": round(float(df["close"].iloc[vstop]), 2) if vstop is not None else None,
                "cena_zacetek_h5": round(float(df["close"].iloc[i]), 2),
                "cena_konec_h5": round(float(df["close"].iloc[j]), 2)}
    # Za ponazoritev mehanike: jasen primer uspele in lazne epizode od 2023
    # (izbrana rocno zaradi jasnosti; vse epizode so v "eth_zgodnje").
    pick = lambda d: next((i, j) for i, j in eps if str(df.index[i].date()) == d)  # noqa: E731
    res["eth_uspela"] = izrez(*pick("2024-10-21"), pred=45, po=35)
    res["eth_lazna"] = izrez(*pick("2023-06-26"), pred=30, po=30)
    res["eth_uspele_vse"] = [[str(df.index[i].date()), str(df.index[j].date())] for i, j in uspele]
    res["eth_lazne_vse"] = [[str(df.index[i].date()), str(df.index[j].date())] for i, j in lazne]
    # vse epizode zgodnjega vstopa (pred njimi ETH ni v BULL), z izidom pol pozicije
    cl = df["close"].to_numpy()
    zg = []
    for i, j in eps:
        if i > 0 and sig[i - 1] == S_BULL:
            continue
        k = j + 1 if j + 1 < len(df) else j      # dan, ko se pol pozicije konca (vstop ali izstop)
        ok = j + 1 < len(df) and sig[j + 1] == S_BULL
        zg.append({"od": str(df.index[i].date()), "do": str(df.index[j].date()), "dni": int(j - i + 1),
                   "preide": bool(ok), "eth_donos": round((cl[k] / cl[i] - 1) * 100, 1)})
    res["eth_zgodnje"] = zg

    # ---------------------------------------------------------- 43 kovancev
    tr = json.loads((D / "hedged_tretji.json").read_text(encoding="utf-8"))
    kov = tr["sirse_vesolje"]["kovanci"]
    prop = set(tr["sirse_vesolje"]["propadli_pod_20pct"])
    res["kovanci"] = sorted([[k, round(v["H5"] - v["K5"], 3), k in prop] for k, v in kov.items()], key=lambda x: x[1])
    res["skupni_bootstrap"] = tr["skupni_bootstrap"]["H5-K5"]

    # ---------------------------------------------------------- del 2
    z = json.loads((D / "zadnjih5.json").read_text(encoding="utf-8"))
    res["moznosti5"] = {k: {"cagr": v["5 let"]["cagr"], "maxdd": v["5 let"]["maxdd"], "calmar": v["5 let"]["calmar"],
                            "prva": v["prva"]["calmar"], "druga": v["druga"]["calmar"]} for k, v in z["moznosti"].items()}
    res["prestale"] = [k for k, v in z["odlocitev"].items() if v["vse"]]
    vol = M.rokavi({"X": 50})
    rv, _ = knjiga(vol, px, UTEZI, START, DO)
    res["vol50_leta"] = {int(y): {"danes": leta["danes"][int(y)],
                                  "vol50": round(float(np.prod(1 + rv[rv.index.year == y]) - 1) * 100, 1)}
                         for y in sorted(set(rv.index.year))}
    dd = {}
    for ime, r in (("danes", ser["danes"]), ("vol50", rv)):
        for y in sorted(set(r.index.year)):
            x = r[r.index.year == y].to_numpy()
            eq = np.cumprod(1 + x)
            dd.setdefault(int(y), {})[ime] = round(float((eq / np.maximum.accumulate(eq) - 1).min()) * 100, 1)
    res["vol50_padec_leta"] = dd

    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: res[k] for k in ("zamuda", "zadnji_pogoj", "cakanje_stroja", "kandidati", "knjiga", "prestale")},
                     ensure_ascii=False, indent=1))
    for e in ("eth_uspela", "eth_lazna"):
        x = res[e]
        print(e, {k: x[k] for k in ("zacetek_h5", "konec_h5", "dno", "dno_cena", "vstop", "vstop_cena",
                                     "cena_zacetek_h5", "cena_konec_h5")}, len(x["datumi"]))
    print("uspele", res["eth_uspele_vse"])
    print("lazne", res["eth_lazne_vse"])
    print("leta", {k: res["leta"][k] for k in ("danes", "H3", "H5")})
    print("vol50", res["vol50_leta"], res["vol50_padec_leta"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
