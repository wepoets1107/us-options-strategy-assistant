from __future__ import annotations

import math

from scipy.optimize import brentq
from scipy.stats import norm


def _d1(spot: float, strike: float, time_years: float, rate: float, iv: float) -> float:
    return (math.log(spot / strike) + (rate + 0.5 * iv * iv) * time_years) / (iv * math.sqrt(time_years))


def _d2(spot: float, strike: float, time_years: float, rate: float, iv: float) -> float:
    return _d1(spot, strike, time_years, rate, iv) - iv * math.sqrt(time_years)


def bsm_price(spot: float, strike: float, time_years: float, rate: float, iv: float, option_type: str) -> float:
    if time_years <= 0 or iv <= 0 or spot <= 0 or strike <= 0:
        return max(spot - strike, 0.0) if option_type == "call" else max(strike - spot, 0.0)
    d1 = _d1(spot, strike, time_years, rate, iv)
    d2 = d1 - iv * math.sqrt(time_years)
    if option_type == "call":
        return spot * norm.cdf(d1) - strike * math.exp(-rate * time_years) * norm.cdf(d2)
    return strike * math.exp(-rate * time_years) * norm.cdf(-d2) - spot * norm.cdf(-d1)


def implied_volatility(price: float, spot: float, strike: float, time_years: float, rate: float, option_type: str) -> float | None:
    if price <= 0 or spot <= 0 or strike <= 0 or time_years <= 0:
        return None
    try:
        return brentq(
            lambda vol: bsm_price(spot, strike, time_years, rate, vol, option_type) - price,
            0.01,
            5.0,
            maxiter=100,
        )
    except ValueError:
        return None


def greeks(spot: float, strike: float, time_years: float, rate: float, iv: float, option_type: str) -> dict[str, float]:
    if time_years <= 0 or iv <= 0 or spot <= 0 or strike <= 0:
        return {"delta": 0.0, "gamma": 0.0, "theta": 0.0, "vega": 0.0}
    d1 = _d1(spot, strike, time_years, rate, iv)
    d2 = _d2(spot, strike, time_years, rate, iv)
    delta = norm.cdf(d1) if option_type == "call" else norm.cdf(d1) - 1
    gamma = norm.pdf(d1) / (spot * iv * math.sqrt(time_years))
    vega = spot * norm.pdf(d1) * math.sqrt(time_years) / 100
    if option_type == "call":
        theta = (-spot * norm.pdf(d1) * iv / (2 * math.sqrt(time_years)) - rate * strike * math.exp(-rate * time_years) * norm.cdf(d2)) / 365
    else:
        theta = (-spot * norm.pdf(d1) * iv / (2 * math.sqrt(time_years)) + rate * strike * math.exp(-rate * time_years) * norm.cdf(-d2)) / 365
    return {"delta": float(delta), "gamma": float(gamma), "theta": float(theta), "vega": float(vega)}
