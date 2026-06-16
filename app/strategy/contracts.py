from __future__ import annotations

from typing import Any


def option_rows(options: list[dict[str, Any]], expiry: str, option_type: str) -> list[dict[str, Any]]:
    return [row for row in options if row["expiry"] == expiry and row["option_type"] == option_type]


def liquidity_score(row: dict[str, Any], side: str) -> float:
    bid = float(row.get("bid") or 0)
    ask = float(row.get("ask") or 0)
    mid = float(row.get("mid") or 0)
    spread = (ask - bid) / mid if mid > 0 and ask >= bid else 2
    tradable = 1 if (ask > 0 if side == "buy" else bid > 0) else -5
    return float(row.get("open_interest") or 0) * 0.03 + float(row.get("volume") or 0) + tradable - spread * 25


def pick_by_delta(rows: list[dict[str, Any]], target_delta: float, side: str) -> dict[str, Any]:
    candidates = [row for row in rows if row.get("mid", 0) > 0 and abs(float(row.get("delta") or 0)) > 0.01]
    if not candidates:
        candidates = [row for row in rows if row.get("mid", 0) > 0]
    if not candidates:
        raise ValueError("没有可交易的期权合约。")
    return min(candidates, key=lambda row: (abs(float(row.get("delta") or 0) - target_delta), -liquidity_score(row, side)))


def pick_by_strike(rows: list[dict[str, Any]], target: float, side: str, minimum: float | None = None, maximum: float | None = None) -> dict[str, Any]:
    candidates = [row for row in rows if row.get("mid", 0) > 0]
    if minimum is not None:
        candidates = [row for row in candidates if row["strike"] >= minimum]
    if maximum is not None:
        candidates = [row for row in candidates if row["strike"] <= maximum]
    if not candidates:
        candidates = [row for row in rows if row.get("mid", 0) > 0]
    if not candidates:
        raise ValueError("没有可交易的期权合约。")
    return min(candidates, key=lambda row: (abs(float(row["strike"]) - target), -liquidity_score(row, side)))


def leg(row: dict[str, Any], side: str, quantity: float = 1) -> dict[str, Any]:
    price = float(row.get("price_usd") if side == "buy" else row.get("sell_price_usd") or row.get("mid") or 0)
    source = "ask" if side == "buy" and row.get("ask", 0) > 0 else "bid" if side == "sell" and row.get("bid", 0) > 0 else "mid/last"
    return {
        "side": side,
        "contract_symbol": row["contract_symbol"],
        "expiry": row["expiry"],
        "expiry_label": row["expiry_label"],
        "option_type": row["option_type"],
        "strike": row["strike"],
        "quantity": quantity,
        "price_usd": price,
        "price_source": source,
        "iv": row.get("iv"),
        "delta": row.get("delta"),
        "gamma": row.get("gamma"),
        "theta": row.get("theta"),
        "vega": row.get("vega"),
        "volume": row.get("volume"),
        "open_interest": row.get("open_interest"),
        "multiplier": row.get("multiplier", 100),
    }
