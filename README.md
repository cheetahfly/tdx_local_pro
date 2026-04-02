# tdx_local_pro

通达信本地数据提取工具 - 支持 A股日线/分钟数据读取及全产品网络行情。

## 功能特性

- **本地文件读取**: 直接读取通达信本地的 `.day` 日线文件和 `.lc*` 分钟数据文件
- **网络行情获取**: 支持 A股、期货、期权、港股等全产品的实时行情
- **SQLite 存储**: 将数据持久化到本地 SQLite 数据库
- **RESTful API**: 提供 FastAPI 接口，方便第三方调用
- **CLI 工具**: 命令行工具方便数据查询和导入

## 支持的数据类型

| 数据类型 | 本地文件 | 网络接口 |
|----------|----------|----------|
| A股日线 | ✅ `.day` | ✅ |
| A股分钟 | ✅ `.lc*` | ✅ |
| 期货/期权 | ❌ | ✅ |
| 港股 | ❌ | ✅ |

## 安装

### 依赖要求

- Python 3.10+
- 通达信软件 (已安装并下载数据)

### 安装步骤

```bash
cd F:\ai_fin_proj\tdx_local_pro

pip install -r requirements.txt
```

## 配置

复制 `config.example.ini` 为 `config.ini`，修改通达信路径：

```ini
[tdx]
path = F:\goldsun

[database]
path = ./tdx_local_pro.db

[api]
host = 0.0.0.0
port = 8000
```

## 使用方法

### 命令行工具

```bash
# 初始化数据库
tdx_local_pro init --tdx-path F:\goldsun --db ./tdx_local_pro.db

# 列出本地可用的证券代码
tdx_local_pro list-codes --market sh

# 查询日K线数据
tdx_local_pro query sh600000 --start 2024-01-01 --end 2024-12-31

# 查询分钟数据
tdx_local_pro minute sh600000 --period 1min

# 获取实时行情
tdx_local_pro quote sh600000

# 启动 API 服务
tdx_local_pro serve --host 0.0.0.0 --port 8000
```

### Python API

```python
from tdx_local_pro.reader.day_file import DayFileReader
from tdx_local_pro.storage.database import Database
from tdx_local_pro.network.client import NetworkClient

# 读取本地日线数据
reader = DayFileReader("F:/goldsun")
bars = reader.read_range("sh600000", start=date(2024, 1, 1), end=date(2024, 12, 31))

# 保存到数据库
db = Database("./tdx_local_pro.db")
db.save_daily_bars("sh600000", bars)

# 获取实时行情
network = NetworkClient()
quote = network.get_quote("sh600000")
```

### FastAPI 服务

```bash
tdx_local_pro serve --port 8000
```

访问 `http://localhost:8000/docs` 查看 API 文档。

#### API 端点

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/v1/health` | 健康检查 |
| GET | `/api/v1/securities` | 证券列表 |
| GET | `/api/v1/securities/{code}` | 证券信息 |
| GET | `/api/v1/securities/{code}/daily` | 日K线数据 |
| GET | `/api/v1/securities/{code}/minute` | 分钟K线数据 |
| GET | `/api/v1/securities/{code}/quote` | 实时行情 |
| GET | `/api/v1/securities/local/codes` | 本地可用代码 |
| POST | `/api/v1/sync/import` | 从本地文件导入 |

## 项目结构

```
tdx_local_pro/
├── src/tdx_local_pro/
│   ├── core/           # 核心模块
│   │   ├── config.py   # 配置管理
│   │   ├── constants.py
│   │   └── exceptions.py
│   ├── reader/         # 本地文件读取
│   │   ├── day_file.py
│   │   ├── minute_file.py
│   │   └── models.py
│   ├── network/        # 网络数据获取
│   │   └── client.py
│   ├── storage/        # 数据存储
│   │   └── database.py
│   ├── api/            # FastAPI 接口
│   │   ├── router.py
│   │   └── schemas.py
│   └── cli.py          # 命令行工具
├── config.example.ini
├── requirements.txt
├── pyproject.toml
└── README.md
```

## 通达信数据路径

本地数据存储在通达信安装目录的 `T0002/vipdoc` 下：

```
{tdx_path}/T0002/vipdoc/
├── sh/
│   ├── lday/    # 上海日线数据 (sh*.day)
│   └── lmin/    # 上海分钟数据 (sh*.lc*)
└── sz/
    ├── lday/    # 深圳日线数据 (sz*.day)
    └── lmin/    # 深圳分钟数据 (sz*.lc*)
```

## .day 文件格式

每条记录 32 字节，结构如下：

| 字段 | 类型 | 说明 |
|------|------|------|
| 日期 | uint32 | YYYYMMDD 格式 |
| 开盘价 | uint32 | 实际价格 = 值 / 100 |
| 最高价 | uint32 | 实际价格 = 值 / 100 |
| 最低价 | uint32 | 实际价格 = 值 / 100 |
| 收盘价 | uint32 | 实际价格 = 值 / 100 |
| 成交额 | uint32 | 元 |
| 成交量 | uint32 | 股 |
| 前收 | uint32 | 实际价格 = 值 / 100 |

## License

MIT License
