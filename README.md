# 冰火岛美股期权策略宝

**US Options Strategy Assistant**

一个本地优先的美股期权策略助手。P0 版本先验证 AAPL 逻辑，并预留美股市值前 20 股票和 11 支主流指数/行业 ETF 白名单。

A local-first US options strategy assistant. The P0 version validates the AAPL workflow first, with a watchlist for top US stocks and major ETFs.

> 本项目用于研究和教育，不构成投资建议。不连接券商交易 API，不自动下单。
>
> This project is for research and education only. It is not financial advice. It does not connect to brokerage trading APIs or place orders.

## P0 范围 / P0 Scope

- 本地 FastAPI + 浏览器前端
- 黑金金融风 UI
- 股票代码输入，当前限制白名单标的
- AAPL 优先验证
- 股票现价与期权链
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
SPY, QQQ, IWM, DIA, TLT, GLD, XLF, XLE, XLK, SMH, IBIT
```

## 安装 / Install

```powershell
git clone https://github.com/wepoets1107/us-options-strategy-assistant.git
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

也可以手动复制配置文件：

You can also create the local config manually:

```powershell
copy .env.example .env
```

然后填写：

Then fill in:

```text
LLM_BASE_URL=https://api.example.com/v1
LLM_API_KEY=your_api_key_here
LLM_MODEL=your_model_name
```

说明：

Notes:

- 支持 OpenAI-compatible API
- 未配置模型时，快捷观点仍可使用
- 复杂需求需要先配置模型
- API Key 只保存在本地 `.env`
- 不要提交 `.env`

English:

- Any OpenAI-compatible API can be used
- Quick views still work without an LLM
- Complex prompts require an LLM
- API keys stay in local `.env`
- Do not commit `.env`

## 安全边界 / Safety Boundary

- 不连接券商交易 API
- 不自动下单
- 不保存券商账户权限
- API Key 仅用于用户自己的大模型服务
- 默认只监听 `127.0.0.1:8020`

English:

- No brokerage trading API
- No automatic order placement
- No brokerage account permissions
- API keys are only for the user's own LLM provider
- The server listens on `127.0.0.1:8020` by default

## License

MIT License.
