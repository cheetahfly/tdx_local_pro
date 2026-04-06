"""Tests for DayBar and MinuteBar models."""

from datetime import date

import pytest

from src.tdx_local_pro.reader.models import DayBar, MinuteBar, XdxrInfo, AdjustmentType


class TestDayBar:
    def test_create_day_bar(self):
        bar = DayBar(
            code="sh600000",
            date=date(2024, 1, 2),
            open=10.0,
            high=10.5,
            low=9.8,
            close=10.2,
            volume=1000000,
            amount=10100000,
            prev_close=10.0,
        )

        assert bar.code == "sh600000"
        assert bar.date == date(2024, 1, 2)
        assert bar.open == 10.0
        assert bar.high == 10.5
        assert bar.low == 9.8
        assert bar.close == 10.2
        assert bar.volume == 1000000
        assert bar.amount == 10100000
        assert bar.prev_close == 10.0
        assert bar.adjustment_type == AdjustmentType.NONE

    def test_day_bar_to_dict(self, sample_day_bars):
        bar = sample_day_bars[0]
        d = bar.to_dict()

        # DayBar.to_dict() doesn't include code, check other fields
        assert d["date"] == "2024-01-02"
        assert d["open"] == 10.0
        assert d["high"] == 10.5
        assert d["low"] == 9.8
        assert d["close"] == 10.2

    def test_day_bar_with_adjustment_type(self):
        bar = DayBar(
            code="sh600000",
            date=date(2024, 1, 2),
            open=10.0,
            high=10.5,
            low=9.8,
            close=10.2,
            volume=1000000,
            amount=10100000,
            prev_close=10.0,
            adjustment_type=AdjustmentType.FORWARD,
        )

        assert bar.adjustment_type == AdjustmentType.FORWARD


class TestMinuteBar:
    def test_create_minute_bar(self):
        bar = MinuteBar(
            code="sh600000",
            date=date(2024, 1, 2),
            time="09:30",
            period="1min",
            open=10.0,
            high=10.5,
            low=9.8,
            close=10.2,
            volume=10000,
            amount=101000,
        )

        assert bar.code == "sh600000"
        assert bar.date == date(2024, 1, 2)
        assert bar.time == "09:30"
        assert bar.period == "1min"
        assert bar.open == 10.0
        assert bar.close == 10.2

    def test_minute_bar_to_dict(self):
        bar = MinuteBar(
            code="sh600000",
            date=date(2024, 1, 2),
            time="09:30",
            period="1min",
            open=10.0,
            high=10.5,
            low=9.8,
            close=10.2,
            volume=10000,
            amount=101000,
        )

        d = bar.to_dict()
        # MinuteBar.to_dict() doesn't include code, check other fields
        assert d["date"] == "2024-01-02"
        assert d["time"] == "09:30"


class TestXdxrInfo:
    def test_create_xdxr_info(self):
        xdxr = XdxrInfo(
            code="sh600000",
            market=1,
            date=date(2024, 1, 6),
            分红总额=0.1,
            配股价格=0.0,
            配股比例=0.0,
            送转股数=0.0,
            流通股份变动比例=1.0,
            复权因子=1.5,
        )

        assert xdxr.code == "sh600000"
        assert xdxr.market == 1
        assert xdxr.date == date(2024, 1, 6)
        assert xdxr.分红总额 == 0.1
        assert xdxr.复权因子 == 1.5

    def test_xdxr_to_dict(self, sample_xdxr_list):
        xdxr = sample_xdxr_list[0]
        d = xdxr.to_dict()

        assert d["code"] == "sh600000"
        assert d["market"] == 1
        assert d["date"] == "2024-01-06"

    def test_xdxr_from_pytdx(self):
        xdxr_dict = {
            "code": "600000",
            "year": 20240106,
            "fh": 0.15,
            "pg": 0.0,
            "peigu": 0.1,
            "songzhuangu": 0.5,
            "suofuliu": 1.5,
            "zongfund": 2.5,
            "gongjijin": 1.0,
            "weipai": 0.5,
            "mg净资产": 10.0,
        }

        xdxr = XdxrInfo.from_pytdx("600000", 1, xdxr_dict)

        # Note: from_pytdx returns "600000" not "sh600000"
        assert xdxr.code == "600000"
        assert xdxr.market == 1
        assert xdxr.date == date(2024, 1, 6)
        assert xdxr.分红总额 == 0.15
        assert xdxr.配股比例 == 0.1
