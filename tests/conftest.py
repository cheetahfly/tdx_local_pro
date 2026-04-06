"""Pytest configuration and fixtures for tdx_local_pro tests."""

import sys
import os
from pathlib import Path
from datetime import date
import tempfile

import pytest

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from src.tdx_local_pro.core.config import init_config
from src.tdx_local_pro.reader.models import DayBar, MinuteBar, Quote, Security, XdxrInfo, AdjustmentType, ProductType


@pytest.fixture(scope="session")
def tdx_path():
    """Path to TDX installation for testing."""
    return "F:/goldsun"


@pytest.fixture(scope="session")
def config(tdx_path):
    """Initialize config for tests."""
    config_path = Path(__file__).parent.parent / "config.ini"
    if config_path.exists():
        init_config(str(config_path))
    else:
        init_config()
    return init_config()


@pytest.fixture
def sample_day_bars():
    """Sample daily bars for testing."""
    return [
        DayBar(
            code="sh600000",
            date=date(2024, 1, 2),
            open=10.0,
            high=10.5,
            low=9.8,
            close=10.2,
            volume=1000000,
            amount=10100000,
            prev_close=10.0,
        ),
        DayBar(
            code="sh600000",
            date=date(2024, 1, 3),
            open=10.2,
            high=10.8,
            low=10.1,
            close=10.5,
            volume=1200000,
            amount=12400000,
            prev_close=10.2,
        ),
        DayBar(
            code="sh600000",
            date=date(2024, 1, 4),
            open=10.5,
            high=10.9,
            low=10.4,
            close=10.7,
            volume=1100000,
            amount=11670000,
            prev_close=10.5,
        ),
    ]


@pytest.fixture
def sample_xdxr_list():
    """Sample XDXR (dividend/split) info for testing."""
    return [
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
    ]


@pytest.fixture
def sample_security():
    """Sample security for testing."""
    return Security(
        code="sh600000",
        name="浦发银行",
        market="SH",
        product_type=ProductType.STOCK,
        list_date="1999-11-10",
    )


@pytest.fixture
def temp_db():
    """Create a temporary database for testing."""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name

    yield db_path

    # Cleanup
    if os.path.exists(db_path):
        os.remove(db_path)
