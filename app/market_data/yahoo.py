from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import pandas as pd
import yfinance as yf

from app.config import normalize_symbol, supported_symbols
from app.strategy.bsm import greeks, implied_volatility


RISK_FREE_RATE = 0.04
CONTRACT_MULTIPLIER = 100


def safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if pd.isna(value):
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def safe_int(value: Any) -> int:
    try:
        if pd.isna(value):
            return 0
        return int(value)
    except (TypeError, ValueError):
        return 0


def expiry_days(expiry: str) -> float:
    expiry_dt = datetime.fromisoformat(expiry).replace(tzinfo=timezone.utc)
    return max((expiry_dt - datetime.now(timezone.utc)).total_seconds() / 86400, 0.1)


def closest_expiry(options: list[dict[str, Any]], horizon_days: int) -> str:
    expiries = {}
    for row in options:
        expiries.setdefault(row["expiry"], 0)
        expiries[row["expiry"]] += row.get("open_interest", 0)
    if not expiries:
        raise ValueError("没有可用期权到期日。")
    ranked = sorted(expiries, key=lambda expiry: (abs(expiry_days(expiry) - horizon_days), -expiries[expiry]))
    return ranked[0]


def _last_price(ticker: yf.Ticker) -> float:
    history = ticker.history(period="5d", interval="1d", auto_adjust=False)
    if not history.empty:
        return float(history["Close"].dropna().iloc[-1])
    fast_info = getattr(ticker, "fast_info", {})
    price = getattr(fast_info, "last_price", None) or fast_info.get("last_price")
    if price:
        return float(price)
    raise ValueError("无法获取股票现价。")


def _normalize_chain(df: pd.DataFrame, symbol: str, expiry: str, option_type: str, spot: float) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    days = expiry_days(expiry)
    time_years = max(days / 365, 1 / 365)
    for _, item in df.iterrows():
        bid = safe_float(item.get("bid"))
        ask = safe_float(item.get("ask"))
        last = safe_float(item.get("lastPrice"))
        mid = (bid + ask) / 2 if bid > 0 and ask > 0 else last
        strike = safe_float(item.get("strike"))
        raw_iv = safe_float(item.get("impliedVolatility"))
        iv = raw_iv if 0.01 <= raw_iv <= 5 else 0.0
        if iv <= 0 and mid > 0:
            iv = implied_volatility(mid, spot, strike, time_years, RISK_FREE_RATE, option_type) or 0.0
        greek_values = greeks(spot, strike, time_years, RISK_FREE_RATE, iv, option_type) if iv > 0 else {"delta": 0.0, "gamma": 0.0, "theta": 0.0, "vega": 0.0}
        rows.append(
            {
                "symbol": symbol,
                "contract_symbol": str(item.get("contractSymbol") or ""),
                "expiry": expiry,
                "expiry_label": datetime.fromisoformat(expiry).strftime("%d%b%y").upper(),
                "days": days,
                "option_type": option_type,
                "strike": strike,
                "bid": bid,
                "ask": ask,
                "last": last,
                "mid": mid,
                "price_usd": ask if ask > 0 else mid,
                "sell_price_usd": bid if bid > 0 else mid,
                "volume": safe_int(item.get("volume")),
                "open_interest": safe_int(item.get("openInterest")),
                "iv": iv * 100,
                "iv_decimal": iv,
                "delta": greek_values["delta"],
                "gamma": greek_values["gamma"],
                "theta": greek_values["theta"],
                "vega": greek_values["vega"],
                "multiplier": CONTRACT_MULTIPLIER,
            }
        )
    return rows


async def fetch_market(symbol: str) -> dict[str, Any]:
    normalized = normalize_symbol(symbol)
    ticker = yf.Ticker(normalized)
    spot = _last_price(ticker)
    expiries = list(ticker.options or [])
    if not expiries:
        raise ValueError(f"{normalized} 没有可用期权链。")
    options: list[dict[str, Any]] = []
    for expiry in expiries[:12]:
        chain = ticker.option_chain(expiry)
        options.extend(_normalize_chain(chain.calls, normalized, expiry, "call", spot))
        options.extend(_normalize_chain(chain.puts, normalized, expiry, "put", spot))
    return {
        "symbol": normalized,
        "spot": spot,
        "options": options,
        "expiries": expiries,
        "supported_symbols": supported_symbols(),
        "data_source": "yfinance",
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }


async def fetch_spot(symbol: str) -> dict[str, Any]:
    normalized = normalize_symbol(symbol)
    ticker = yf.Ticker(normalized)
    return {
        "symbol": normalized,
        "spot": _last_price(ticker),
        "data_source": "yfinance",
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
