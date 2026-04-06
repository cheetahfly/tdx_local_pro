from enum import Enum


class Market(str, Enum):
    SH = "SH"
    SZ = "SZ"
    BJ = "BJ"
    CF = "CF"
    SF = "SF"
    DF = "DF"
    ZF = "ZF"
    HK = "HK"


class ProductType(str, Enum):
    STOCK = "STOCK"
    FUTURE = "FUTURE"
    OPTION = "OPTION"
    INDEX = "INDEX"
    ETF = "ETF"
    BOND = "BOND"


MARKET_SH_CODES = ("sh", "SH", "6")
MARKET_SZ_CODES = ("sz", "SZ", "0", "3")
MARKET_BJ_CODES = ("bj", "BJ")

MARKET_PATHS = {
    "sh": "vipdoc/sh/lday",
    "sz": "vipdoc/sz/lday",
    "bj": "vipdoc/bj/lday",
}

MARKET_MINUTE_PATHS = {
    "sh": "vipdoc/sh/minline",
    "sz": "vipdoc/sz/minline",
    "bj": "vipdoc/bj/minline",
}

MARKET_PORT = {
    Market.SH: 7709,
    Market.SZ: 7709,
    Market.CF: 7727,
    Market.SF: 7727,
    Market.DF: 7727,
    Market.ZF: 7727,
    Market.HK: 7727,
}

PRODUCT_TYPE_MAP = {
    "sh60": ProductType.STOCK,
    "sh68": ProductType.STOCK,
    "sz00": ProductType.STOCK,
    "sz30": ProductType.STOCK,
    "sh51": ProductType.ETF,
    "sz15": ProductType.ETF,
    "sh00": ProductType.INDEX,
    "sz39": ProductType.INDEX,
}

# .day 文件格式: date(I) + open(I) + high(I) + low(I) + close(I) + amount(f) + volume(I) + prev_close(I) (均为 4 字节)
# 注意: amount 字段在通达信文件中存储为 float32，这是该文件格式的特点
DAILY_FILE_STRUCT = "IIIIIfII"
DAILY_RECORD_SIZE = 32

# 分钟文件格式: date(H) + time(H) + open(f) + high(f) + low(f) + close(f) + vol(I) + amount(I) + unknown(I)
# date: uint16, 编码: year = num // 2048 + 2004, month = (num % 2048) // 100, day = num % 100
# time: uint16, 编码: 分钟数 (从0开始)
# open/high/low/close: float32
# vol/amount/unknown: uint32
MINUTE_FILE_STRUCT = "<HHffffIII"
MINUTE_RECORD_SIZE = 32

NETWORK_DEFAULT_HOSTS = {
    "hq": [
        ("119.97.201.100", 7709),
        ("124.71.187.122", 7709),
    ],
    "exhq": [
        ("121.14.110.210", 7727),
        ("119.97.201.130", 7727),
    ],
}
