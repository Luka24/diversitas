"""Strategija z altcoini: vsi kovanci naenkrat, ob kliku pogled Lean za enega.

    streamlit run testing/dashboard_alti.py

Zgoraj je ena vrstica na kovanec: kaj je kupljeno, kateri vstopni pogoji so
izpolnjeni in na kaj se caka. Spodaj je za izbrani kovanec isti pogled kot na
strani Lean. Rise ga ista koda (`diversitas.dashboard`), zato se strani ne
moreta raziti.

Dve pravili, ki dolocata, kaj vrstica pove:
  - STANJE je to, kar se drzi danes, torej odlocitev zadnje ZAPRTE svece.
  - POGOJI so izracunani na zadnji sveci, tudi ce se ni zaprta. Ce bi ta sveca
    ob zaprtju sprozila posel, vrstica to pove posebej.
"""
from __future__ import annotations

import datetime
import html
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "lean", ROOT / "testing"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import pandas as pd
import streamlit as st
from streamlit_autorefresh import st_autorefresh

import dashboard_sestava as sestava
from diversitas import dashboard as D
from diversitas.config import DEFAULT_CONFIG, LeanConfig
from diversitas.strategy import (S_BULL, _levels, build_summary, position,
                                 run_strategy, traded_fraction)
from shared.data_source import fetch_candles
from shared.warmup import required_history, trim_warmup

KOVANCI = tuple(D.KNJIGA_UTEZI)                 # BTC, ETH, SOL, BNB, LINK, HYPE
BARS = 5000                                     # cela zgodovina, kot na strani sestave
OGREVANJE = required_history(LeanConfig())
SESTAVA_OD = "2021-01-01"                       # privzeti vstop na strani sestave
FEE = 0.30                                      # % na stran, kot v porocilih
OSVEZI_S = 300
ZGODOVINA_S = 12 * 3600                         # cela zgodovina; vmes le zadnje svece
ZADNJIH = 8                                     # poslov v seznamu pod pregledom

# Ista obdobja kot na strani Lean.
OBDOBJA = {"3 leta": 1095, "2 leti": 730, "1 leto": 365, "Letos": "letos", "6 mesecev": 180,
           "3 mesece": 90, "Vse": None, "Po meri": "meri"}


# ── podatki ──────────────────────────────────────────────────────────────────

def _viri(s: str) -> tuple[str, ...]:
    # Isti viri kot na strani Lean. XRP je v knjigi pred HYPE, kot na strani sestave.
    return ("binance",) if s == "XRP" else D._source_chain(s)


def _nalozi(s: str, viri: tuple[str, ...], bars: int):
    napake = []
    for v in viri:
        for _ in range(2):
            try:
                return fetch_candles(s, "1d", bars=bars, config=DEFAULT_CONFIG,
                                     prefer=v, strict=True), v, napake
            except Exception as e:  # noqa: BLE001
                napaka = f"{v}: {str(e)[-200:]}"
        napake.append(napaka)
    return None, None, napake


@st.cache_resource
def _shramba() -> dict:
    """{kovanec: (cas prenosa, svece, vir)}, skupno vsem odprtim stranem."""
    return {}


def _osvezi(s: str, viri: tuple[str, ...], bars: int, shramba: dict):
    """(svece, vir, napake, sveze). Cela zgodovina se prenese le vsakih nekaj ur,
    vmes samo zadnjih 5 svec z ISTEGA vira. Rezervni vir se ne shrani, zato se
    glavni poskusi znova ob vsaki osvezitvi."""
    zdaj = time.time()
    cas, stare, vir = shramba.get((s, bars), (0.0, None, None))
    if stare is not None and zdaj - cas < ZGODOVINA_S:
        rep, _, napake = _nalozi(s, (vir,), 5)
        if rep is not None and rep.index[0] <= stare.index[-1]:
            return pd.concat([stare[stare.index < rep.index[0]], rep]).tail(bars), vir, [], True
        return stare, vir, napake, False
    svece, vir, napake = _nalozi(s, viri, bars)
    if svece is not None and vir == viri[0]:
        shramba[(s, bars)] = (zdaj, svece, vir)
    return svece, vir, napake, True


@st.cache_data(ttl=OSVEZI_S - 10, show_spinner="Nalagam cene …")
def _cene(viri: dict[str, tuple[str, ...]], bars: int) -> dict:
    # Najvec trije hkrati: Coinbase dovoli 10 zahtevkov na sekundo.
    shramba = _shramba()
    with ThreadPoolExecutor(3) as ex:
        return dict(zip(viri, ex.map(lambda s: _osvezi(s, viri[s], bars, shramba), viri)))


def _zastarel(svece: pd.DataFrame, sveze: bool, zdaj: pd.Timestamp) -> bool:
    """Osvezitev ni uspela ali pa vir pol ure po polnoci UTC se nima danasnje svece."""
    return not sveze or svece.index[-1].date() < (zdaj - pd.Timedelta(minutes=30)).date()


# ── stanje enega kovanca ─────────────────────────────────────────────────────

def _naslednji(df: pd.DataFrame) -> pd.DataFrame:
    """Okvir, podaljsan za en dan, z danasnjimi signali kot "vcerajsnjimi".

    Isto naredi `strategy.next_position`; tu rabimo se raven in posel tistega dne.
    """
    z = df.iloc[-1]
    n = z.to_dict()
    for kam, od in (("prev_signal_state", "signal_state"),
                    ("btc_prev_signal_state", "btc_signal_state"),
                    ("vol60_prev", "vol60"), ("prev_close", "close")):
        if od in df.columns:
            n[kam] = z[od]
    return pd.concat([df, pd.DataFrame([n], index=[z.name + pd.Timedelta(days=1)])])


def stanje(df: pd.DataFrame, cfg: LeanConfig, zaprta: bool) -> dict:
    """Vse, kar pove vrstica v pregledu. `df` je brez ogrevanja (trim_warmup)."""
    z = df.iloc[-1]
    ext = _naslednji(df)
    drzi, raven, posel = position(ext, cfg), _levels(ext, cfg), traded_fraction(ext, cfg)
    i = -1 if zaprta else -2                    # vrstica, ki velja danes

    lasten_zdaj = int(z["signal_state"]) == S_BULL
    lasten = lasten_zdaj if zaprta else int(z["prev_signal_state"]) == S_BULL
    btc = ext["btc_prev_signal_state"].iloc[i] == S_BULL if "btc_prev_signal_state" in ext else None

    # Koliko dni velja potrjeni lastni signal.
    obrat = lasten_zdaj != lasten
    dni = int(df["bars_since_signal"].iloc[-2]) + 1 if obrat else int(z["bars_since_signal"])

    pogoji = {"kanal": bool(z["donchian_ok"]), "naklon": bool(z["track_rising_window"]),
              "MA200": bool(z["regime_ok"]), "pregretje": not bool(z["blowoff"])}
    # Ob nakupnem signalu se stevec ponastavi na 0; premor je takrat ze mimo.
    premor = 0 if lasten_zdaj else max(cfg.reentry_hold - int(z["bars_since_signal"]), 0)
    manjka = max(cfg.confirm_bars - int(z["bull_hold"]), 0)
    return {
        "cena": float(z["close"]), "dan": z.name,
        "drzi": float(drzi.iloc[i]) * 100, "raven": float(raven[i]),
        "dno": cfg.bear_alloc_pct / 100.0,
        "lasten": lasten, "obrat": obrat, "btc": btc, "dni": dni,
        # Posel, ki ga sprozi danasnja sveca, ce se zapre pri tej ceni.
        "jutri": float(drzi.iloc[-1]) * 100 if not zaprta and posel.iloc[-1] > 1e-9 else None,
        "pogoji": pogoji,
        "kanal": float(z["donchian_pos"]) * 100,
        "do_kanala": (float(z["donchian_trigger"]) / float(z["close"]) - 1) * 100,
        "naklon": (float(z["trackline"]) / float(z["track_ref"]) - 1) * 100,
        "do_ma": (float(z["close"]) / float(z["ma_long"]) - 1) * 100,
        "ma_pada": bool(z["ma_long_falling"]),
        "dist": float(z["dist_pct"]), "rsi": float(z["rsi"]),
        "premor": premor, "potrjenih": min(int(z["bull_hold"]), cfg.confirm_bars),
        # Najmanj dni do nakupnega signala, ce so odslej vsi pogoji izpolnjeni.
        "najprej": max(premor, manjka),
        "pod": int(z["below_count"]),
        "vol": float(ext["vol60_prev"].iloc[i]) if "vol60_prev" in ext else float("nan"),
        # Razlage pogojev so iste kot na strani Lean, z danasnjimi stevilkami.
        "tip_vstop": [g[4] for g in D.entry_gates(z, cfg)],
        "tip_izstop": D.exit_gates(z, cfg)[0][4],
        "premori": (D._reentry_info(df, df, cfg, "") or {}).get("gaps", []),
        "do_izstopa": (float(z["tl_lower"]) / float(z["close"]) - 1) * 100,
    }


# ── cela knjiga in zadnji posli ──────────────────────────────────────────────

def knjiga(okviri: dict, cene: dict, cfg: LeanConfig) -> dict:
    """Ista knjiga kot prva vrstica na strani sestave, z njeno kodo in privzetimi
    nastavitvami: od SESTAVA_OD, mesecno uravnavanje, sesto mesto XRP in nato HYPE."""
    baze = {k: trim_warmup(f) for k, f in okviri.items()}
    sig = {k: (position(b, cfg), traded_fraction(b, cfg).fillna(0.0)) for k, b in baze.items()}
    konec = min(c.index[-1] for c in cene.values())
    idx = cene["BTC"].loc[pd.Timestamp(SESTAVA_OD, tz="UTC"):konec].index
    utezi = {("SESTO" if k == "HYPE" else k): u for k, u in D.KNJIGA_UTEZI.items()}
    hype_od = sig["HYPE"][0].index[0]
    _, _, _, pot = sestava._knjiga(idx, cene, sig, utezi, FEE * 100, True, hype_od, 1)
    vrh = int(pot.argmax())
    # Delezi danes: od zadnjega uravnavanja (konec prejsnjega meseca) rastejo sami.
    mes = idx[(idx.year == idx[-1].year) & (idx.month == idx[-1].month)]
    vred = {}
    for k, u in D.KNJIGA_UTEZI.items():
        poz, trg = (x.reindex(mes) for x in sig[k])
        r = cene[k]["close"].pct_change().reindex(mes).fillna(0.0)
        vred[k] = u * (1 + poz * r - trg.fillna(0.0) * FEE / 100).prod(), float(poz.iloc[-1])
    return {"v_trgu": sum(v * p for v, p in vred.values()) / sum(v for v, _ in vred.values()) * 100,
            "padec": (pot[-1] / pot[vrh] - 1) * 100, "vrh": idx[max(vrh - 1, 0)],
            "od": idx[0], "hype_od": hype_od}


def posli_kovanca(sym: str, df: pd.DataFrame, cfg: LeanConfig, zaprta: bool) -> list[dict]:
    """Vsi posli kovanca. Datum je dan, ob zaprtju katerega se je trgovalo."""
    f = _naslednji(df) if zaprta else df        # posel nezaprte svece se ni zgodil
    drzi, trg = position(f, cfg).to_numpy(), traded_fraction(f, cfg).to_numpy()
    raven, cena = _levels(f, cfg), f["close"].to_numpy(float)
    lasten = (f["prev_signal_state"] == S_BULL).to_numpy()
    btc = (f["btc_prev_signal_state"] == S_BULL).to_numpy() if "btc_prev_signal_state" in f else None
    out = []
    for i in range(1, len(f)):
        if trg[i] <= 1e-9:
            continue
        # Delez tik pred poslom: vcerajsnji, premaknjen z vcerajsnjo ceno.
        rast = drzi[i - 1] * (cena[i - 1] / cena[i - 2] if i > 1 else 1.0)
        prej = rast / (rast + 1 - drzi[i - 1])
        razlog = []
        if lasten[i] != lasten[i - 1]:
            razlog.append(f"lasten signal {'v trend' if lasten[i] else 'ven'}")
        if (btc is not None and btc[i] != btc[i - 1] and raven[i] != raven[i - 1]
                and not (cfg.alt_btc_hedged and razlog)):   # tam ob lastnem poslu BTC ne odloca
            razlog.append(f"BTC signal {'v trend' if btc[i] else 'ven'}")
        if not razlog:
            razlog.append("volatilnost" if raven[i] == raven[i - 1] else "omejitev delne pozicije")
        out.append({"dan": f.index[i - 1], "sym": sym, "prej": prej * 100, "potem": drzi[i] * 100,
                    "cena": cena[i - 1], "razlog": ", ".join(razlog)})
    return out


@st.cache_data(max_entries=6, show_spinner=False)
def _pregled(pravilo: str, kljuc: tuple, _cene: dict) -> tuple:
    """(stanja, posli, napake, knjiga) za vse kovance. Shranjeno, da klik na
    kovanec ne racuna vsega znova; `kljuc` se spremeni z vsako novo ceno."""
    cfg = D._cfg(pravilo)
    okviri, stanja, napake, posli, b = {}, {}, {}, [], None
    for k in KOVANCI:
        sveca, _, nap, _ = _cene[k]
        try:
            if sveca is None:
                raise RuntimeError(" | ".join(nap))
            f = run_strategy(sveca, None if k == "BTC" else _cene["BTC"][0], cfg).df
            zaprta = not D._bar_unclosed(sveca.index[-1], k)
            stanja[k] = stanje(trim_warmup(f), cfg, zaprta)
            posli += posli_kovanca(k, trim_warmup(f), cfg, zaprta)
            okviri[k] = f
        except Exception as e:  # noqa: BLE001  en kovanec ne sme podreti pregleda
            napake[k] = str(e)
    if len(okviri) == len(KOVANCI) and _cene["XRP"][0] is not None:     # knjiga le z vsemi kovanci
        okviri["XRP"] = run_strategy(_cene["XRP"][0], _cene["BTC"][0], cfg).df
        b = knjiga(okviri, {k: v[0] for k, v in _cene.items()}, cfg)
    return stanja, posli, napake, b


# ── pregled ──────────────────────────────────────────────────────────────────

def _st(v: float, dec: int = 1, predznak: bool = True) -> str:
    t = f"{v:{'+' if predznak else ''},.{dec}f}"
    return t.replace(",", " ").replace(".", ",").replace("-", "−")


def _dni(n: int) -> str:
    return f"{n} " + {1: "dan", 2: "dneva"}.get(n, "dni")


def _datum(ts) -> str:
    return f"{ts.day}. {ts.month}."


def _caka(s: dict, cfg: LeanConfig) -> tuple[str, str, str]:
    """(glavno, pojasnilo, barva) za zadnji stolpec."""
    if s["obrat"]:
        kaj = "Prodaja" if s["lasten"] else "Nakup"
        return (f"{kaj} ob današnjem zaprtju", "če cena do 00:00 UTC ostane na tej strani meje",
                D.COL_NEUTRAL)
    if s["lasten"]:
        if s["pod"]:
            return (f"Pod prodajno mejo {s['pod']}/{cfg.exit_grace_bars}",
                    f"prodaja čez {_dni(cfg.exit_grace_bars - s['pod'])}, če ostane pod njo",
                    D.COL_NEUTRAL)
        return "Drži", f"prodajna meja je {_st(s['do_izstopa'])} % od cene", D.COL_TEXT
    ne = [k for k, ok in s["pogoji"].items() if not ok]
    kdaj = _datum(s["dan"] + pd.Timedelta(days=s["najprej"]))
    if ne:
        return "Čaka pogoje: " + ", ".join(ne), f"nakup najprej {kdaj}, čez {_dni(s['najprej'])}", D.COL_TEXT
    kaj = ("Čaka konec premora" if s["premor"] > cfg.confirm_bars - s["potrjenih"]
           else "Čaka potrditev")
    return f"{kaj}, še {_dni(s['najprej'])}", f"nakup {kdaj}, če pogoji zdržijo", D.COL_NEUTRAL


def _oznaka(s: dict) -> tuple[str, str]:
    if s["raven"] >= 1 - 1e-9:
        return "KUPLJEN", D.COL_BULL
    if s["raven"] > s["dno"] + 1e-9:
        return "DELNO", D.COL_NEUTRAL
    return "CASH", D.COL_DIM


# ── razlage ob prehodu z misko ───────────────────────────────────────────────

def _tip(*vrstice: str) -> str:
    """Atribut `title`, kot na strani Lean. Prazen niz je prazna vrstica."""
    return ' title="' + "&#10;".join(html.escape(v) for v in vrstice) + '"'


def _tip_pozicija(s: dict, cfg: LeanConfig) -> str:
    """Kako iz signalov nastane odstotek, ki se drzi danes."""
    dno = cfg.bear_alloc_pct
    trend = {True: "v trendu", False: "zunaj"}
    v = ["KOLIKO SE DRŽI DANES", ""]
    if s["btc"] is None or not (cfg.alt_btc_hedged or cfg.alt_btc_mix):
        v += [f"  lasten signal v trendu → 100 %, zunaj → {dno:.0f} %"]
    elif cfg.alt_btc_hedged:
        v += ["  lasten signal v trendu → 100 %",
              f"  BTC gre v trend pred altom → {cfg.hedged_pct:.0f} %, največ {cfg.hedged_max_days} dni",
              f"  sicer → {dno:.0f} %"]
    else:
        v += ["  lasten in BTC signal v trendu → 100 %",
              f"  samo eden v trendu → {_st(50 + dno / 2, 1, False)} %",
              f"  noben v trendu → {dno:.0f} %"]
    if cfg.use_vol_sizing:
        v += ["", f"Kupljeni delež se zmanjša, če je volatilnost 60 dni nad {cfg.target_vol_pct:.0f} % na leto:",
              f"  delež × {cfg.target_vol_pct:.0f} / volatilnost"]
    v += ["", f"Danes:  lasten signal {trend[s['lasten']]}"
          + ("" if s["btc"] is None else f", BTC signal {trend[bool(s['btc'])]}"),
          f"        osnovni delež {_st(s['raven'] * 100, 1, False)} %"
          + (f", volatilnost {s['vol']:.0f} %" if cfg.use_vol_sizing and s["vol"] == s["vol"] else ""),
          f"        drži se {_st(s['drzi'], 1, False)} %",
          "", "Med posli se delež premika s ceno, zato ni točno enak osnovnemu."]
    if s["jutri"] is not None:
        v += [f"Če se današnja sveča zapre tako, bo jutri {s['jutri']:.0f} %."]
    return _tip(*v)


def _tip_signal(cfg: LeanConfig) -> str:
    return _tip("LASTEN SIGNAL KOVANCA", "",
                f"  V trend gre, ko vsi štirje pogoji zdržijo {cfg.confirm_bars} zaprtja zapored",
                f"  in je od zadnje prodaje minilo vsaj {cfg.reentry_hold} dni.", "",
                f"  Ven gre po {cfg.exit_grace_bars} zaprtjih zapored pod prodajno mejo",
                "  ali takoj ob pregretju.", "",
                "Število dni pove, kako dolgo velja sedanji signal.")


def _tip_premor(cfg: LeanConfig, s: dict | None = None) -> str:
    v = ["PREMOR PO PRODAJI", "",
         f"  Po prodaji strategija vsaj {cfg.reentry_hold} dni ne kupi, tudi če so pogoji izpolnjeni.",
         "  Potrditev se med premorom že lahko šteje."]
    if s and not s["lasten"]:
        v += ["", f"Danes:  od prodaje {_dni(s['dni'])}, "
              + (f"še {_dni(s['premor'])} premora" if s["premor"] else "premor je končan")]
    if s and s["premori"]:
        g = sorted(s["premori"])
        v += [f"Doslej: ponovnih nakupov {len(g)}, srednji (mediana) {_dni(g[len(g) // 2])} po prodaji"]
    return _tip(*v)


def _tip_potrditev(cfg: LeanConfig, s: dict | None = None) -> str:
    v = ["POTRDITEV", "",
         f"  Vsi štirje pogoji morajo držati {cfg.confirm_bars} dnevna zaprtja zapored.",
         "  En dan z neizpolnjenim pogojem vrne štetje na 0."]
    if s and not s["lasten"]:
        v += ["", f"Danes:  {s['potrjenih']} od {cfg.confirm_bars}, z današnjo svečo vred"]
    return _tip(*v)


def _tip_caka(cfg: LeanConfig, s: dict) -> str:
    """Kupljen: Leanovo izstopno pravilo. Zunaj: kaj vse mora biti pred nakupom."""
    if s["lasten"]:
        return f' title="{s["tip_izstop"]}"'
    kljuke = [f"  {'✓' if ok else '✕'} {'brez pregretja' if k == 'pregretje' else k}"
              for k, ok in s["pogoji"].items()]
    return _tip("PRED NAKUPOM MORA BITI", "", *kljuke,
                f"  {'✕' if s['premor'] else '✓'} premor {cfg.reentry_hold} dni po prodaji",
                f"  {'✓' if s['potrjenih'] >= cfg.confirm_bars else '✕'} potrditev,"
                f" {s['potrjenih']} od {cfg.confirm_bars}", "",
                "Datum je najzgodnejši možen in velja, če so odslej vsa zaprtja",
                "z izpolnjenimi pogoji. Kupi se ob zaprtju tistega dne.")


def _celica(ime: str, ok: bool, vrednost: str, opis: str, tip: str) -> str:
    b = D.COL_BULL if ok else D.COL_BEAR
    return (f'<div class="c" title="{tip}"><b style="color:{b}">{"✓" if ok else "✕"}</b>'
            f'<div><div class="o mob">{ime}</div><div class="v">{vrednost}</div>'
            f'<div class="o">{opis}</div></div></div>')


def _vrstica(ime: str, s: dict, cfg: LeanConfig) -> str:
    oznaka, barva = _oznaka(s)
    glavno, pojasnilo, cb = _caka(s, cfg)
    if s["btc"] is None or ime == "BTC":
        zakaj = ""
    else:
        zakaj = {(True, True): "oba signala", (True, False): "samo lasten signal",
                 (False, True): "samo BTC signal", (False, False): "noben signal"}[
                     (s["lasten"], bool(s["btc"]))]
    if s["jutri"] is not None:
        zakaj = f'<span style="color:{D.COL_NEUTRAL}">ob zaprtju → {s["jutri"]:.0f} %</span>'
    p, tip = s["pogoji"], s["tip_vstop"]
    kanal = "v zgornji četrtini" if p["kanal"] else f"manjka {_st(s['do_kanala'])} %"
    pogoji = (
        _celica("Kanal 20 dni", p["kanal"], f"{s['kanal']:.0f} %", kanal, tip[0])
        + _celica("Naklon", p["naklon"], f"{_st(s['naklon'])} %", "raste" if p["naklon"] else "ne raste",
                  tip[1])
        + _celica("MA200", p["MA200"], f"{_st(s['do_ma'], 0)} %", "MA pada" if s["ma_pada"] else "MA ne pada",
                  tip[2])
        + _celica("Pregretje", p["pregretje"], f"{_st(s['dist'], 0)} %", f"RSI {s['rsi']:.0f}",
                  tip[3]))
    if s["lasten"]:
        premor = potrditev = '<div class="o">–</div>'
    else:
        n = cfg.reentry_hold
        premor = ('<div class="v">končan</div>' if not s["premor"] else
                  f'<div class="v">še {_dni(s["premor"])}</div>'
                  f'<div class="trak"><i style="width:{(n - s["premor"]) / n * 100:.0f}%"></i></div>')
        pike = "".join(f'<i class="{"on" if k < s["potrjenih"] else ""}"></i>'
                       for k in range(cfg.confirm_bars))
        potrditev = f'<div class="pike">{pike}</div><div class="o">{s["potrjenih"]} od {cfg.confirm_bars}</div>'
    dec = 0 if s["cena"] >= 1000 else 2
    return (
        f'<div class="vr" style="border-left-color:{barva}">'
        f'<div><div class="ime">{ime}</div><div class="o">${_st(s["cena"], dec, False)}</div></div>'
        f'<div class="st"{_tip_pozicija(s, cfg)}><span class="chip" style="color:{barva};background:{barva}22">{oznaka}</span>'
        f'<div><div class="v">{s["drzi"]:.0f} %</div><div class="o">{zakaj}</div></div></div>'
        f'<div{_tip_signal(cfg)}><div class="v">{"v trendu" if s["lasten"] else "zunaj"}</div>'
        f'<div class="o">{_dni(s["dni"])}</div></div>'
        f'<div class="pog{" bled" if s["lasten"] else ""}">{pogoji}</div>'
        f'<div{_tip_premor(cfg, s)}><div class="o mob">Premor</div>{premor}</div>'
        f'<div{_tip_potrditev(cfg, s)}><div class="o mob">Potrditev</div>{potrditev}</div>'
        f'<div class="caka"{_tip_caka(cfg, s)}><div style="color:{cb}">{glavno}</div><div class="o">{pojasnilo}</div></div>'
        f'</div>')


def _glava(cfg: LeanConfig) -> str:
    """Imena stolpcev. Tu je razlaga splosna, v vrsticah je z danasnjimi stevilkami."""
    ma = cfg.ma_long_len
    pogoji = {
        "Kanal 20 dni": _tip(
            f"KANAL {cfg.donchian_period} DNI, pogoj za nakup", "",
            f"  Cena mora biti v zgornjih {100 - cfg.donchian_top_frac * 100:.0f} % razpona zadnjih"
            f" {cfg.donchian_period} dni,",
            "  med najnižjo (0 %) in najvišjo ceno (100 %)."),
        "Naklon": _tip(
            "NAKLON, pogoj za nakup", "",
            f"  Trendna črta je sredina med najvišjo in najnižjo ceno {cfg.track_period} dni.",
            f"  Danes mora biti višja kot pred {cfg.track_slope_bars} dnevi. Odstotek je razlika."),
        "MA200": _tip(
            f"MA{ma}, pogoj za nakup", "",
            f"  Cena je nad {ma}-dnevnim povprečjem ali pa povprečje ne pada. Dovolj je eno.",
            "  Odstotek pove, koliko je cena nad povprečjem ali pod njim."),
        "Pregretje": _tip(
            "PREGRETJE, prepreči nakup in takoj proda", "",
            f"  Cena je več kot {cfg.blowoff_dist_pct:.0f} % nad trendno črto in RSI nad 80.",
            "  Veljati mora oboje. Kljukica pomeni, da pregretja ni."),
    }
    stanje_ = _tip("STANJE DANES", "", "  KUPLJEN = poln delež",
                   "  DELNO = del, ker ni izpolnjeno vse za poln delež",
                   f"  CASH = zunaj, ostane približno {cfg.bear_alloc_pct:.0f} %", "",
                   "Velja po zadnjem dnevnem zaprtju (00:00 UTC).")
    caka = _tip("KAJ SE ČAKA", "", "  Zunaj: kateri pogoji manjkajo in kdaj je nakup najprej možen.",
                "  V trendu: kako daleč je prodajna meja.")
    return ('<div class="vr gl"><div>Kovanec</div>'
            f'<div{stanje_}>Stanje danes</div><div{_tip_signal(cfg)}>Lasten signal</div>'
            '<div class="pog">' + "".join(f"<div{x}>{n}</div>" for n, x in pogoji.items()) + "</div>"
            f'<div{_tip_premor(cfg)}>Premor</div><div{_tip_potrditev(cfg)}>Potrditev</div>'
            f'<div{caka}>Kaj se čaka</div></div>')


def _html_knjiga(b: dict) -> str:
    utezi = ", ".join(f"{k} {u * 100:.0f} %" for k, u in D.KNJIGA_UTEZI.items())
    osnova = [f"  Ista knjiga kot na strani sestave: od {b['od']:%d. %m. %Y}, uteži {utezi}.",
              f"  Na uteži se vrača vsak mesec. Do {b['hype_od']:%d. %m. %Y} je namesto HYPE v njej XRP.",
              f"  Provizija {_st(FEE, 2, False)} % na stran. Izračun po izbranem pravilu, ne stanje računa."]
    trg = _tip("KOLIKO KNJIGE JE V TRGU", "", "  Vsota deležev vseh kovancev, ostalo je v cashu.", "", *osnova)
    pad = _tip("PADEC Z VRHA", "", "  Koliko je knjiga danes pod svojo najvišjo vrednostjo, na živi ceni.", "", *osnova)
    vrh = "na vrhu" if b["padec"] > -0.05 else f"{_st(b['padec'])} %"
    od = "" if b["padec"] > -0.05 else f'<span class="o"> od {b["vrh"].day}. {b["vrh"].month}. {b["vrh"].year}</span>'
    return (f'<div class="knj"><div{trg}><div class="o">Cela knjiga v trgu</div>'
            f'<div class="kv">{b["v_trgu"]:.0f} %</div></div>'
            f'<div{pad}><div class="o">Knjiga pod vrhom</div><div class="kv">{vrh}{od}</div></div></div>')


def _html_posli(posli: list[dict]) -> str:
    glava = (
        ("Zaprtje", _tip("Dan, ob zaprtju katerega se je trgovalo (00:00 UTC). Delež velja od naslednjega dne.")),
        ("Kovanec", ""), ("Posel", ""),
        ("Delež", _tip("Delež kovančevega dela knjige pred poslom in po njem.")),
        ("Cena", _tip("Cena ob zaprtju tistega dne.")),
        ("Razlog", _tip("RAZLOG", "", "  lasten signal: kovanec je šel v trend ali iz njega",
                        "  BTC signal: BTC je šel v trend ali iz njega in premaknil delež alta",
                        "  volatilnost: delež se je prilagodil nihanju cene, signal je ostal isti")))
    v = "".join(f"<div{x}>{n}</div>" for n, x in glava)
    v = f'<div class="ps gl">{v}</div>'
    for x in posli:
        nakup = x["potem"] > x["prej"]
        v += (f'<div class="ps"><div>{x["dan"].day}. {x["dan"].month}. {x["dan"].year}</div><div><b>{x["sym"]}</b></div>'
              f'<div style="color:{D.COL_BULL if nakup else D.COL_BEAR};font-weight:600">'
              f'{"nakup" if nakup else "prodaja"}</div>'
              f'<div>{x["prej"]:.0f} % → {x["potem"]:.0f} %</div>'
              f'<div>${_st(x["cena"], 0 if x["cena"] >= 1000 else 2, False)}</div><div>{x["razlog"]}</div></div>')
    return f'<div class="posli">{v}</div>'


# Celice z razlago lezijo nad prosojnim gumbom vrstice, sicer se razlaga ne bi
# pokazala. Klik nanje zato posredujemo gumbu iste vrstice.
KLIK = """<script>
if (!window.altiKlik) {
  window.altiKlik = true;
  document.addEventListener("click", e => {
    const c = e.target.closest('[class*="st-key-vrsta_"] .vr [title]');
    if (c) c.closest('[class*="st-key-vrsta_"]').querySelector("button").click();
  });
}
</script>"""


def _css(izbran: str) -> str:
    T, DIM, P, B, G = D.COL_TEXT, D.COL_DIM, D.COL_PANEL, D.COL_BORDER, D.COL_BG
    return f"""<style>
    header[data-testid="stHeader"] {{display:none}}
    .stApp, section.main {{background:{G}}}
    div.block-container {{padding:1.2rem 1.5rem 1rem;max-width:1600px}}
    .stApp p, .stApp label, .stApp summary span, .stApp [data-testid="stMarkdownContainer"],
    .stApp button[data-baseweb="tab"] p {{color:{T}}}
    .stApp [data-testid="stExpander"] details {{border-color:{B};background:{P}}}
    .stApp [data-testid="stExpander"] summary {{background:{P}}}
    section[data-testid="stSidebar"] {{background:{P};border-right:1px solid {B}}}
    .stApp [data-testid="stDownloadButton"] button, .stApp .st-key-osvezi button
      {{background:{P};border:1px solid {B}}}
    .st-key-pregled {{gap:6px}}
    .st-key-pregled [data-testid="stMarkdownContainer"] {{margin-bottom:0}}
    .vr {{display:grid;grid-template-columns:.8fr 1.6fr .8fr 4.4fr .9fr .8fr 2.3fr;gap:16px;
      align-items:center;background:{P};border:1px solid {B};border-left:4px solid {B};
      border-radius:6px;padding:11px 16px;font-size:13px;line-height:1.35;color:{T}}}
    .vr.gl {{background:none;border-color:transparent;padding-top:0;padding-bottom:0;
      font-size:11px;color:{DIM}}}
    .pog {{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}}
    .bled {{opacity:.45}}
    .mob {{display:none}}
    .stApp [data-testid="stSpinner"], .stApp [data-testid="stSpinner"] * {{background:transparent}}
    .vrh {{display:flex;gap:36px;flex-wrap:wrap;margin:0 0 6px 4px}}
    .knj {{display:flex;gap:36px;margin-left:auto;margin-right:4px}}
    .knj [title], .posli [title] {{cursor:help}}
    .kv {{font-size:21px;font-weight:700;color:{T};font-variant-numeric:tabular-nums}}
    .posli {{padding:0 4px}}
    .ps {{display:grid;grid-template-columns:1fr .7fr .8fr 1.2fr 1fr 2.6fr;gap:12px;padding:6px 0;
      font-size:13px;color:{T};font-variant-numeric:tabular-nums;border-top:1px solid {B}}}
    .ps.gl {{border-top:none;font-size:11px;color:{DIM}}}
    .ime {{font-size:16px;font-weight:700}}
    .v {{font-variant-numeric:tabular-nums;font-weight:600;white-space:nowrap}}
    .o {{font-size:11px;color:{DIM};font-variant-numeric:tabular-nums}}
    .st, .c {{display:flex;align-items:center;gap:9px}}
    .c {{align-items:flex-start;gap:7px}}
    .chip {{font-size:12px;font-weight:700;border-radius:4px;padding:4px 0;width:76px;
      text-align:center;flex:none}}
    .caka {{font-weight:600}} .caka .o {{font-weight:400}}
    .trak {{height:4px;border-radius:2px;background:{B};margin-top:5px;max-width:80px}}
    .trak i {{display:block;height:4px;border-radius:2px;background:{D.COL_NEUTRAL}}}
    .pike {{display:flex;gap:4px;padding:4px 0}}
    .pike i {{width:9px;height:9px;border-radius:50%;border:1.5px solid {DIM}}}
    .pike i.on {{background:{D.COL_BULL};border-color:{D.COL_BULL}}}
    [class*="st-key-vrsta_"] {{position:relative}}
    [class*="st-key-odpri_"] {{position:absolute !important;inset:0;height:100%;width:100% !important;z-index:2}}
    .vr [title] {{cursor:help}}
    [class*="st-key-vrsta_"] .vr [title] {{position:relative;z-index:3}}
    [class*="st-key-odpri_"] * {{height:100%;width:100%}}
    [class*="st-key-odpri_"] button {{opacity:0;cursor:pointer}}
    [class*="st-key-vrsta_"]:hover .vr {{border-top-color:{DIM};border-right-color:{DIM};border-bottom-color:{DIM}}}
    [class*="st-key-vrsta_"]:focus-within .vr {{outline:2px solid {D.COL_BLUE};outline-offset:1px}}
    .st-key-vrsta_{izbran} .vr {{outline:2px solid {D.COL_BLUE}}}
    @media (max-width:1100px) {{
      .vr {{grid-template-columns:1fr 1.7fr 1fr;row-gap:12px}} .vr.gl {{display:none}} .mob {{display:block}}
      .pog, .caka {{grid-column:1/-1}}
    }}
    @media (max-width:560px) {{
      .pog {{grid-template-columns:repeat(2,1fr)}} .knj {{margin-left:0}}
      .ps {{grid-template-columns:1.2fr .8fr .9fr 1.4fr}} .ps > :nth-child(5) {{display:none}}
      .ps > :nth-child(6) {{grid-column:1/-1;color:{DIM}}} .ps.gl > :nth-child(6) {{display:none}}
    }}
    </style>"""


# ── pogled Lean za izbrani kovanec ───────────────────────────────────────────

def _podrobno(sym: str, cene: dict, cfg: LeanConfig, pravilo: str,
              od: datetime.date | None, do: datetime.date) -> None:
    """Isti razdelki, isti vrstni red in isti izracun kot `diversitas.dashboard.main`.

    Tudi dolzina zgodovine je Leanova: od nje sta odvisna najhujse leto in delez
    pred prvim poslom, zato bi z daljso zgodovino dobili drugacne stevilke.
    """
    H = dict(unsafe_allow_html=True)
    if od is None:
        bars = 2000 + OGREVANJE
    else:
        bars = max(600, (((datetime.date.today() - od).days + OGREVANJE + D.PREDZGODOVINA) // 100 + 1) * 100)
    polni = run_strategy(cene[sym][0].tail(bars),
                         None if sym == "BTC" else cene["BTC"][0].tail(bars), cfg).df
    vse = trim_warmup(polni)
    df = vse.loc[str(od) if od else None:str(do)]
    if len(df) < 2:
        st.warning("V izbranem obdobju ni podatkov, izberi daljše.")
        return
    dno = float(cfg.bear_alloc_pct)

    s = build_summary(df)
    s["prev_signal"] = build_summary(df.iloc[:-1])["signal"]
    s["reentry"] = D._reentry_info(df, vse, cfg, sym)
    posli = D._build_trade_ledger(df)
    m = D._compute_metrics(df, dno, df_full=polni, fee_per_side_pct=FEE)
    poz, trg = position(vse, cfg), traded_fraction(vse, cfg)
    polni_g = None if pravilo == D.OSNOVA else polni        # grafi: delez iz cele zgodovine
    if pravilo == D.OSNOVA:
        bull = (D._prev_state(df) == S_BULL).astype(float)
        izpostavljenost = (bull * 100 + (1 - bull) * dno).mean()
    else:
        # Lean pri Alloc in Exposure steje samo lasten signal; tu so tudi delne pozicije.
        s["position_next"] = position(_naslednji(vse.loc[:df.index[-1]]), cfg).iloc[-1] * 100
        izpostavljenost = poz.reindex(df.index).mean() * 100
    najslabse = D._worst_windows_from_sr(
        poz * vse["close"].pct_change().fillna(0.0) - trg * (FEE / 100), D.TRADING_DAYS)

    spx = spx_m = None
    try:
        c = D._load_spx(bars).reindex(df.index.tz_localize(None).normalize(), method="ffill")
        r = c.set_axis(df.index).pct_change().fillna(0.0)
        spx, spx_m = (1 + r).cumprod() * 100, D._stats(r, td=252)
    except Exception:  # noqa: BLE001  S&P je le primerjava, stran dela tudi brez njega
        pass

    st.markdown(D._status_bar(s, sym, cfg), **H)
    st.markdown(D._render_kpi_cards(m, posli, float(izpostavljenost),
                                    spx_m=spx_m, worst_w=najslabse), **H)
    st.markdown(D._section_label(f"Price chart · {sym}/USD"), **H)
    st.plotly_chart(D._build_price_chart(df, sym, dno, df_full=polni_g), width="stretch", key="cena")
    D._render_gates_and_status(df, s, cfg, sym)
    st.markdown(D._section_label(f"Signal timeline · {sym}"), **H)
    st.plotly_chart(D._build_signal_timeline(df), width="stretch", key="trak")
    st.markdown(D._section_label(f"Performance · {sym} strategy vs buy & hold"), **H)
    st.plotly_chart(D._build_equity_chart(m, symbol=sym, spx_eq=spx), width="stretch", key="krivulja")
    if najslabse:
        with st.expander("Stress test · worst 1-year window"):
            st.markdown(D._render_stress_test_table(najslabse, sym), **H)
            st.plotly_chart(D._build_stress_test_chart(
                najslabse["_roll_cagr"], najslabse["cagr_start"], najslabse["cagr_end"], sym),
                width="stretch", key="stres")
    l, d = st.columns(2, gap="medium")
    l.plotly_chart(D._build_rolling_sharpe(df, dno, title=f"Rolling 90-day Sharpe · {sym}", df_full=polni_g),
                   width="stretch", key="sharpe")
    d.plotly_chart(D._build_monthly_heatmap(df, dno, title=f"Monthly returns · {sym} (%)", df_full=polni_g),
                   width="stretch", key="meseci")
    l, d = st.columns([8, 2])
    l.markdown(D._section_label(f"Trade ledger · {len(posli)} trades"), **H)
    d.download_button("Export CSV", D._trades_to_csv(posli), f"trades_{sym}.csv", "text/csv",
                      width="stretch")
    st.markdown(D._render_trade_ledger(posli, n=len(posli)), **H)
    if pravilo != D.OSNOVA:
        st.caption(D.OPOMBA_POSLI)
    l, d = st.columns(2, gap="medium")
    l.plotly_chart(D._build_trade_distribution(posli), width="stretch", key="porazdelitev")
    d.plotly_chart(D._build_trade_scatter(posli), width="stretch", key="raztros")


# ── stran ────────────────────────────────────────────────────────────────────

def main() -> None:
    st.set_page_config(page_title="Diversitas Alti", page_icon="📈", layout="wide",
                       initial_sidebar_state="collapsed")
    D._set_theme(st.session_state.get("temno", True))
    izbran = st.session_state.setdefault("kovanec", "BTC")
    st.markdown(_css(izbran), unsafe_allow_html=True)

    with st.sidebar:
        pravilo = D.PRAVILO_75 if st.toggle("Alt kupi z BTC: 75 %, do 40 dni", value=False,
                                            key="pravilo_75", help=D.PRAVILO_OPIS) else D.OSNOVA
        obdobje = OBDOBJA[st.selectbox("Obdobje v podrobnem pogledu", list(OBDOBJA))]
        do = datetime.date.today()
        if obdobje == "meri":
            od = st.date_input("Od", value=do - datetime.timedelta(days=1095), max_value=do)
            do = st.date_input("Do", value=do, max_value=do)
        elif obdobje == "letos":
            od = datetime.date(do.year, 1, 1)
        else:
            od = None if obdobje is None else do - datetime.timedelta(days=obdobje)
        st.checkbox("Temna tema", value=True, key="temno")
        if st.button("Osveži cene", key="osvezi", width="stretch"):
            _cene.clear()
    D._NACIN.ime = pravilo                   # grafi Lean berejo pravilo od tu
    cfg = D._cfg(pravilo)

    cene = _cene({s: _viri(s) for s in (*KOVANCI, "XRP")}, BARS)
    if cene["BTC"][0] is None:
        _cene.clear()
        st.error("Cen za BTC ni bilo mogoče naložiti, brez njih pa ni signala za alte. "
                 + " | ".join(cene["BTC"][2]))
        st.stop()

    # Kljuc: zadnja sveca vsakega kovanca in dan, ker ta odloca, ali je sveca zaprta.
    kljuc = (str(pd.Timestamp.now(tz="UTC").date()),
             *((k, len(v[0]), str(v[0].index[-1]), *v[0].iloc[-1]) for k, v in cene.items() if v[0] is not None))
    stanja, posli, napake, b = _pregled(pravilo, kljuc, cene)

    po = {"KUPLJEN": [], "DELNO": [], "CASH": []}
    for k, s in stanja.items():
        po[_oznaka(s)[0]].append(k)
    st.markdown(
        '<div class="vrh">' + "".join(
            f'<div><span style="color:{b};font-size:12px;font-weight:700">{n}</span>'
            f'<div style="font-size:21px;font-weight:700;color:{D.COL_TEXT}">{", ".join(po[o]) or "–"}</div></div>'
            for o, n, b in (("KUPLJEN", "Kupljeni", D.COL_BULL), ("DELNO", "Delno kupljeni", D.COL_NEUTRAL),
                            ("CASH", "V cashu", D.COL_DIM)) if po[o] or o != "DELNO")
        + (_html_knjiga(b) if b else "") + "</div>",
        unsafe_allow_html=True)

    def izberi(k: str) -> None:
        st.session_state["kovanec"] = k

    with st.container(key="pregled"):
        st.markdown(_glava(cfg), unsafe_allow_html=True)
        for k in KOVANCI:
            with st.container(key=f"vrsta_{k}"):
                if k in napake:
                    st.markdown(f'<div class="vr" style="display:block"><span class="ime">{k}</span> '
                                f'ni podatkov: {html.escape(napake[k])}</div>', unsafe_allow_html=True)
                    continue
                st.markdown(_vrstica(k, stanja[k], cfg), unsafe_allow_html=True)
                st.button(f"Odpri {k}", key=f"odpri_{k}", on_click=izberi, args=(k,))

    viri = ", ".join(f"{k} {cene[k][1]}" for k in KOVANCI if cene[k][1])
    rezerva = [f"{k} ({v[2][0]})" for k, v in cene.items() if v[1] and v[2] and v[3]]
    zdaj = pd.Timestamp.now(tz="UTC")
    stari = [f"{k} (zadnja sveča {v[0].index[-1]:%d. %m. %Y})" for k, v in cene.items()
             if v[0] is not None and _zastarel(v[0], v[3], zdaj)]
    st.markdown(
        f'<div class="o" style="margin:2px 4px 18px">Tudi v cashu ostane kupljenih približno {cfg.bear_alloc_pct:.0f} %. '
        f'Stanje velja po zadnjem zaprtju, pogoji so na živi ceni. Podatki do '
        f'{max(s["dan"] for s in stanja.values()):%d. %m. %Y}, viri: {viri}.</div>',
        unsafe_allow_html=True)
    if stari:
        st.warning("Cene niso osvežene, stanje in pogoji so lahko zastareli: " + ", ".join(stari)
                   + (". Od BTC so odvisni tudi alti." if any(x.startswith("BTC") for x in stari) else "."))
    if rezerva:
        st.warning("Rezervni vir cen, signal se lahko za kak dan razlikuje: " + html.escape("; ".join(rezerva)))

    zadnji = sorted(posli, key=lambda x: x["dan"], reverse=True)[:ZADNJIH]
    # Zaprto, da se ob kliku na kovanec podrobni pogled odpre takoj pod tabelo.
    with st.expander("Zadnji posli · vsi kovanci"):
        st.markdown(_html_posli(zadnji), unsafe_allow_html=True)

    if izbran in stanja:
        _podrobno(izbran, cene, cfg, pravilo, od, do)

    st.html(KLIK, unsafe_allow_javascript=True)
    st_autorefresh(interval=OSVEZI_S * 1000, key="samodejno")


if __name__ == "__main__":
    main()
