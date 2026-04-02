import sys
sys.path.insert(0, "F:/ai_fin_proj/tdx_local_pro/src")

import csv
from datetime import date
from tdx_local_pro.reader.day_file import DayFileReader

tdx_path = "F:/goldsun"
output_file = "F:/ai_fin_proj/tdx_local_pro/test_stocks.csv"

reader = DayFileReader(tdx_path)

test_codes = {
    "沪市": ["sh600000", "sh600016", "sh600036"],
    "深市": ["sz000001", "sz000002", "sz000858"],
    "北交所": ["bj920000", "bj920001", "bj920002"],
}

with open(output_file, 'w', newline='', encoding='utf-8-sig') as f:
    writer = csv.writer(f)
    writer.writerow(['market', 'code', 'date', 'open', 'high', 'low', 'close', 'volume', 'amount', 'prev_close'])

    for market, codes in test_codes.items():
        for code in codes:
            bars = reader.read_range(code, date(2024, 1, 1), date(2024, 12, 31))
            if bars:
                print(f"{market} {code}: {len(bars)} 条数据")
                for bar in bars:
                    writer.writerow([
                        market,
                        bar.code,
                        bar.date.isoformat(),
                        bar.open,
                        bar.high,
                        bar.low,
                        bar.close,
                        bar.volume,
                        bar.amount,
                        bar.prev_close
                    ])
            else:
                print(f"{market} {code}: 无数据")

print(f"\n数据已导出到: {output_file}")
