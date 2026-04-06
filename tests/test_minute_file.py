"""Tests for MinuteFileReader."""

from datetime import date

import pytest

from src.tdx_local_pro.reader.minute_file import MinuteFileReader


class TestMinuteFileReader:
    def test_create_reader(self, tdx_path):
        reader = MinuteFileReader(tdx_path)
        assert reader.tdx_path.exists()

    def test_read_sh600000(self, tdx_path):
        """Test reading minute data for a known stock."""
        reader = MinuteFileReader(tdx_path)
        bars = reader.read("sh600000", "1min")

        assert len(bars) > 0
        # Check first bar
        assert bars[0].code == "sh600000"
        assert bars[0].period == "1min"

    def test_read_range(self, tdx_path):
        """Test reading with date range."""
        reader = MinuteFileReader(tdx_path)
        bars = reader.read_range(
            "sh600000",
            start=date(2026, 1, 1),
            end=date(2026, 12, 31),
            period="1min"
        )

        # May have no data in that range, but shouldn't error
        assert isinstance(bars, list)

    def test_read_different_periods(self, tdx_path):
        """Test reading different period data."""
        reader = MinuteFileReader(tdx_path)

        # Just check they don't error
        for period in ["1min", "5min", "15min", "30min", "60min"]:
            bars = reader.read("sh600000", period)
            assert isinstance(bars, list)

    def test_read_nonexistent_code(self, tdx_path):
        """Test reading a code that doesn't exist."""
        reader = MinuteFileReader(tdx_path)
        # Use a code that definitely doesn't exist
        bars = reader.read("sh000000", "1min")
        assert len(bars) == 0

    def test_price_values_reasonable(self, tdx_path):
        """Test that price values are reasonable."""
        reader = MinuteFileReader(tdx_path)
        bars = reader.read("sh600000", "1min")

        if len(bars) > 0:
            for bar in bars[:10]:  # Check first 10 bars
                # Prices should be between 0.01 and 10000
                assert 0.01 <= bar.open <= 10000
                assert 0.01 <= bar.close <= 10000
                assert 0.01 <= bar.high <= 10000
                assert 0.01 <= bar.low <= 10000

    def test_high_always_gte_others(self, tdx_path):
        """Test that high price is always >= open, close, low."""
        reader = MinuteFileReader(tdx_path)
        bars = reader.read("sh600000", "1min")

        if len(bars) > 0:
            for bar in bars[:100]:
                assert bar.high >= bar.open
                assert bar.high >= bar.close
                assert bar.high >= bar.low

    def test_low_always_lte_others(self, tdx_path):
        """Test that low price is always <= open, close, high."""
        reader = MinuteFileReader(tdx_path)
        bars = reader.read("sh600000", "1min")

        if len(bars) > 0:
            for bar in bars[:100]:
                assert bar.low <= bar.open
                assert bar.low <= bar.close
                assert bar.low <= bar.high
