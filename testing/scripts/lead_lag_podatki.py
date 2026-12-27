"""Urne svece za analizo vodenja in zaostajanja (lead-lag).

    python testing/scripts/lead_lag_podatki.py

Binance za BTC, ETH, SOL, BNB, LINK (USDT pari, ~3 leta), Hyperliquid za HYPE
(njihov API vrne najvec zadnjih 5000 svec, torej ~208 dni). Zamrzne v
testing/data/lead_lag/*.parquet; ce datoteka obstaja, je ne prenasa znova.
"""
from __future__ import annotations
import sys, time
from pathlib import Path
import pandas as pd, requests

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from shared.data_source import _binance_fetch  # noqa: E402

OUT = ROOT / "testing" / "data" / "lead_lag"
OUT.mkdir(parents=True, exist_ok=True)
URE = 3 * 365 * 24


def hype_1h() -> pd.DataFrame:
    out = {}
    start = int((pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=400)).timestamp() * 1000)
    for _ in range(30):
        r = requests.post("https://api.hyperliquid.xyz/info", timeout=20,
                          json={"type": "candleSnapshot", "req": {"coin": "HYPE", "interval": "1h",
                                "startTime": start, "endTime": 4_000_000_000_000}})
        r.raise_for_status()
        page = r.json()
        if not page:
            break
        for k in page:
            out[int(k["t"])] = k
        nxt = int(page[-1]["t"]) + 3_600_000
        if nxt <= start or len(page) < 2:
            break
        start = nxt
        time.sleep(0.3)
    rows = [out[k] for k in sorted(out)]
    df = pd.DataFrame({c: [float(x[c[0]]) for x in rows] for c in ("open", "high", "low", "close", "volume")},
                      index=pd.to_datetime([int(x["t"]) for x in rows], unit="ms", utc=True))
    return df


def main() -> int:
    now = pd.Timestamp.now(tz="UTC").floor("h")
    for s in ("BTC", "ETH", "SOL", "BNB", "LINK", "HYPE"):
        p = OUT / f"{s}_1h.parquet"
        if p.exists():
            print(s, "ze zamrznjeno"); continue
        df = hype_1h() if s == "HYPE" else _binance_fetch(f"{s}USDT", "1h", URE)
        df = df[df.index < now]          # brez nezaprte svece
        df.to_parquet(p)
        print(s, len(df), df.index[0], df.index[-1])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
