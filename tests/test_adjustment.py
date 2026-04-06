"""Tests for adjustment calculations."""

from datetime import date

import pytest

from src.tdx_local_pro.reader.adjustment import AdjustmentCalculator, adjust_daily_bars
from src.tdx_local_pro.reader.models import DayBar, XdxrInfo, AdjustmentType


class TestAdjustmentCalculator:
    def test_create_calculator(self, sample_xdxr_list):
        calc = AdjustmentCalculator(sample_xdxr_list)
        assert len(calc.xdxr_list) == 1

    def test_get_adjustment_factor_no_xdxr(self):
        calc = AdjustmentCalculator([])
        factor = calc.get_adjustment_factor(date(2024, 1, 5), AdjustmentType.FORWARD)
        assert factor == 1.0

    def test_get_adjustment_factor_before_xdxr(self, sample_xdxr_list):
        calc = AdjustmentCalculator(sample_xdxr_list)
        # Date before any XDXR event
        # For FORWARD: returns latest_factor / 1.0 = 1.5
        factor = calc.get_adjustment_factor(date(2024, 1, 1), AdjustmentType.FORWARD)
        assert factor == 1.5
        # For BACKWARD: returns 1.0
        factor = calc.get_adjustment_factor(date(2024, 1, 1), AdjustmentType.BACKWARD)
        assert factor == 1.0

    def test_get_adjustment_factor_after_xdxr_forward(self, sample_xdxr_list):
        calc = AdjustmentCalculator(sample_xdxr_list)
        # Date after XDXR event (2024-01-06)
        # For FORWARD: returns latest_factor / current_factor = 1.5 / 1.5 = 1.0
        factor = calc.get_adjustment_factor(date(2024, 1, 10), AdjustmentType.FORWARD)
        assert factor == 1.0

    def test_get_adjustment_factor_after_xdxr_backward(self, sample_xdxr_list):
        calc = AdjustmentCalculator(sample_xdxr_list)
        # Date after XDXR event (2024-01-06)
        # For BACKWARD: returns current_factor / base_factor = 1.5 / 1.5 = 1.0
        factor = calc.get_adjustment_factor(date(2024, 1, 10), AdjustmentType.BACKWARD)
        assert factor == 1.0

    def test_get_adjustment_factor_multiple_xdxr(self):
        xdxr_list = [
            XdxrInfo(
                code="sh600000",
                market=1,
                date=date(2024, 1, 6),
                分红总额=0.1,
                配股价格=0.0,
                配股比例=0.0,
                送转股数=0.0,
                流通股份变动比例=1.0,
                复权因子=1.5,
            ),
            XdxrInfo(
                code="sh600000",
                market=1,
                date=date(2024, 1, 10),
                分红总额=0.2,
                配股价格=0.0,
                配股比例=0.0,
                送转股数=0.0,
                流通股份变动比例=1.0,
                复权因子=2.0,
            ),
        ]
        calc = AdjustmentCalculator(xdxr_list)

        # Date after both XDXR events
        # For FORWARD: latest_factor / current_factor = 2.0 / 2.0 = 1.0
        factor = calc.get_adjustment_factor(date(2024, 1, 15), AdjustmentType.FORWARD)
        assert factor == 1.0


class TestAdjustDailyBars:
    def test_adjust_daily_bars_no_xdxr(self, sample_day_bars):
        adjusted = adjust_daily_bars(sample_day_bars, [], AdjustmentType.NONE)
        assert len(adjusted) == len(sample_day_bars)
        # Should be unchanged
        for orig, adj in zip(sample_day_bars, adjusted):
            assert adj.open == orig.open
            assert adj.close == orig.close

    def test_adjust_daily_bars_forward(self, sample_day_bars, sample_xdxr_list):
        adjusted = adjust_daily_bars(sample_day_bars, sample_xdxr_list, AdjustmentType.FORWARD)
        assert len(adjusted) == len(sample_day_bars)

        # Bars after XDXR date (2024-01-06) should be adjusted
        for bar in adjusted:
            if bar.date >= date(2024, 1, 6):
                # Should have adjustment type set
                assert bar.adjustment_type == AdjustmentType.FORWARD

    def test_adjust_daily_bars_backward(self, sample_day_bars, sample_xdxr_list):
        adjusted = adjust_daily_bars(sample_day_bars, sample_xdxr_list, AdjustmentType.BACKWARD)
        assert len(adjusted) == len(sample_day_bars)

        for bar in adjusted:
            assert bar.adjustment_type == AdjustmentType.BACKWARD

    def test_adjust_daily_bars_preserves_prev_close(self, sample_day_bars, sample_xdxr_list):
        """Test that prev_close is preserved after adjustment."""
        adjusted = adjust_daily_bars(sample_day_bars, sample_xdxr_list, AdjustmentType.FORWARD)

        for i, bar in enumerate(adjusted):
            if i > 0:
                # prev_close should match previous bar's close
                assert bar.prev_close == adjusted[i - 1].close
