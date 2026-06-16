from __future__ import annotations

import math
from typing import Any

from app.market_data.yahoo import closest_expiry
from app.strategy.contracts import leg, option_rows, pick_by_delta, pick_by_strike
from app.strategy.payoff import build_payoff, premium_summary


def choose_strategy_name(intent: dict[str, Any], market_view: dict[str, Any]) -> str:
    direction = intent["direction"]
    iv_view = market_view["volatility_view"]
    income = bool(intent.get("income_preference"))
    risk = intent.get("risk_profile", "beginner")
    target = intent.get("target_price")
    note = str(intent.get("notes") or "")
    if intent.get("hedge_intent") and intent.get("position_shares"):
        return "Bear Put Spread" if iv_view in {"expensive", "normal"} else "Long Put"
    if "铁蝶" in note or "iron butterfly" in note.lower():
        return "Iron Butterfly"
    if "比例" in note or "ratio" in note.lower():
        return "Call Ratio Spread" if direction == "bullish" else "Put Ratio Spread"
    if direction == "range":
        return "Iron Condor" if risk != "advanced" else "Short Strangle"
    if direction == "volatile":
        return "Long Strangle" if iv_view != "cheap" else "Long Straddle"
    if direction == "bullish":
        if income:
            return "Bull Put Spread"
        return "Bull Call Spread" if target or iv_view in {"expensive", "normal"} else "Long Call"
    if direction == "bearish":
        if income:
            return "Bear Call Spread"
        return "Bear Put Spread" if target or iv_view in {"expensive", "normal"} else "Long Put"
    return "Iron Condor"


def build_legs(strategy: str, options: list[dict[str, Any]], spot: float, expiry: str, target_price: float | None, target_range: dict[str, float] | None) -> list[dict[str, Any]]:
    calls = option_rows(options, expiry, "call")
    puts = option_rows(options, expiry, "put")
    target_up = target_price if target_price and target_price > spot else spot * 1.08
    target_down = target_price if target_price and target_price < spot else spot * 0.92
    range_low = float(target_range["lower"]) if target_range and target_range.get("lower") else None
    range_high = float(target_range["upper"]) if target_range and target_range.get("upper") else None

    if strategy == "Long Call":
        return [leg(pick_by_delta(calls, 0.45, "buy"), "buy")]
    if strategy == "Long Put":
        return [leg(pick_by_delta(puts, -0.45, "buy"), "buy")]
    if strategy == "Bull Call Spread":
        buy = pick_by_delta(calls, 0.45, "buy")
        sell = pick_by_strike(calls, target_up, "sell", minimum=buy["strike"] + 0.01)
        return [leg(buy, "buy"), leg(sell, "sell")]
    if strategy == "Bear Put Spread":
        buy = pick_by_delta(puts, -0.45, "buy")
        sell = pick_by_strike(puts, target_down, "sell", maximum=buy["strike"] - 0.01)
        return [leg(buy, "buy"), leg(sell, "sell")]
    if strategy == "Bull Put Spread":
        sell = pick_by_delta(puts, -0.25, "sell")
        buy = pick_by_strike(puts, sell["strike"] * 0.94, "buy", maximum=sell["strike"] - 0.01)
        return [leg(sell, "sell"), leg(buy, "buy")]
    if strategy == "Bear Call Spread":
        sell = pick_by_delta(calls, 0.25, "sell")
        buy = pick_by_strike(calls, sell["strike"] * 1.06, "buy", minimum=sell["strike"] + 0.01)
        return [leg(sell, "sell"), leg(buy, "buy")]
    if strategy == "Long Straddle":
        return [leg(pick_by_strike(calls, spot, "buy"), "buy"), leg(pick_by_strike(puts, spot, "buy"), "buy")]
    if strategy == "Long Strangle":
        return [leg(pick_by_delta(calls, 0.25, "buy"), "buy"), leg(pick_by_delta(puts, -0.25, "buy"), "buy")]
    if strategy == "Short Strangle":
        return [leg(pick_by_delta(calls, 0.18, "sell"), "sell"), leg(pick_by_delta(puts, -0.18, "sell"), "sell")]
    if strategy == "Iron Butterfly":
        short_call = pick_by_strike(calls, spot, "sell")
        short_put = pick_by_strike(puts, spot, "sell")
        return [
            leg(short_call, "sell"),
            leg(short_put, "sell"),
            leg(pick_by_strike(calls, spot * 1.08, "buy", minimum=short_call["strike"] + 0.01), "buy"),
            leg(pick_by_strike(puts, spot * 0.92, "buy", maximum=short_put["strike"] - 0.01), "buy"),
        ]
    if strategy == "Call Ratio Spread":
        buy = pick_by_delta(calls, 0.45, "buy")
        sell = pick_by_strike(calls, target_up, "sell", minimum=buy["strike"] + 0.01)
        return [leg(buy, "buy"), leg(sell, "sell", 2)]
    if strategy == "Put Ratio Spread":
        buy = pick_by_delta(puts, -0.45, "buy")
        sell = pick_by_strike(puts, target_down, "sell", maximum=buy["strike"] - 0.01)
        return [leg(buy, "buy"), leg(sell, "sell", 2)]

    put_sell = pick_by_strike(puts, range_low, "sell", maximum=spot - 0.01) if range_low and range_low < spot else pick_by_delta(puts, -0.18, "sell")
    call_sell = pick_by_strike(calls, range_high, "sell", minimum=spot + 0.01) if range_high and range_high > spot else pick_by_delta(calls, 0.18, "sell")
    return [
        leg(put_sell, "sell"),
        leg(pick_by_strike(puts, put_sell["strike"] * 0.94, "buy", maximum=put_sell["strike"] - 0.01), "buy"),
        leg(call_sell, "sell"),
        leg(pick_by_strike(calls, call_sell["strike"] * 1.06, "buy", minimum=call_sell["strike"] + 0.01), "buy"),
    ]


def apply_position_sizing(legs: list[dict[str, Any]], payoff: dict[str, Any], intent: dict[str, Any]) -> dict[str, Any]:
    max_loss = abs(float(payoff.get("estimated_min_pnl_usd") or 0))
    capital = intent.get("capital_usd")
    shares = intent.get("position_shares")
    avg_cost = intent.get("position_avg_cost")
    if intent.get("hedge_intent") and shares and shares >= 100:
        contracts = max(1, math.floor(float(shares) / 100))
        for item in legs:
            item["quantity"] = contracts * float(item.get("quantity") or 1)
        avg_text = f"，均价约 ${avg_cost:,.2f}" if avg_cost else ""
        return {
            "capital_usd": capital,
            "position_shares": shares,
            "recommended_contracts": contracts,
            "base_max_loss_usd": max_loss,
            "adjusted": True,
            "insufficient": False,
            "message": f"识别到你持有 {shares:g} 股{avg_text}；美股期权 1 张通常对应 100 股，本策略按 {contracts:g} 张合约做保护性对冲展示，估算最大保险成本约 ${max_loss * contracts:,.0f}。",
        }
    if not capital or capital <= 0:
        return {
            "capital_usd": None,
            "recommended_contracts": 1,
            "base_max_loss_usd": max_loss,
            "adjusted": False,
            "insufficient": False,
            "message": "用户没有提供资金规模；默认按 1 张美股期权合约展示，1 张通常对应 100 股。",
        }
    if max_loss <= 0 or max_loss <= capital:
        return {
            "capital_usd": capital,
            "recommended_contracts": 1,
            "base_max_loss_usd": max_loss,
            "adjusted": False,
            "insufficient": False,
            "message": f"按 1 张策略估算最大亏损约 ${max_loss:,.0f}，在你提供的 ${capital:,.0f} 资金范围内。",
        }
    contracts = math.floor(float(capital) / max_loss)
    if contracts <= 0:
        return {
            "capital_usd": capital,
            "recommended_contracts": 1,
            "base_max_loss_usd": max_loss,
            "adjusted": False,
            "insufficient": True,
            "message": f"按 1 张策略估算最大亏损约 ${max_loss:,.0f}，高于你提供的 ${capital:,.0f} 资金。",
        }
    for item in legs:
        item["quantity"] = contracts * float(item.get("quantity") or 1)
    return {
        "capital_usd": capital,
        "recommended_contracts": contracts,
        "base_max_loss_usd": max_loss,
        "adjusted": True,
        "insufficient": False,
        "message": f"按 1 张策略估算最大亏损约 ${max_loss:,.0f}，建议数量降到 {contracts:g} 张合约。",
    }


def risk_notes(strategy: str) -> list[str]:
    notes = ["本工具用于研究和教育，不构成投资建议。"]
    if strategy in {"Short Strangle", "Call Ratio Spread", "Put Ratio Spread"}:
        notes.append("该策略包含高级卖方或比例风险，不适合不了解尾部风险的新手直接交易。")
    return notes


def select_strategy(market: dict[str, Any], intent: dict[str, Any], market_view: dict[str, Any]) -> dict[str, Any]:
    spot = float(market["spot"])
    expiry = closest_expiry(market["options"], int(intent["horizon_days"]))
    strategy = choose_strategy_name(intent, market_view)
    legs = build_legs(strategy, market["options"], spot, expiry, intent.get("target_price"), intent.get("target_range"))
    payoff = build_payoff(legs, spot, intent.get("target_price"))
    sizing = apply_position_sizing(legs, payoff, intent)
    if sizing["adjusted"]:
        payoff = build_payoff(legs, spot, intent.get("target_price"))
    return {
        "strategy_name": strategy,
        "symbol": market["symbol"],
        "expiry": expiry,
        "expiry_label": legs[0]["expiry_label"] if legs else "",
        "spot": spot,
        "target_price": intent.get("target_price"),
        "legs": legs,
        "premium": premium_summary(legs),
        "payoff": payoff,
        "position_sizing": sizing,
        "risk_notes": risk_notes(strategy),
    }
