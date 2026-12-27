"""Diversitas Lean strategy engine — Python port of `diversitas_lean.pine`.

Lean is the stripped-down variant of Diversitas Pro v3:
  - Kijun trackline (direction)
  - 200 MA (regime MA — hard block when below + falling)
  - Blow-off exit
  - Range filter via trackline slope over N bars
  - One state machine (BULL / BEAR) — no conviction score, no separate display

The 50 MA entry gate, the entry-distance gate and the vol-shock exit were removed
on 2026-08-03 after each was shown to leave the position series bit-identical.
The 50 MA and the annualised vol are still COMPUTED — the dashboard plots both —
they simply no longer decide anything. See `config.py` for the evidence and for
the four parameter values at which vol_shock happened to be inert.
"""
from __future__ import annotations
from dataclasses import dataclass, replace
from typing import Optional
import math

import numpy as np
import pandas as pd

from shared import indicators as ind
from .config import LeanConfig, DEFAULT_CONFIG


# Display-only lengths. These used to be config fields (`ma_med_len`,
# `vol_lookback`). They are constants now because nothing reads them on the
# signal path any more — making them tunable would invite someone to sweep a
# knob that cannot change a single trade. Both stay well under `ma_long_len`, so
# `required_history` is unaffected (still 220).
MA_MED_LEN = 50
VOL_LOOKBACK = 20
# Lookback for vol targeting (position sizing, not the signal). 60 days as in the
# measurement that adopted it; a constant, not a knob, for the same reason as above.
VOL_TARGET_LOOKBACK = 60

# State codes
S_BULL = 1
S_NEUTRAL = 2  # only used for displayState (HEDGED background)
S_BEAR = 3


@dataclass
class StrategyResult:
    df: pd.DataFrame
    summary: dict


def compute_features(daily: pd.DataFrame, btc_daily: Optional[pd.DataFrame],
                     cfg: LeanConfig) -> pd.DataFrame:
    """Compute every per-bar feature used by the state machine."""
    df = daily.copy()
    high, low, close = df["high"], df["low"], df["close"]

    # --- Trackline (Kijun) ---
    track_high = ind.highest(high, cfg.track_period)
    track_low = ind.lowest(low, cfg.track_period)
    df["trackline"] = (track_high + track_low) / 2.0
    df["track_rising"] = df["trackline"] > df["trackline"].shift(1)
    # NOTE the shape of this: ONE comparison of today against the bar
    # `track_slope_bars` ago. It does NOT require the trackline to have risen on
    # each of those bars — it may fall for nine days and still pass, as long as
    # today sits above where it was ten days back. The every-bar version is
    # `track_rising` above, which only colours the chart.
    df["track_ref"] = df["trackline"].shift(cfg.track_slope_bars)
    df["track_rising_window"] = df["trackline"] > df["track_ref"]
    buf_amt = df["trackline"] * (cfg.track_buf_pct / 100.0)
    df["tl_upper"] = df["trackline"] + buf_amt
    df["tl_lower"] = df["trackline"] - buf_amt
    df["above_tl"] = close > df["tl_upper"]
    df["below_tl"] = close < df["tl_lower"]
    df["dist_pct"] = (close - df["trackline"]) / df["trackline"] * 100.0

    # --- Moving averages ---
    # ma_med / above_ma_med are display-only: drawn on the chart, not part of
    # bull_condition.
    ma_med = ind.sma(close, MA_MED_LEN)
    ma_long = ind.sma(close, cfg.ma_long_len)
    df["ma_med"] = ma_med
    df["ma_long"] = ma_long
    df["above_ma_med"] = close > ma_med
    df["above_ma_long"] = close > ma_long
    df["ma_long_ref"] = ma_long.shift(cfg.ma_slope)
    df["ma_long_rising"] = ma_long > df["ma_long_ref"]
    df["ma_long_falling"] = ma_long < df["ma_long_ref"]
    df["bear_regime"] = (~df["above_ma_long"]) & df["ma_long_falling"]
    df["regime_ok"] = ~df["bear_regime"]

    # --- RSI (only used by blow-off detector) ---
    df["rsi"] = ind.rsi(close, cfg.rsi_len)

    # --- Volatility (display + position sizing; no longer gates anything) ---
    log_ret = np.log(close / close.shift(1))
    df["log_ret"] = log_ret
    daily_std = ind.stdev_pop(log_ret, VOL_LOOKBACK)
    df["annual_vol"] = daily_std * math.sqrt(cfg.trading_days) * 100.0
    vol_avg50 = ind.sma(df["annual_vol"], 50)
    df["vol_avg50"] = vol_avg50
    # 60-day annualised vol, in percent. Read by `_sleeve_path` (vol targeting,
    # config.use_vol_sizing) one bar late, so a position never uses the close it
    # is held over. Computed here on the full history so trimming the warm-up
    # does not leave the first 60 bars of a trimmed frame without a value.
    df["vol60"] = log_ret.rolling(VOL_TARGET_LOOKBACK).std() * math.sqrt(cfg.trading_days) * 100.0
    df["vol60_prev"] = df["vol60"].shift(1)

    # --- BTC filter (optional) ---
    if cfg.use_btc_filter and btc_daily is not None and not btc_daily.empty:
        btc_close = btc_daily["close"]
        btc_ema50 = ind.ema(btc_close, 50)
        btc_bull = (btc_close > btc_ema50).reindex(df.index).ffill().fillna(False)
        df["btc_bull"] = btc_bull
        df["btc_filter_ok"] = btc_bull
    else:
        df["btc_bull"] = True
        df["btc_filter_ok"] = True

    # --- Entry / exit conditions ---
    # Donchian breakout confirmation (optional; default OFF → factor is all-True).
    if getattr(cfg, "use_donchian", False):
        dc_hi = ind.highest(high, cfg.donchian_period)
        dc_lo = ind.lowest(low, cfg.donchian_period)
        pos_in_chan = (close - dc_lo) / (dc_hi - dc_lo).replace(0, np.nan)
        df["donchian_ok"] = (pos_in_chan > cfg.donchian_top_frac).fillna(False)
        # Display only. `donchian_trigger` is the close the gate would need today:
        # it is the same inequality solved for price, so the dashboard never
        # restates the formula and cannot drift away from it.
        df["dc_hi"], df["dc_lo"] = dc_hi, dc_lo
        df["donchian_pos"] = pos_in_chan
        df["donchian_trigger"] = dc_lo + cfg.donchian_top_frac * (dc_hi - dc_lo)
    else:
        df["donchian_ok"] = True
        df["dc_hi"] = df["dc_lo"] = np.nan
        df["donchian_pos"] = df["donchian_trigger"] = np.nan

    df["trend_break"] = df["below_tl"]
    df["blowoff"] = (df["dist_pct"] > cfg.blowoff_dist_pct) & (df["rsi"] > 80)

    # `above_ma_med` and `dist_entry_ok` used to sit in here; both were implied by
    # the terms that remain, so dropping them changed nothing.
    #
    # `~blowoff` is the opposite case and is here on purpose. Blow-off is an EXIT
    # rule, and the state machine only consults exits while already long — so
    # without this term the same bar can be a valid buy and a screaming sell at
    # once. That is not a corner case: blow-off needs dist_pct > 25 % while entry
    # needs only > 3 %, so EVERY blow-off bar clears the entry hurdle. 30 of the 31
    # blow-off bars in the history satisfy every other entry condition too.
    #
    # It changes nothing today: reentry_hold blocks re-entry for 15 bars after the
    # blow-off exit, and blow-off runs are shorter than that, so the frozen
    # reference is reproduced bit for bit. It is not inert by construction, only by
    # coincidence of a parameter that later steps are about to touch — with the
    # pause removed, 12 of 32 entries land on a blow-off bar. Guarded by
    # `test_no_entry_while_an_exit_rule_is_firing`, which removes the pause so the
    # test can actually fail.
    # ENTRY GATE CHANGED 2026-08-10. `above_tl` used to sit here; the gate is now
    # `donchian_ok`. The trackline has NOT gone away — it still drives the exit
    # (`below_tl`), the slope condition and the blow-off distance — so `above_tl`
    # stays computed for the display state and the dashboard. It simply no longer
    # decides entry. See config.py for the evidence and for the limits on it.
    df["bull_condition"] = (
        df["donchian_ok"]
        & df["track_rising_window"]
        & df["regime_ok"]
        & df["btc_filter_ok"]
        & ~df["blowoff"]
    ).fillna(False)

    # --- Convenience for dashboard ---
    df["green_dot"] = df["bull_condition"]
    df["red_dot"] = df["below_tl"]
    return df


def run_state_machine(df: pd.DataFrame, cfg: LeanConfig) -> pd.DataFrame:
    """Forward pass — replicates the Lean state machine.

    Differences from the Full state machine:
      - Only one signal state (BULL/BEAR), no separate raw/display logic
      - bars_since_signal resets on BOTH BULL and BEAR transitions
      - bullHoldCount resets to 0 (not 1)
      - No weekend filter
      - displayState evaluated each bar from instantaneous conditions
    """
    n = len(df)
    signal_state = np.full(n, S_BEAR, dtype=np.int8)
    display_state = np.full(n, S_BEAR, dtype=np.int8)
    bars_since_signal = np.zeros(n, dtype=np.int32)
    below_count = np.zeros(n, dtype=np.int32)
    bull_hold = np.zeros(n, dtype=np.int32)
    signal_changed = np.zeros(n, dtype=bool)
    target_alloc = np.zeros(n, dtype=np.float32)

    cur_sig = S_BEAR
    cur_disp = S_BEAR
    prev_sig = S_BEAR
    bars_since_sig = 999
    below_c = 0
    bull_hold_c = 0

    below_arr = df["below_tl"].fillna(False).to_numpy()
    above_arr = df["above_tl"].fillna(False).to_numpy()
    bull_arr = df["bull_condition"].fillna(False).to_numpy()
    blowoff_arr = df["blowoff"].fillna(False).to_numpy()
    annual_vol_arr = df["annual_vol"].fillna(0.0).to_numpy()

    for i in range(n):
        bars_since_sig += 1

        # --- Counters (run every bar) ---
        if below_arr[i]:
            below_c += 1
        else:
            below_c = 0
        if bull_arr[i]:
            bull_hold_c += 1
        else:
            bull_hold_c = 0

        # --- Transitions ---
        if cur_sig == S_BULL:
            # BEAR exits — instant, but trend_break needs grace bars
            if below_arr[i] and below_c >= cfg.exit_grace_bars:
                cur_sig = S_BEAR
                bars_since_sig = 0
            elif blowoff_arr[i]:
                cur_sig = S_BEAR
                bars_since_sig = 0
        elif cur_sig == S_BEAR:
            if (bull_arr[i]
                    and bull_hold_c >= cfg.confirm_bars
                    and bars_since_sig >= cfg.reentry_hold):
                cur_sig = S_BULL
                bars_since_sig = 0

        # --- Display state (no confirm bars on BULL/NEUTRAL transitions) ---
        if below_arr[i] and below_c >= cfg.exit_grace_bars:
            cur_disp = S_BEAR
        elif above_arr[i] and bull_arr[i]:
            cur_disp = S_BULL
        elif above_arr[i] and not bull_arr[i]:
            cur_disp = S_NEUTRAL
        # else: hold

        # --- Allocation (BINARY 0 / 100) ---
        # Deliberate deviation from Pine: Pine's targetAlloc is the
        # vol-scaled `100 * volScale` value (e.g. 50 % when vol = 2× target).
        # We treat the signal as the source of truth — fully in or fully
        # out. When switched on, `use_vol_sizing` / `target_vol_pct` size
        # the position, but in `position()` / `_sleeve_path`, not here:
        # target_alloc stays the binary signal, the held share is sized there.
        target_alloc[i] = 100.0 if cur_sig == S_BULL else 0.0

        signal_changed[i] = (cur_sig != prev_sig)
        prev_sig = cur_sig

        signal_state[i] = cur_sig
        display_state[i] = cur_disp
        bars_since_signal[i] = bars_since_sig
        below_count[i] = below_c
        bull_hold[i] = bull_hold_c

    df = df.copy()
    df["signal_state"] = signal_state
    df["display_state"] = display_state
    df["bars_since_signal"] = bars_since_signal
    df["below_count"] = below_count
    df["bull_hold"] = bull_hold
    df["signal_changed"] = signal_changed
    df["target_alloc"] = target_alloc
    return df


def _state_label(code: int, display: bool = False) -> str:
    if code == S_BULL:
        return "BULL"
    if code == S_NEUTRAL:
        return "HEDGED" if display else "NEUTRAL"
    return "BEAR"


def build_summary(df: pd.DataFrame) -> dict:
    """Latest-bar status — mirrors Pine table layout."""
    last = df.iloc[-1]
    bear = bool(last["bear_regime"])
    above_long = bool(last["above_ma_long"])
    if bear:
        ma_status = "BEAR (blocked)"
    elif above_long:
        ma_status = "ABOVE"
    else:
        ma_status = "BELOW"
    return {
        "time": last.name,
        "close": float(last["close"]),
        "signal": _state_label(int(last["signal_state"])),
        "regime": _state_label(int(last["display_state"]), display=True),
        "ma_long_status": ma_status,
        "bear_regime": bear,
        "above_ma_med": bool(last["above_ma_med"]),
        "trackline": float(last["trackline"]),
        "track_rising_window": bool(last["track_rising_window"]),
        "dist_pct": float(last["dist_pct"]),
        "annual_vol": float(last["annual_vol"]),
        "target_alloc": float(last["target_alloc"]),
        "blowoff": bool(last["blowoff"]),
        "btc_bull": bool(last["btc_bull"]),
        "rsi": float(last["rsi"]) if pd.notna(last["rsi"]) else float("nan"),
    }


def run_strategy(daily: pd.DataFrame,
                 btc_daily: Optional[pd.DataFrame] = None,
                 config: LeanConfig = DEFAULT_CONFIG) -> StrategyResult:
    df = compute_features(daily, btc_daily, config)
    df = run_state_machine(df, config)
    if (config.alt_btc_mix or config.alt_btc_hedged) and btc_daily is not None and not btc_daily.empty:
        # BTC's own Lean signal, run on BTC's full history with the same config
        # (but without the BTC filter, which on BTC would be circular), aligned
        # to this coin's bars. The previous bar's value is materialised here,
        # before any trimming, for the same reason trim_warmup materialises
        # prev_signal_state: a shift after slicing loses the first bar.
        bcfg = replace(config, use_btc_filter=False)
        b = run_state_machine(compute_features(btc_daily, None, bcfg), bcfg)["signal_state"]
        b = b.reindex(df.index).ffill()
        df["btc_signal_state"] = b
        df["btc_prev_signal_state"] = b.shift(1)
        # Lets hedged_mask tell on the FIRST bar of a trimmed frame whether BTC's
        # trend began there or had been running for months.
        df["btc_prev2_signal_state"] = b.shift(2)
    summary = build_summary(df)
    summary["position_next"] = next_position(df, config) * 100.0
    return StrategyResult(df=df, summary=summary)


def next_position(df: pd.DataFrame, config: LeanConfig = DEFAULT_CONFIG) -> float:
    """Share of capital to hold on the NEXT bar, after today's close.

    `target_alloc` is the binary signal. Since the mix and vol targeting it is no
    longer what is held, so a page that shows it as the allocation would say
    100 % while the instruction is, say, 52 %. This walks the same sleeve path one
    bar further, with today's signals and today's vol as "yesterday's", so the
    band and the drift are applied exactly as `position()` will apply them.
    """
    from shared.warmup import trim_warmup   # local: keeps the module import light
    try:
        base = trim_warmup(df) if "prev_signal_state" not in df.columns else df
    except ValueError:              # history shorter than the 200-day MA: no position yet
        return float("nan")
    if base.empty:
        return float("nan")
    last = base.iloc[-1]
    nxt = {c: last[c] for c in base.columns}
    nxt["prev_signal_state"] = last["signal_state"]
    if "btc_signal_state" in base.columns:
        nxt["btc_prev_signal_state"] = last["btc_signal_state"]
    if "vol60" in base.columns:
        nxt["vol60_prev"] = last["vol60"]
    nxt["prev_close"] = last["close"]
    ext = pd.concat([base, pd.DataFrame([nxt], index=[base.index[-1] + pd.Timedelta(days=1)])])
    return float(position(ext, config).iloc[-1])


def hedged_mask(df: pd.DataFrame, config: LeanConfig) -> np.ndarray:
    """Bars on which an alt holds the partial "BTC already in trend" position.

    Unlimited (hedged_max_days = 0): every bar where BTC was BULL yesterday and
    the alt was not. Limited: the partial starts on a bar where BTC's BULL begins
    while the alt is not BULL, and holds while the alt is still not BULL, for at
    most `hedged_max_days` bars and while the loss from the close before the
    start, measured at YESTERDAY's close, stays above -hedged_stop_pct %.
    Every decision uses only closes up to yesterday.
    """
    n = len(df)
    if "btc_prev_signal_state" not in df.columns:
        return np.zeros(n, bool)
    prev = df["prev_signal_state"] if "prev_signal_state" in df.columns else df["signal_state"].shift(1)
    own = (prev == S_BULL).to_numpy()
    btc = (df["btc_prev_signal_state"] == S_BULL).to_numpy()
    days = int(getattr(config, "hedged_max_days", 0) or 0)
    if days <= 0:
        return btc & ~own
    if n and "btc_prev2_signal_state" in df.columns:
        btc_before = df["btc_prev2_signal_state"].iloc[0] == S_BULL
    else:
        btc_before = False
    stop = -abs(float(getattr(config, "hedged_stop_pct", 0.0) or 0.0)) / 100.0
    close = df["close"].to_numpy(float)
    pc = df["prev_close"].to_numpy(float) if "prev_close" in df.columns else np.r_[np.nan, close[:-1]]
    out = np.zeros(n, bool)
    i = 0
    while i < n:
        if btc[i] and not own[i] and not (btc[i - 1] if i else btc_before):
            p0 = close[i - 1] if i > 0 else pc[0]
            j = i
            while j < n and j - i < days and not own[j] and (
                    j == i or stop >= 0 or not np.isfinite(p0) or close[j - 1] / p0 - 1 > stop):
                out[j] = True
                j += 1
            i = max(j, i + 1)
        else:
            i += 1
    return out


def _levels(df: pd.DataFrame, config: LeanConfig) -> np.ndarray:
    """Target level per bar before vol scaling: 1, a blend, or the floor.

    Own signal only, unless `alt_btc_mix` is on and the frame carries BTC's
    signal (run_strategy adds it when the caller passes `btc_daily`). Then the
    level is the average of the two signals, with the floor as the zero.
    """
    if "prev_signal_state" in df.columns:
        prev = df["prev_signal_state"]
    else:
        prev = df["signal_state"].shift(1)
    own = (prev == S_BULL).to_numpy()
    floor = float(config.bear_alloc_pct) / 100.0
    if config.alt_btc_hedged and "btc_prev_signal_state" in df.columns:
        part = hedged_mask(df, config)
        return np.where(own, 1.0, np.where(part, float(config.hedged_pct) / 100.0, floor))
    if config.alt_btc_mix and "btc_prev_signal_state" in df.columns:
        btc = (df["btc_prev_signal_state"] == S_BULL).to_numpy()
        return np.where(own & btc, 1.0, np.where(own | btc, 0.5 + floor / 2.0, floor))
    return np.where(own, 1.0, floor)


def _sleeve_path(df: pd.DataFrame, config: LeanConfig):
    """Walk the sleeve bar by bar and return (held, traded).

    The holding is NOT rebalanced while the level stands, so its share moves
    with the price: the floor grows when the asset rises and shrinks when it
    falls. On BTC it has ranged from 1.6 % to 6.9 % while flat.

    A trade happens when the level changes (a signal switch, or for an alt one
    of its two signals) and, with vol targeting on, when the vol-scaled target
    has drifted more than `vol_band_pct` points from the held share. `traded` is
    therefore not the change in `held`: drift is not a trade and is not charged.

    With `use_vol_sizing` and `alt_btc_mix` both off this is exactly the old
    binary walk (floor or full), which the tests pin.
    """
    level = _levels(df, config)
    floor = float(config.bear_alloc_pct) / 100.0
    # The same returns the P&L is computed from, including on the first bar.
    # `pct_change` alone gives that bar a NaN, because on a trimmed frame its
    # predecessor was sliced off, and filling it with zero means the sleeve does
    # not grow on a day the portfolio is nevertheless credited for. One quantity,
    # two series: it read as a 0.03 % gap against a hand recomputation, with
    # MaxDD matching to the last decimal, which is the signature of a boundary
    # bar rather than a modelling difference. `trim_warmup` materialises
    # `prev_close` so that bar keeps the price it actually moved from.
    r = df["close"].pct_change()
    if "prev_close" in df.columns and pd.notna(df["prev_close"].iloc[0]):
        r.iloc[0] = df["close"].iloc[0] / df["prev_close"].iloc[0] - 1.0
    ret = r.fillna(0.0).to_numpy(float)

    if config.use_vol_sizing and "vol60_prev" in df.columns:
        # Yesterday's vol: the decision is taken at yesterday's close. Bars
        # without 60 days of history are not scaled.
        vol = df["vol60_prev"].to_numpy(float)
        ok = np.isfinite(vol) & (vol > 0)
        scale = np.ones(len(vol))
        scale[ok] = np.minimum(1.0, config.target_vol_pct / vol[ok])
        target = np.where(level > floor + 1e-12, level * scale, level)
        band = float(config.vol_band_pct) / 100.0
        use_band = True
    else:
        target = level
        band = 0.0
        use_band = False

    n = len(level)
    held = np.empty(n)
    traded = np.zeros(n)
    v_asset = target[0]
    v_cash = 1.0 - target[0]
    lev = level[0]
    min_gap = int(getattr(config, "vol_min_days", 0) or 0)
    last = -10**9
    for i in range(n):
        total = v_asset + v_cash
        cur = v_asset / total
        vol_trade = use_band and abs(target[i] - cur) > band and (i - last) >= min_gap
        if level[i] != lev or vol_trade:
            traded[i] = abs(target[i] - cur)
            v_asset, v_cash = target[i] * total, (1.0 - target[i]) * total
            lev = level[i]
            last = i
        total = v_asset + v_cash
        held[i] = v_asset / total
        v_asset *= (1.0 + ret[i])       # only the asset sleeve moves
    return held, traded


def position(df: pd.DataFrame, config: LeanConfig = DEFAULT_CONFIG) -> pd.Series:
    """Fraction of capital actually held in the asset, one number per bar.

    Position is YESTERDAY's signal. The strategy decides at a close and the
    earliest that decision can be held is the next bar, so `prev_signal_state`
    is the right column. Reading `signal_state` claims the move into the very
    close that produced the signal.

    With a floor above zero the series drifts rather than sitting at a constant,
    because the leftover holding is never rebalanced. See config.py for what the
    floor costs and why it is there.
    """
    return pd.Series(_sleeve_path(df, config)[0], index=df.index)


def traded_fraction(df: pd.DataFrame,
                    config: LeanConfig = DEFAULT_CONFIG) -> pd.Series:
    """Fraction of capital bought or sold on each bar.

    Pass this to `net_returns`. Using `turnover(position(...))` instead would
    bill every day of drift as a trade, which at a 5 % floor is a charge on
    something nobody does.
    """
    return pd.Series(_sleeve_path(df, config)[1], index=df.index)


