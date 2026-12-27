"""Position sizing: own signal (default), MIX+V90, and the optional 75 % rule.

The existing floor tests run on calm synthetic prices where 90 % vol targeting
never binds, so they cannot see this logic. These tests build the frame by hand.
"""
from __future__ import annotations

from dataclasses import replace

import numpy as np
import pandas as pd

from diversitas.config import BTC_V_TRENDU_75, LeanConfig
from diversitas.strategy import S_BEAR, S_BULL, position, run_strategy, traded_fraction

OFF = LeanConfig()
CFG = replace(OFF, use_vol_sizing=True, alt_btc_mix=True)      # MIX+V90
R75 = replace(OFF, **BTC_V_TRENDU_75)


def _frame(own, btc=None, vol=None, close=None):
    n = len(own)
    idx = pd.date_range("2024-01-01", periods=n, freq="D", tz="UTC")
    df = pd.DataFrame({"close": close if close is not None else np.full(n, 100.0),
                       "prev_signal_state": own,
                       "signal_state": np.r_[own[1:], own[-1]]}, index=idx)
    if btc is not None:
        df["btc_prev_signal_state"] = btc
    if vol is not None:
        df["vol60_prev"] = vol
    return df


def test_mix_levels():
    B, R = S_BULL, S_BEAR
    df = _frame(np.array([B, B, R, R]), btc=np.array([B, R, B, R]))
    pos = position(df, replace(CFG, use_vol_sizing=False)).to_numpy()
    assert np.allclose(pos, [1.0, 0.525, 0.525, 0.05])


def test_mix_off_without_btc_column():
    df = _frame(np.array([S_BULL, S_BEAR, S_BEAR]))
    assert np.allclose(position(df, replace(CFG, use_vol_sizing=False)).to_numpy(), [1.0, 0.05, 0.05])


def test_vol_scaling_shrinks_only_above_floor_and_never_levers():
    own = np.array([S_BULL, S_BULL, S_BEAR])
    df = _frame(own, vol=np.array([180.0, 45.0, 300.0]))
    pos = position(df, CFG).to_numpy()
    assert np.isclose(pos[0], 0.5)            # 90 / 180
    assert np.isclose(pos[1], 1.0)            # 90 / 45 -> capped at 1, no leverage
    assert np.isclose(pos[2], 0.05)           # floor is not scaled


def test_band_prevents_small_rebalances():
    own = np.full(5, S_BULL)
    df = _frame(own, vol=np.array([150.0, 145.0, 140.0, 132.0, 60.0]))
    trd = traded_fraction(df, CFG).to_numpy()
    pos = position(df, CFG).to_numpy()
    # target 0.600 -> 0.621 / 0.643 / 0.682: inside the 10-point band, no trade.
    assert np.allclose(trd[1:4], 0.0)
    assert np.allclose(pos[:4], 0.6)
    # 0.600 -> 1.0 is 40 points: a trade, to the new target.
    assert np.isclose(trd[4], 0.4) and np.isclose(pos[4], 1.0)


def test_off_is_the_old_binary_walk():
    rng = np.random.default_rng(0)
    own = np.where(rng.random(200) > 0.5, S_BULL, S_BEAR)
    close = 100 * np.cumprod(1 + rng.normal(0, 0.05, 200))
    df = _frame(own, btc=np.where(rng.random(200) > 0.5, S_BULL, S_BEAR),
                vol=np.full(200, 300.0), close=close)
    pos = position(df, OFF).to_numpy()
    lev = np.where(own == S_BULL, 1.0, 0.05)
    switch = np.r_[True, lev[1:] != lev[:-1]]
    assert np.allclose(pos[switch], lev[switch])


def test_run_strategy_adds_btc_signal_only_when_given():
    rng = np.random.default_rng(1)
    n = 400
    idx = pd.date_range("2023-01-01", periods=n, freq="D", tz="UTC")
    c = 100 * np.cumprod(1 + rng.normal(0.001, 0.03, n))
    daily = pd.DataFrame({"open": c, "high": c * 1.01, "low": c * 0.99, "close": c, "volume": 1.0}, index=idx)
    a = run_strategy(daily, config=CFG).df
    assert "btc_prev_signal_state" not in a.columns
    b = run_strategy(daily, btc_daily=daily, config=CFG).df
    assert (b["btc_prev_signal_state"].iloc[1:].to_numpy() == b["btc_signal_state"].shift(1).iloc[1:].to_numpy()).all()
    # BTC passed for itself: the mix of a signal with itself is the signal.
    assert set(np.unique(position(b.iloc[250:], replace(CFG, use_vol_sizing=False)).round(6))) <= {1.0, 0.05} | set(
        np.unique(position(a.iloc[250:], replace(CFG, use_vol_sizing=False)).round(6)))


def test_vol_uses_yesterday_only():
    rng = np.random.default_rng(2)
    n = 300
    idx = pd.date_range("2023-01-01", periods=n, freq="D", tz="UTC")
    c = 100 * np.cumprod(1 + rng.normal(0.002, 0.06, n))
    daily = pd.DataFrame({"open": c, "high": c * 1.01, "low": c * 0.99, "close": c, "volume": 1.0}, index=idx)
    d1 = run_strategy(daily, config=CFG).df
    shocked = daily.copy()
    shocked.iloc[-1, shocked.columns.get_loc("close")] *= 1.8
    d2 = run_strategy(shocked, config=CFG).df
    assert d1["vol60_prev"].iloc[-1] == d2["vol60_prev"].iloc[-1]


def test_next_position_is_tomorrows_position():
    """What the page tells you to hold tonight is what the backtest holds tomorrow."""
    from diversitas.strategy import next_position
    from shared.warmup import trim_warmup
    rng = np.random.default_rng(3)
    n = 600
    idx = pd.date_range("2022-01-01", periods=n, freq="D", tz="UTC")
    c = 100 * np.cumprod(1 + rng.normal(0.001, 0.05, n))
    daily = pd.DataFrame({"open": c, "high": c * 1.02, "low": c * 0.98, "close": c, "volume": 1.0}, index=idx)
    btc_c = 100 * np.cumprod(1 + rng.normal(0.001, 0.04, n))
    btc = pd.DataFrame({"open": btc_c, "high": btc_c * 1.02, "low": btc_c * 0.98, "close": btc_c, "volume": 1.0}, index=idx)
    for k in (450, 500, 550, 599):
        today = run_strategy(daily.iloc[:k], btc_daily=btc.iloc[:k], config=CFG)
        full = trim_warmup(run_strategy(daily.iloc[:k + 1], btc_daily=btc.iloc[:k + 1], config=CFG).df)
        assert np.isclose(today.summary["position_next"] / 100, position(full, CFG).iloc[-1])


def test_hedged_levels_btc_already_in_trend():
    B, R = S_BULL, S_BEAR
    df = _frame(np.array([B, B, R, R]), btc=np.array([B, R, B, R]))
    cfg = replace(OFF, alt_btc_hedged=True)
    pos = position(df, cfg).to_numpy()
    assert np.allclose(pos, [1.0, 1.0, 0.5, 0.05])


def test_hedged_beats_mix_when_both_on():
    B, R = S_BULL, S_BEAR
    df = _frame(np.array([R, B]), btc=np.array([B, R]))
    cfg = replace(OFF, alt_btc_hedged=True, alt_btc_mix=True)
    assert np.allclose(position(df, cfg).to_numpy(), [0.5, 1.0])


def test_vol_min_days_spaces_vol_only_trades():
    B = S_BULL
    own = np.array([B] * 6)
    vol = np.array([50.0, 200.0, 50.0, 200.0, 50.0, 200.0])
    cfg = replace(OFF, use_vol_sizing=True, target_vol_pct=50.0, vol_band_pct=10.0)
    n0 = int((traded_fraction(_frame(own, vol=vol), cfg) > 1e-9).sum())
    n3 = int((traded_fraction(_frame(own, vol=vol), replace(cfg, vol_min_days=3)) > 1e-9).sum())
    assert n0 == 5 and n3 == 2


def _frame_close(own, btc, close):
    df = _frame(np.array(own), btc=np.array(btc), close=np.array(close, float))
    return df


def test_hedged_limited_starts_only_when_btc_turns_bull_and_lasts_max_days():
    from diversitas.strategy import hedged_mask
    B, R = S_BULL, S_BEAR
    df = _frame_close([R] * 6, [R, B, B, B, B, B], [100.0] * 6)
    cfg = replace(OFF, alt_btc_hedged=True, hedged_pct=25.0, hedged_max_days=3, hedged_stop_pct=10.0)
    assert hedged_mask(df, cfg).tolist() == [False, True, True, True, False, False]
    assert np.allclose(position(df, cfg).to_numpy()[1:4], 0.25)


def test_hedged_stop_uses_yesterdays_close():
    from diversitas.strategy import hedged_mask
    B, R = S_BULL, S_BEAR
    # entry on bar 1 (price before = 100); bar 2 closes at 85 (-15 %): bar 2 is still
    # held (decided at bar 1's close), bar 3 is not.
    df = _frame_close([R] * 5, [R, B, B, B, B], [100.0, 100.0, 85.0, 85.0, 85.0])
    cfg = replace(OFF, alt_btc_hedged=True, hedged_pct=50.0, hedged_max_days=40, hedged_stop_pct=10.0)
    assert hedged_mask(df, cfg).tolist() == [False, True, True, False, False]


def test_hedged_unlimited_is_the_old_rule():
    from diversitas.strategy import hedged_mask
    B, R = S_BULL, S_BEAR
    df = _frame_close([R, R, B, R], [B, R, B, B], [100.0] * 4)
    cfg = replace(OFF, alt_btc_hedged=True)
    assert hedged_mask(df, cfg).tolist() == [True, False, False, True]


def test_default_is_own_signal_only():
    assert not (OFF.alt_btc_mix or OFF.use_vol_sizing or OFF.alt_btc_hedged)
    B, R = S_BULL, S_BEAR
    df = _frame(np.array([B, B, R, R]), btc=np.array([B, R, B, R]), vol=np.full(4, 300.0))
    assert np.allclose(position(df, OFF).to_numpy(), [1.0, 1.0, 0.05, 0.05])


def test_rule_75_lasts_40_days_and_ignores_loss_and_btc_exit():
    B, R = S_BULL, S_BEAR
    n = 60
    btc = np.array([R] * 5 + [B] * 10 + [R] * 45)       # BTC leaves after 10 days
    df = _frame(np.full(n, R), btc=btc, vol=np.full(n, 60.0))
    pos = position(df, R75).to_numpy()
    assert np.allclose(pos[5:45], 0.75) and np.isclose(pos[4], 0.05) and np.isclose(pos[45], 0.05)
    fall = _frame(np.full(n, R), btc=btc, vol=np.full(n, 60.0), close=np.r_[np.full(8, 100.0), np.full(52, 50.0)])
    assert position(fall, R75).to_numpy()[44] > 0.05 + 0.5       # no stop on a loss


def test_rule_75_is_scaled_by_vol_and_gives_way_to_own_signal():
    B, R = S_BULL, S_BEAR
    df = _frame(np.array([R, R, R, B, R]), btc=np.array([R, B, B, B, B]), vol=np.full(5, 180.0))
    # 75 % x 90/180; own signal 100 % x 90/180; after the own exit the partial does not restart
    assert np.allclose(position(df, R75).to_numpy(), [0.05, 0.375, 0.375, 0.5, 0.05])


def test_partial_does_not_start_at_the_window_edge_in_the_middle_of_a_btc_trend():
    from diversitas.strategy import hedged_mask
    B, R = S_BULL, S_BEAR
    df = _frame(np.full(4, R), btc=np.full(4, B))
    df["btc_prev2_signal_state"] = B
    assert not hedged_mask(df, R75).any()
    df["btc_prev2_signal_state"] = R
    assert hedged_mask(df, R75).all()
