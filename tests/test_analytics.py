"""Unit tests for the pure analytical math (seasonal context, calendar spread)."""

import numpy as np
import pandas as pd
import pytest

from mip.analytics import calendar_spread, seasonal_band, seasonal_context


def weekly_series(start: str, weeks: int, values) -> pd.Series:
    idx = pd.date_range(start=start, periods=weeks, freq="7D")
    return pd.Series(list(values), index=idx)


def synthetic_seasonal(years: int = 6, level: float = 1000.0,
                       amplitude: float = 100.0) -> pd.Series:
    """Weekly series with a pure annual cycle: value depends only on week-of-year."""
    idx = pd.date_range(start="2019-01-04", periods=years * 52, freq="7D")
    values = level + amplitude * np.sin(2 * np.pi * idx.dayofyear / 365.25)
    return pd.Series(values, index=idx)


class TestSeasonalContext:
    def test_pure_seasonal_series_has_near_zero_deviation(self):
        series = synthetic_seasonal()
        ctx = seasonal_context(series, years=5)
        assert ctx is not None
        assert ctx["years_used"] == 5
        # The latest value equals the seasonal norm, up to tiny phase error.
        assert abs(ctx["deviation_pct"]) < 1.0

    def test_shock_shows_up_as_deviation_and_range_position(self):
        series = synthetic_seasonal()
        series.iloc[-1] = series.iloc[-1] * 1.20  # 20% above the seasonal norm
        ctx = seasonal_context(series, years=5)
        assert ctx["deviation_pct"] == pytest.approx(20.0, abs=1.5)
        assert ctx["range_position"] > 100  # above the whole seasonal range

    def test_below_norm_is_negative_deviation(self):
        series = synthetic_seasonal()
        series.iloc[-1] = series.iloc[-1] * 0.90
        ctx = seasonal_context(series, years=5)
        assert ctx["deviation_pct"] == pytest.approx(-10.0, abs=1.5)

    def test_insufficient_history_returns_none(self):
        series = synthetic_seasonal(years=2)  # < 3 prior years
        assert seasonal_context(series, years=5) is None
        assert seasonal_context(pd.Series(dtype=float), years=5) is None

    def test_typical_weekly_delta_reflects_seasonal_slope(self):
        # Deterministic ramp repeated every year: +10 per week within the year.
        idx = pd.date_range(start="2019-01-04", periods=6 * 52, freq="7D")
        values = [10.0 * (ts.dayofyear // 7) for ts in idx]
        series = pd.Series(values, index=idx)
        ctx = seasonal_context(series, years=5)
        assert ctx["typical_delta1"] == pytest.approx(10.0, abs=3.0)


class TestSeasonalBand:
    def test_band_brackets_a_pure_seasonal_series(self):
        series = synthetic_seasonal()
        band = seasonal_band(series, years=5)
        assert band is not None
        recent = band.dropna().tail(20)
        current = series[recent.index]
        assert ((current >= recent["smin"] - 1) & (current <= recent["smax"] + 1)).all()

    def test_no_band_without_history(self):
        assert seasonal_band(synthetic_seasonal(years=1)) is None


class TestCalendarSpread:
    def test_backwardation_detected(self):
        idx = pd.date_range("2026-06-01", periods=30, freq="B")
        m1 = pd.Series(np.linspace(80, 85, 30), index=idx)
        m2 = m1 - 1.5  # prompt premium
        result = calendar_spread(m1, m2)
        assert result["structure"] == "backwardation"
        assert result["spread"] == pytest.approx(1.5)

    def test_contango_detected(self):
        idx = pd.date_range("2026-06-01", periods=30, freq="B")
        m1 = pd.Series(np.full(30, 80.0), index=idx)
        m2 = m1 + 2.0
        result = calendar_spread(m1, m2)
        assert result["structure"] == "contango"
        assert result["spread"] == pytest.approx(-2.0)

    def test_trend_widening(self):
        idx = pd.date_range("2026-06-01", periods=30, freq="B")
        m1 = pd.Series(np.full(30, 80.0), index=idx)
        spread_path = np.linspace(0.2, 2.0, 30)  # spread grows over time
        m2 = m1 - spread_path
        result = calendar_spread(m1, m2)
        assert result["structure"] == "backwardation"
        assert result["trend"] == "widening"

    def test_insufficient_overlap_returns_none(self):
        idx1 = pd.date_range("2026-06-01", periods=10, freq="B")
        idx2 = pd.date_range("2026-08-01", periods=10, freq="B")
        m1 = pd.Series(np.full(10, 80.0), index=idx1)
        m2 = pd.Series(np.full(10, 79.0), index=idx2)
        assert calendar_spread(m1, m2) is None
