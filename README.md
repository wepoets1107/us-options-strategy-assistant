# 冰火岛美股期权策略宝

**US Options Strategy Assistant**

一个本地优先的美股期权策略助手。P0 版本先用免注册的公开数据源 `yfinance` 验证 AAPL 逻辑，并预留美股市值前 20 股票和 10 支主流指数/行业 ETF 白名单。

A local-first US options strategy assistant. The P0 version uses the no-registration public data source `yfinance` to validate the AAPL workflow, with a watchlist for top US stocks and major ETFs.

> 本项目用于研究和教育，不构成投资建议。不连接券商交易 API，不自动下单。
>
> This project is for research and education only. It is not financial advice. It does not connect to brokerage trading APIs or place orders.

## P0 范围 / P0 Scope

- 本地 FastAPI + 浏览器前端
- 黑金金融风 UI
- 股票代码输入，当前限制白名单标的
- AAPL 优先验证
- yfinance 股票现价与期权链
- BSM 自算 Greeks
- 美股期权 100 股乘数 Payoff
- 快捷观点和复杂需求
- 用户自己的 OpenAI-compatible LLM
- 页面底部模型配置模块

## 白名单 / Watchlist

Stocks:

```text
AAPL, MSFT, NVDA, AMZN, GOOGL,
META, TSLA, AVGO, BRK-B, JPM,
LLY, WMT, V, MA, XOM,
COST, HD, ORCL, NFLX, PG
```

ETFs:

```text
SPY, QQQ, IWM, DIA, TLT, GLD, XLF, XLE, XLK, SMH
```

## 安装 / Install

```powershell
git clone https://github.com/your-name/us-options-strategy-assistant.git
cd us-options-strategy-assistant
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## 启动 / Run

```powershell
.\start.bat
```

或后台启动：

Or run in background:

```powershell
.\start-background.bat
```

打开：

Open:

```text
http://127.0.0.1:8020/
```

停止：

Stop:

```powershell
.\stop.bat
```

## 模型配置 / LLM Configuration

页面底部状态区可直接填写：

Configure in the bottom status panel:

- Base URL
- Model name
- API Key

配置会写入本地 `.env`，并被 `.gitignore` 排除。

The config is saved to local `.env`, which is ignored by git.

## 数据源说明 / Data Source Notes

P0 使用 `yfinance`，优点是免注册、易上手；缺点是公开数据源可能延迟、缺字段或被限流。后续可增加 NASDAQ/freeoptionschain 作为 OI/Volume 增强源。

P0 uses `yfinance`. It is easy and requires no registration, but public data can be delayed, incomplete, or rate-limited. Future versions may add NASDAQ/freeoptionschain as an OI/Volume enhancement source.

## License

MIT License.
