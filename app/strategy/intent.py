from __future__ import annotations

import re
from typing import Any

from app.config import Settings, normalize_symbol
from app.llm.client import chat_json
from app.llm.prompts import INTENT_SYSTEM_PROMPT


def _number_or_none(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _target_price_from_text(text: str) -> float | None:
    text = text.replace(",", "")
    patterns = [
        r"(?:涨到|涨至|升到|升至|上看|看到|达到|到达|目标价(?:是|为|到)?|目标(?:是|为|到)?)\s*(\d+(?:\.\d+)?)",
        r"(?:跌到|跌至|回落到|回落至|下看)\s*(\d+(?:\.\d+)?)",
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return float(match.group(1))
    return None


def _target_move_from_text(text: str) -> float | None:
    text = text.replace(",", "")
    patterns = [
        r"(?:上涨|涨|上行|上冲|突破)\s*(\d+(?:\.\d+)?)\s*(?:美元|美金|刀|u|U|USD|usd)?",
        r"(?:下跌|跌|回落|跌破)\s*(\d+(?:\.\d+)?)\s*(?:美元|美金|刀|u|U|USD|usd)?",
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return float(match.group(1))
    return None


def _capital_from_text(text: str) -> float | None:
    text = text.replace(",", "")
    patterns = [
        r"(?:本金|资金|预算|账户|投入|投|拿出|计划投入)\s*(\d+(?:\.\d+)?)\s*(万)?\s*(?:美元|美金|刀|u|U|USD|usd)?",
        r"(\d+(?:\.\d+)?)\s*(?:美元|美金|刀|u|U|USD|usd)\s*(?:资金|本金|预算)?",
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            number = float(match.group(1))
            return number * 10000 if len(match.groups()) > 1 and match.group(2) else number
    return None


def _position_shares_from_text(text: str) -> float | None:
    text = text.replace(",", "")
    patterns = [
        r"(?:我有|持有|手里有|仓位)\s*(\d+(?:\.\d+)?)\s*(?:股|shares?)",
        r"(\d+(?:\.\d+)?)\s*(?:股|shares?)",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            return float(match.group(1))
    return None


def _position_avg_cost_from_text(text: str) -> float | None:
    text = text.replace(",", "")
    patterns = [
        r"(?:均价|成本价|持仓成本|买入成本|成本)\s*(\d+(?:\.\d+)?)",
        r"(?:均价|成本价|持仓成本|买入成本|成本)\D{0,4}?(\d+(?:\.\d+)?)",
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return float(match.group(1))
    return None


def _target_range_from_text(text: str) -> dict[str, float] | None:
    text = text.replace(",", "")
    patterns = [
        r"(\d+(?:\.\d+)?)\s*(?:到|至|-|~)\s*(\d+(?:\.\d+)?)\s*(?:之间|区间|附近|内)?",
        r"(\d+(?:\.\d+)?)\s*(?:和|与)\s*(\d+(?:\.\d+)?)\s*(?:之间|区间|附近|内)",
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            low, high = sorted([float(match.group(1)), float(match.group(2))])
            if high > low:
                return {"lower": low, "upper": high}
    return None


def parse_intent_rules(text: str, quick: dict[str, Any] | None, spot: float, symbol: str) -> dict[str, Any]:
    lower = text.lower()
    direction = (quick or {}).get("direction") or "unknown"
    target_range = _target_range_from_text(text)
    if direction == "unknown":
        if any(word in text for word in ["看涨", "上涨", "涨", "突破", "牛市"]):
            direction = "bullish"
        elif any(word in text for word in ["看跌", "下跌", "跌", "回落", "熊市", "保险", "对冲"]):
            direction = "bearish"
        elif target_range or any(word in text for word in ["横盘", "震荡", "区间", "卖波动率", "收权利金"]):
            direction = "range"
        elif any(word in text for word in ["大波动", "波动很大", "方向不确定"]):
            direction = "volatile"

    horizon_days = int((quick or {}).get("horizon_days") or 30)
    if any(word in text for word in ["一周", "7天", "七天", "week"]):
        horizon_days = 7
    elif any(word in text for word in ["一个月", "1个月", "30天", "month"]):
        horizon_days = 30
    elif any(word in text for word in ["三个月", "3个月", "90天", "quarter"]):
        horizon_days = 90

    target_price = _target_price_from_text(text)
    target_move = None if target_price else _target_move_from_text(text)
    if target_move:
        target_price = spot + target_move if direction == "bullish" else max(0.01, spot - target_move) if direction == "bearish" else None
    position_shares = _position_shares_from_text(text)
    hedge_intent = any(word in text for word in ["保险", "保护", "锁住盈利", "锁定盈利", "对冲", "防跌", "保住利润"])
    income = any(word in text for word in ["收权利金", "卖期权", "赚时间价值", "卖方", "卖波动率"])
    advanced = any(word in lower for word in ["advanced", "ratio", "short strangle"]) or any(word in text for word in ["高级", "比例价差", "裸卖"])
    return {
        "symbol": symbol,
        "direction": direction,
        "horizon_days": horizon_days,
        "target_move_usd": target_move,
        "target_price": target_price,
        "target_range": target_range,
        "capital_usd": _capital_from_text(text),
        "position_shares": position_shares,
        "position_avg_cost": _position_avg_cost_from_text(text) if position_shares else None,
        "hedge_intent": hedge_intent,
        "risk_profile": "advanced" if advanced else "beginner",
        "income_preference": income,
        "notes": text or "快捷观点",
    }


def normalize_intent(raw: dict[str, Any], fallback: dict[str, Any], spot: float, symbol: str) -> dict[str, Any]:
    direction = raw.get("direction") if raw.get("direction") in {"bullish", "bearish", "range", "volatile"} else fallback["direction"]
    horizon_days = int(raw.get("horizon_days") or fallback["horizon_days"] or 30)
    target_price = raw.get("target_price") if raw.get("target_price") is not None else fallback.get("target_price")
    target_move = raw.get("target_move_usd") if target_price is None else fallback.get("target_move_usd")
    if target_price is None and target_move is not None:
        target_price = spot + float(target_move) if direction == "bullish" else spot - float(target_move)
    hedge_intent = bool(raw.get("hedge_intent", fallback.get("hedge_intent", False)))
    if hedge_intent and direction == "unknown":
        direction = "bearish"
    return {
        "symbol": normalize_symbol(raw.get("symbol") or symbol),
        "direction": direction,
        "horizon_days": max(1, min(horizon_days, 180)),
        "target_move_usd": _number_or_none(target_move),
        "target_price": _number_or_none(target_price),
        "target_range": raw.get("target_range") or fallback.get("target_range"),
        "capital_usd": _number_or_none(raw.get("capital_usd")) if raw.get("capital_usd") is not None else fallback.get("capital_usd"),
        "position_shares": _number_or_none(raw.get("position_shares")) if raw.get("position_shares") is not None else fallback.get("position_shares"),
        "position_avg_cost": _number_or_none(raw.get("position_avg_cost")) if raw.get("position_avg_cost") is not None else fallback.get("position_avg_cost"),
        "hedge_intent": hedge_intent,
        "risk_profile": raw.get("risk_profile") or fallback.get("risk_profile", "beginner"),
        "income_preference": bool(raw.get("income_preference", fallback.get("income_preference", False))),
        "notes": raw.get("notes") or fallback.get("notes", ""),
    }


async def parse_intent(text: str, quick: dict[str, Any] | None, spot: float, settings: Settings, symbol: str, require_llm: bool = False) -> dict[str, Any]:
    fallback = parse_intent_rules(text, quick, spot, symbol)
    if require_llm:
        raw = await chat_json(settings, INTENT_SYSTEM_PROMPT, f"Selected symbol: {symbol}\nUser text: {text}")
        if not raw:
            raise ValueError("大模型没有返回可用的 JSON 解析结果。")
        return normalize_intent(raw, fallback, spot, symbol)
    if not settings.llm_enabled or not text.strip():
        return fallback
    try:
        raw = await chat_json(settings, INTENT_SYSTEM_PROMPT, text)
    except Exception:
        raw = None
    return normalize_intent(raw, fallback, spot, symbol) if raw else fallback
