import sys
sys.path.insert(0, "F:/ai_fin_proj/tdx_local_pro/src")

import csv
from datetime import date
from tdx_local_pro.reader.day_file import DayFileReader

tdx_path = "F:/goldsun"
output_file = "F:/ai_fin_proj/tdx_local_pro/test.csv"

reader = DayFileReader(tdx_path)

codes = reader.list_available_codes("sh")[:10]

with open(output_file, 'w', newline='', encoding='utf-8-sig') as f:
    writer = csv.writer(f)
    writer.writerow(['code', 'date', 'open', 'high', 'low', 'close', 'volume', 'amount', 'prev_close'])

    for code in codes:
        bars = reader.read_range(code, date(2024, 1, 1), date(2024, 12, 31))
        for bar in bars:
            writer.writerow([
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

print(f"数据已导出到: {output_file}")
print(f"共导出 {len(codes)} 只股票的数据")
