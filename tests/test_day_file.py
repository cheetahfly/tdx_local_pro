"""Tests for DayFileReader."""

from datetime import date

import pytest

from src.tdx_local_pro.reader.day_file import DayFileReader


class TestDayFileReader:
    def test_create_reader(self, tdx_path):
        reader = DayFileReader(tdx_path)
        assert reader.tdx_path.exists()

    def test_read_sh600000(self, tdx_path):
        """Test reading a known stock file."""
        reader = DayFileReader(tdx_path)
        bars = reader.read("sh600000")

        assert len(bars) > 0
        # Check first bar
        assert bars[0].code == "sh600000"
        assert bars[0].date == date(1999, 11, 10)  # First trading day

    def test_read_range(self, tdx_path):
        """Test reading with date range."""
        reader = DayFileReader(tdx_path)
        bars = reader.read_range(
            "sh600000",
            start=date(2024, 1, 1),
            end=date(2024, 12, 31)
        )

        assert len(bars) > 0
        for bar in bars:
            assert date(2024, 1, 1) <= bar.date <= date(2024, 12, 31)

    def test_read_nonexistent_code(self, tdx_path):
        """Test reading a code that doesn't exist."""
        reader = DayFileReader(tdx_path)
        # Use a code that definitely doesn't exist
        bars = reader.read("sh000000")
        assert len(bars) == 0

    def test_get_latest_date(self, tdx_path):
        """Test getting the latest date for a stock."""
        reader = DayFileReader(tdx_path)
        latest = reader.get_latest_date("sh600000")
        assert latest is not None
        assert latest >= date(2020, 1, 1)

    def test_get_earliest_date(self, tdx_path):
        """Test getting the earliest date for a stock."""
        reader = DayFileReader(tdx_path)
        earliest = reader.get_earliest_date("sh600000")
        assert earliest is not None
        assert earliest == date(1999, 11, 10)

    def test_prev_close_calculation(self, tdx_path):
        """Test that prev_close is correctly calculated."""
        reader = DayFileReader(tdx_path)
        bars = reader.read_range(
            "sh600000",
            start=date(2024, 1, 1),
            end=date(2024, 1, 10)
        )

        assert len(bars) > 1
        for i in range(1, len(bars)):
            assert bars[i].prev_close == bars[i - 1].close

    def test_invalid_tdx_path(self):
        """Test that invalid path raises error."""
        with pytest.raises(Exception):  # FileNotFoundError
            reader = DayFileReader("F:/nonexistent/path")
