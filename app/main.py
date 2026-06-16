from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.config import STATIC_DIR, get_settings, normalize_symbol, supported_symbols, write_llm_config
from app.llm.client import chat_json, chat_text
from app.llm.prompts import EXPLANATION_SYSTEM_PROMPT
from app.market_data.yahoo import fetch_market, fetch_spot
from app.strategy.intent import parse_intent
from app.strategy.market_view import build_market_view
from app.strategy.selector import select_strategy


app = FastAPI(title="US Options Strategy Assistant")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


class GenerateRequest(BaseModel):
    text: str = ""
    quick: dict[str, Any] | None = None
    symbol: str = "AAPL"


class LlmConfigRequest(BaseModel):
    base_url: str = ""
    api_key: str = ""
    model: str = ""


def mask_api_key(value: str) -> str:
    if not value:
        return ""
    if len(value) <= 10:
        return value[:2] + "****"
    return f"{value[:3]}****{value[-5:]}"


def llm_status_payload() -> dict[str, Any]:
    settings = get_settings()
    return {
        "configured": settings.llm_enabled,
        "base_url": settings.llm_base_url,
        "model": settings.llm_model,
        "api_key_masked": mask_api_key(settings.llm_api_key),
    }


def fallback_explanation(intent: dict[str, Any], market_view: dict[str, Any], strategy: dict[str, Any]) -> str:
    name = strategy["strategy_name"]
    reasons = "；".join(str(item).rstrip("。") for item in market_view.get("reasons", []) if item) or "市场信号较均衡"
    premium = strategy.get("premium", {})
    payoff = strategy.get("payoff", {})
    net_type = "收取权利金" if premium.get("net_premium_type") == "credit" else "支付权利金"
    be = payoff.get("markers", {}).get("breakevens", [])
    be_text = "、".join(f"${price:,.2f}" for price in be) if be else "暂无明确盈亏平衡点"
    sizing = strategy.get("position_sizing", {}).get("message", "")
    return "\n\n".join(
        [
            f"## 简单结论\n系统选择了 **{name}**。这不是激进猜方向，而是先把最大亏损、盈亏平衡点和合约乘数说清楚。",
            f"## 市场依据\n{reasons}。",
            f"## 策略解释\n这组策略现在大致是{net_type}。美股期权通常 1 张对应 100 股，所以权利金和 Payoff 都按 100 股乘数估算。{sizing}",
            f"## 盈亏位置\n图上估算最大亏损约 ${abs(float(payoff.get('estimated_min_pnl_usd') or 0)):,.0f}，最大收益约 ${float(payoff.get('estimated_max_pnl_usd') or 0):,.0f}，盈亏平衡点大约在 {be_text}。",
        ]
    )


async def explain(settings, intent: dict[str, Any], market_view: dict[str, Any], strategy: dict[str, Any]) -> str:
    payload = {"intent": intent, "market_view": market_view, "strategy": strategy}
    try:
        text = await chat_text(settings, EXPLANATION_SYSTEM_PROMPT, str(payload))
    except Exception:
        text = None
    return text or fallback_explanation(intent, market_view, strategy)


@app.middleware("http")
async def no_store_assets(request, call_next):
    response = await call_next(request)
    if request.url.path == "/" or request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/")
async def index_page() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
async def health() -> JSONResponse:
    return JSONResponse({"ok": True, "service": "US Options Strategy Assistant"})


@app.get("/api/symbols")
async def symbols() -> JSONResponse:
    return JSONResponse({"symbols": supported_symbols(), "default": "AAPL"})


@app.get("/api/llm/config")
async def get_llm_config() -> JSONResponse:
    return JSONResponse(llm_status_payload())


@app.post("/api/llm/test")
async def test_llm_config(request: LlmConfigRequest) -> JSONResponse:
    settings = get_settings()
    base_url = request.base_url.strip().rstrip("/") or settings.llm_base_url
    api_key = request.api_key.strip() or settings.llm_api_key
    model = request.model.strip() or settings.llm_model
    if not (base_url and api_key and model):
        raise HTTPException(status_code=400, detail="请先填写 Base URL、模型名称和 API Key。")
    test_settings = type(settings)(llm_base_url=base_url, llm_api_key=api_key, llm_model=model, llm_enabled=True)
    try:
        payload = await chat_json(test_settings, "Return JSON only: {\"ok\": true}.", "ping")
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"模型连接失败：{exc}") from exc
    return JSONResponse({"ok": bool(payload), "message": "模型连接正常。"})


@app.post("/api/llm/config")
async def save_llm_config(request: LlmConfigRequest) -> JSONResponse:
    current = get_settings()
    base_url = request.base_url.strip().rstrip("/") or current.llm_base_url
    api_key = request.api_key.strip() or current.llm_api_key
    model = request.model.strip() or current.llm_model
    if not (base_url and api_key and model):
        raise HTTPException(status_code=400, detail="请填写完整的 Base URL、模型名称和 API Key。")
    write_llm_config(base_url, api_key, model)
    return JSONResponse({**llm_status_payload(), "message": "模型配置已保存。"})


@app.get("/api/spot")
async def spot(symbol: str = "AAPL") -> JSONResponse:
    try:
        return JSONResponse(await fetch_spot(normalize_symbol(symbol)))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/generate")
async def generate_strategy(request: GenerateRequest) -> JSONResponse:
    settings = get_settings()
    try:
        symbol = normalize_symbol(request.symbol)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    require_llm = request.quick is None
    if require_llm and not settings.llm_enabled:
        raise HTTPException(status_code=400, detail="复杂需求需要先配置大模型；快捷观点仍可直接使用。")
    try:
        market = await fetch_market(symbol)
        intent = await parse_intent(request.text, request.quick, float(market["spot"]), settings, symbol, require_llm=require_llm)
        market_view = build_market_view(market, intent)
        strategy = select_strategy(market, intent, market_view)
        explanation = await explain(settings, intent, market_view, strategy)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return JSONResponse(
        {
            "intent": intent,
            "market_view": market_view,
            "strategy": strategy,
            "explanation": explanation,
            "market_meta": {
                "symbol": symbol,
                "spot": market["spot"],
                "option_count": len(market["options"]),
                "data_source": market["data_source"],
                "updated_at": market["updated_at"],
                "llm_enabled": settings.llm_enabled,
                "supported_symbols": market["supported_symbols"],
            },
        }
    )
