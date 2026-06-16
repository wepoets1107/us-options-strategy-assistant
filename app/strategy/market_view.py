from __future__ import annotations

from typing import Any

from app.market_data.yahoo import closest_expiry


def option_rows(options: list[dict[str, Any]], expiry: str, option_type: str) -> list[dict[str, Any]]:
    return [row for row in options if row["expiry"] == expiry and row["option_type"] == option_type]


def nearest_atm_iv(rows: list[dict[str, Any]], spot: float) -> float | None:
    valid = [row for row in rows if row.get("iv", 0) > 0]
    if not valid:
        return None
    row = min(valid, key=lambda item: abs(item["strike"] - spot))
    return float(row["iv"])


def pick_delta_iv(rows: list[dict[str, Any]], target_delta: float) -> float | None:
    valid = [row for row in rows if row.get("iv", 0) > 0 and row.get("delta") is not None]
    if not valid:
        return None
    row = min(valid, key=lambda item: abs(float(item["delta"]) - target_delta))
    return float(row["iv"])


def iv_label(value: str) -> str:
    return {"cheap": "偏低", "normal": "正常", "expensive": "偏高"}.get(value, value)


def build_market_view(market: dict[str, Any], intent: dict[str, Any]) -> dict[str, Any]:
    spot = float(market["spot"])
    expiry = closest_expiry(market["options"], int(intent["horizon_days"]))
    rows = [row for row in market["options"] if row["expiry"] == expiry]
    calls = option_rows(market["options"], expiry, "call")
    puts = option_rows(market["options"], expiry, "put")
    atm_iv = nearest_atm_iv(rows, spot)
    call_25 = pick_delta_iv(calls, 0.25)
    put_25 = pick_delta_iv(puts, -0.25)
    skew = (put_25 - call_25) if put_25 is not None and call_25 is not None else None
    call_oi = sum(row["open_interest"] for row in calls)
    put_oi = sum(row["open_interest"] for row in puts)
    call_vol = sum(row["volume"] for row in calls)
    put_vol = sum(row["volume"] for row in puts)
    pcr_oi = put_oi / call_oi if call_oi else None
    pcr_vol = put_vol / call_vol if call_vol else None

    volatility_view = "normal"
    if atm_iv is not None:
        if atm_iv < 25:
            volatility_view = "cheap"
        elif atm_iv > 65:
            volatility_view = "expensive"

    alignment = "neutral"
    reasons = []
    direction = intent["direction"]
    if direction == "bullish":
        if skew is not None and skew < -3:
            reasons.append("25D Skew 偏负，Put 相对更贵，说明市场仍有保护需求。")
            alignment = "partially_supports"
        elif pcr_vol is not None and pcr_vol < 0.8:
            reasons.append("成交量 PCR 偏低，Call 成交相对更活跃。")
            alignment = "supports"
    elif direction == "bearish":
        if skew is not None and skew > 3:
            reasons.append("25D Skew 偏正，Call 相对更贵，不完全支持看跌。")
            alignment = "partially_supports"
        elif skew is not None and skew < -2:
            reasons.append("25D Skew 偏负，Put 保护需求更强。")
            alignment = "supports"
        elif pcr_vol is not None and pcr_vol > 1.2:
            reasons.append("成交量 PCR 偏高，Put 成交相对更活跃。")
            alignment = "supports"
    elif direction == "range":
        reasons.append("横盘观点重点看权利金与区间宽度，需过滤价差过宽的合约。")
        alignment = "partially_supports"
    elif direction == "volatile":
        reasons.append("大波动观点重点看当前 IV 是否偏低，以及目标到期日附近的权利金成本。")
        alignment = "partially_supports"

    if not reasons:
        reasons.append("市场信号较均衡，策略需要优先控制最大亏损和流动性。")

    diagnostics = [
        f"数据源：{market.get('data_source', 'unknown')}；当前 P0 使用公开数据源，可能存在延迟或字段缺失。",
        f"到期日：选择 {rows[0]['expiry_label'] if rows else expiry}，约 {rows[0]['days']:.1f} 天。",
    ]
    if atm_iv is not None:
        diagnostics.append(f"ATM IV 约 {atm_iv:.1f}%，系统判断为{iv_label(volatility_view)}。")
    if skew is not None:
        diagnostics.append(f"25D Skew 约 {skew:.2f}，这里定义为 Put IV - Call IV。")
    if pcr_oi is not None:
        diagnostics.append(f"OI PCR 约 {pcr_oi:.2f}；成交量 PCR 约 {pcr_vol:.2f}。" if pcr_vol is not None else f"OI PCR 约 {pcr_oi:.2f}。")
    diagnostics.append("美股期权通常 1 张合约对应 100 股，Payoff 和资金判断按 100 股乘数估算。")

    return {
        "alignment": alignment,
        "volatility_view": volatility_view,
        "features": {
            "selected_expiry": expiry,
            "selected_expiry_label": rows[0]["expiry_label"] if rows else expiry,
            "selected_expiry_days": rows[0]["days"] if rows else 0,
            "atm_iv": atm_iv,
            "skew_25d": skew,
            "pcr_oi": pcr_oi,
            "pcr_volume": pcr_vol,
        },
        "reasons": reasons[:6],
        "diagnostics": diagnostics,
    }
