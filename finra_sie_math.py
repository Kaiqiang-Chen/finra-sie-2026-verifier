#!/usr/bin/env python3
"""
FINRA SIE (2026-2027) Quantitative & Calendar Verification Library.

Zero-dependency Python reference implementations for core FINRA Securities Industry
Essentials (SIE) exam math and settlement calendar rules:
  - 2026 NYSE market holiday calendar, T+1 regular-way settlement, Ex-Dividend Date, and Reg T (T+3)
  - Bond Seesaw: Current Yield, approximate YTM, approximate YTC, Yield-to-Worst (YTW), yield ordering
  - Municipal bond Tax-Equivalent Yield (TEY) and tax-free equivalent yield
  - Options T-Chart: breakeven, max gain, and max loss for single-leg calls and puts
  - Mutual fund Public Offering Price (POP) & sales charge percentage
  - Convertible bond conversion ratio & stock parity; forward stock splits
  - Margin Reg T initial requirement (50% / $2,000 minimum) & 140% rehypothecation cap
  - FINRA Regulatory Notice 26-18 retake waiting period schedule (30/30/180 vs. 15/15/60)

All formulas are independently implemented from primary SEC, FINRA, MSRB, and Federal Reserve
specifications. Not affiliated with or endorsed by FINRA.
"""

from __future__ import annotations

import argparse
import datetime
import json
from dataclasses import dataclass
from typing import Optional

# 2026 NYSE Full-Day Market Holidays (verified against NYSE published holiday schedule)
# Note: July 4, 2026 falls on Saturday -> observed Friday, July 3, 2026.
NYSE_HOLIDAYS_2026: frozenset[datetime.date] = frozenset(
    {
        datetime.date(2026, 1, 1),   # New Year's Day (Thu)
        datetime.date(2026, 1, 19),  # Martin Luther King, Jr. Day (Mon)
        datetime.date(2026, 2, 16),  # Washington's Birthday / Presidents' Day (Mon)
        datetime.date(2026, 4, 3),   # Good Friday (Fri)
        datetime.date(2026, 5, 25),  # Memorial Day (Mon)
        datetime.date(2026, 6, 19),  # Juneteenth National Independence Day (Fri)
        datetime.date(2026, 7, 3),   # Independence Day Observed (Fri)
        datetime.date(2026, 9, 7),   # Labor Day (Mon)
        datetime.date(2026, 11, 26), # Thanksgiving Day (Thu)
        datetime.date(2026, 12, 25), # Christmas Day (Fri)
    }
)

# 2027 NYSE Full-Day Market Holidays (for Notice 26-18 & early-2027 transitions)
NYSE_HOLIDAYS_2027: frozenset[datetime.date] = frozenset(
    {
        datetime.date(2027, 1, 1),   # New Year's Day (Fri)
        datetime.date(2027, 1, 18),  # Martin Luther King, Jr. Day (Mon)
        datetime.date(2027, 2, 15),  # Washington's Birthday (Mon)
        datetime.date(2027, 3, 26),  # Good Friday (Fri)
        datetime.date(2027, 5, 31),  # Memorial Day (Mon)
        datetime.date(2027, 6, 18),  # Juneteenth Observed (Fri)
        datetime.date(2027, 7, 5),   # Independence Day Observed (Mon)
        datetime.date(2027, 9, 6),   # Labor Day (Mon)
        datetime.date(2027, 11, 25), # Thanksgiving Day (Thu)
        datetime.date(2027, 12, 24), # Christmas Observed (Fri)
    }
)

NYSE_HOLIDAYS: frozenset[datetime.date] = NYSE_HOLIDAYS_2026 | NYSE_HOLIDAYS_2027


def is_trading_day(day: datetime.date, holidays: frozenset[datetime.date] = NYSE_HOLIDAYS) -> bool:
    """Return True if `day` is a weekday and not a full-day NYSE holiday."""
    return day.weekday() < 5 and day not in holidays


def add_business_days(
    start: datetime.date,
    days: int,
    holidays: frozenset[datetime.date] = NYSE_HOLIDAYS,
) -> datetime.date:
    """Advance (or step backward if negative) by `days` NYSE business days."""
    if days == 0:
        return start
    step = 1 if days > 0 else -1
    remaining = abs(days)
    current = start
    while remaining > 0:
        current += datetime.timedelta(days=step)
        if is_trading_day(current, holidays):
            remaining -= 1
    return current


def t1_settlement_schedule(
    trade_date: datetime.date,
    holidays: frozenset[datetime.date] = NYSE_HOLIDAYS,
) -> dict[str, str]:
    """
    Calculate regular-way T+1 settlement (SEC Rule 15c6-1, effective May 28, 2024)
    and Regulation T payment deadline (S+2 = T+3 business days).
    """
    if not is_trading_day(trade_date, holidays):
        raise ValueError(f"Trade date {trade_date.isoformat()} is not an NYSE trading day.")
    settlement = add_business_days(trade_date, 1, holidays)
    reg_t_due = add_business_days(settlement, 2, holidays)
    return {
        "trade_date": trade_date.isoformat(),
        "regular_way_t1_settlement": settlement.isoformat(),
        "reg_t_payment_due_t3": reg_t_due.isoformat(),
    }


def ex_dividend_date_under_t1(
    record_date: datetime.date,
    holidays: frozenset[datetime.date] = NYSE_HOLIDAYS,
) -> dict[str, str]:
    """
    Under T+1 settlement, the regular-way ex-dividend date for cash dividends
    is the SAME business day as the record date (provided record_date is a business day;
    if record_date falls on a non-business day, it moves to the preceding business day).
    """
    if is_trading_day(record_date, holidays):
        ex_date = record_date
    else:
        ex_date = add_business_days(record_date, -1, holidays)
    last_day_to_buy_with_dividend = add_business_days(ex_date, -1, holidays)
    return {
        "record_date": record_date.isoformat(),
        "ex_dividend_date": ex_date.isoformat(),
        "last_trade_date_to_receive_dividend": last_day_to_buy_with_dividend.isoformat(),
    }


@dataclass(frozen=True)
class BondYieldMetrics:
    par: float
    market_price: float
    coupon_rate_pct: float
    annual_coupon: float
    current_yield_pct: float
    approx_ytm_pct: float
    approx_ytc_pct: Optional[float]
    yield_to_worst_pct: float
    pricing_regime: str
    yield_order_high_to_low: list[str]


def analyze_bond(
    coupon_rate_pct: float,
    market_price: float,
    years_to_maturity: float,
    par: float = 1000.0,
    years_to_call: Optional[float] = None,
    call_price: Optional[float] = None,
) -> BondYieldMetrics:
    """
    Compute Current Yield, straight-line approximate YTM, optional approximate YTC,
    Yield-to-Worst (YTW), and textbook Bond Seesaw yield ordering.
    """
    if market_price <= 0 or years_to_maturity <= 0 or par <= 0:
        raise ValueError("market_price, years_to_maturity, and par must be positive.")

    annual_coupon = par * (coupon_rate_pct / 100.0)
    cy = (annual_coupon / market_price) * 100.0
    approx_ytm = ((annual_coupon + (par - market_price) / years_to_maturity) / ((par + market_price) / 2.0)) * 100.0

    approx_ytc: Optional[float] = None
    if years_to_call is not None:
        if years_to_call <= 0:
            raise ValueError("years_to_call must be positive.")
        c_price = par if call_price is None else call_price
        approx_ytc = ((annual_coupon + (c_price - market_price) / years_to_call) / ((c_price + market_price) / 2.0)) * 100.0

    ytw = min(approx_ytm, approx_ytc) if approx_ytc is not None else approx_ytm

    if market_price > par:
        regime = "premium"
        order = ["Nominal (Coupon)", "Current Yield (CY)", "YTM"] + (["YTC"] if approx_ytc is not None else [])
    elif market_price < par:
        regime = "discount"
        order = (["YTC"] if approx_ytc is not None else []) + ["YTM", "Current Yield (CY)", "Nominal (Coupon)"]
    else:
        regime = "par"
        order = ["Nominal = CY = YTM" + (" = YTC (at par call)" if approx_ytc is not None and (call_price in (None, par)) else "")]

    return BondYieldMetrics(
        par=par,
        market_price=market_price,
        coupon_rate_pct=round(coupon_rate_pct, 4),
        annual_coupon=round(annual_coupon, 2),
        current_yield_pct=round(cy, 2),
        approx_ytm_pct=round(approx_ytm, 2),
        approx_ytc_pct=round(approx_ytc, 2) if approx_ytc is not None else None,
        yield_to_worst_pct=round(ytw, 2),
        pricing_regime=regime,
        yield_order_high_to_low=order,
    )


def tax_equivalent_yield(muni_yield_pct: float, marginal_tax_rate_pct: float) -> float:
    """TEY = Municipal Yield / (1 - Marginal Federal Tax Bracket)."""
    if not (0.0 <= marginal_tax_rate_pct < 100.0):
        raise ValueError("marginal_tax_rate_pct must be in [0, 100).")
    return round(muni_yield_pct / (1.0 - marginal_tax_rate_pct / 100.0), 2)


def tax_free_equivalent_yield(corporate_yield_pct: float, marginal_tax_rate_pct: float) -> float:
    """After-tax yield = Corporate Yield * (1 - Marginal Federal Tax Bracket)."""
    if not (0.0 <= marginal_tax_rate_pct < 100.0):
        raise ValueError("marginal_tax_rate_pct must be in [0, 100).")
    return round(corporate_yield_pct * (1.0 - marginal_tax_rate_pct / 100.0), 2)


def option_payoff_profile(
    side: str,
    option_type: str,
    strike: float,
    premium: float,
    contracts: int = 1,
) -> dict[str, object]:
    """
    Compute single-leg equity option breakeven, max gain, and max loss
    (100 shares per standard equity option contract).
    """
    side_n = side.strip().lower()
    type_n = option_type.strip().lower()
    if side_n not in {"long", "short"}:
        raise ValueError("side must be 'long' or 'short'.")
    if type_n not in {"call", "put"}:
        raise ValueError("option_type must be 'call' or 'put'.")
    if strike <= 0 or premium < 0 or contracts <= 0:
        raise ValueError("strike and contracts must be positive; premium must be non-negative.")

    mult = 100 * contracts
    premium_dollars = round(premium * mult, 2)

    if type_n == "call":
        breakeven = round(strike + premium, 2)
        if side_n == "long":
            max_gain: object = "Unlimited"
            max_loss: object = premium_dollars
        else:
            max_gain = premium_dollars
            max_loss = "Unlimited"
    else:
        breakeven = round(strike - premium, 2)
        if side_n == "long":
            max_gain = round((strike - premium) * mult, 2)
            max_loss = premium_dollars
        else:
            max_gain = premium_dollars
            max_loss = round((strike - premium) * mult, 2)

    return {
        "position": f"{side_n.title()} {contracts} {strike:g} {type_n.title()} @ {premium:g}",
        "breakeven": breakeven,
        "max_gain": max_gain,
        "max_loss": max_loss,
    }


def mutual_fund_pop(nav: float, sales_charge_pct: float) -> float:
    """Public Offering Price: POP = NAV / (1 - Sales Charge %)."""
    if nav <= 0 or not (0.0 <= sales_charge_pct < 100.0):
        raise ValueError("Invalid NAV or sales charge percentage.")
    return round(nav / (1.0 - sales_charge_pct / 100.0), 2)


def mutual_fund_sales_charge_pct(pop: float, nav: float) -> float:
    """Sales Charge % = (POP - NAV) / POP * 100 (FINRA Rule 2341 max is 8.5%)."""
    if pop <= 0 or nav <= 0 or nav > pop:
        raise ValueError("Require 0 < NAV <= POP.")
    return round(((pop - nav) / pop) * 100.0, 2)


def convertible_bond_parity(conversion_price: float, stock_price: float, par: float = 1000.0) -> dict[str, float]:
    """Compute conversion ratio and parity value of a convertible bond."""
    if conversion_price <= 0 or stock_price < 0 or par <= 0:
        raise ValueError("Invalid conversion inputs.")
    ratio = par / conversion_price
    parity = ratio * stock_price
    return {
        "conversion_ratio_shares": round(ratio, 4),
        "bond_parity_value": round(parity, 2),
    }


def forward_stock_split(shares: int, price: float, new_for: int, old_for: int) -> dict[str, float]:
    """Compute post-split share count, adjusted price, and invariant total value."""
    if shares <= 0 or price <= 0 or new_for <= 0 or old_for <= 0:
        raise ValueError("All split inputs must be positive.")
    new_shares = shares * new_for / old_for
    new_price = price * old_for / new_for
    return {
        "new_shares": round(new_shares, 4),
        "new_price": round(new_price, 4),
        "total_value": round(new_shares * new_price, 2),
    }


def margin_reg_t_initial(purchase_amount: float) -> dict[str, float]:
    """
    Compute initial margin deposit under Reg T (50%) and FINRA Rule 4210 ($2,000 minimum,
    capped at 100% of purchase amount for purchases under $2,000).
    """
    if purchase_amount <= 0:
        raise ValueError("purchase_amount must be positive.")
    if purchase_amount < 2000.0:
        required = purchase_amount
    else:
        required = max(purchase_amount * 0.50, 2000.0)
    debit_balance = purchase_amount - required
    rehypothecation_cap = debit_balance * 1.40
    return {
        "purchase_amount": round(purchase_amount, 2),
        "required_initial_deposit": round(required, 2),
        "debit_balance": round(debit_balance, 2),
        "max_rehypothecation_140pct": round(rehypothecation_cap, 2),
    }


def retake_waiting_period_days(failed_date: datetime.date, attempt_number: int) -> dict[str, object]:
    """
    FINRA SIE retake waiting period schedule incorporating FINRA Regulatory Notice 26-18 (Rule 1210.06):
      - Through January 18, 2027: 30 days after 1st/2nd fail; 180 days after 3rd+ fail.
      - Effective January 19, 2027: 15 days after 1st/2nd fail; 60 days after 3rd+ fail.
    """
    if attempt_number < 1:
        raise ValueError("attempt_number must be >= 1.")
    notice_26_18_effective = datetime.date(2027, 1, 19)
    if failed_date >= notice_26_18_effective:
        if attempt_number >= 3:
            wait_days = 60
            regime = "Effective Jan 19, 2027 (FINRA Regulatory Notice 26-18: 60-day waiting period after 3rd+ fail)"
        else:
            wait_days = 15
            regime = "Effective Jan 19, 2027 (FINRA Regulatory Notice 26-18: 15-day waiting period)"
    else:
        if attempt_number >= 3:
            wait_days = 180
            regime = "Through Jan 18, 2027 (180-day waiting period after 3rd+ fail)"
        else:
            wait_days = 30
            regime = "Through Jan 18, 2027 (30-day waiting period)"
    earliest_retake = failed_date + datetime.timedelta(days=wait_days)
    return {
        "failed_date": failed_date.isoformat(),
        "attempt_number": attempt_number,
        "waiting_days": wait_days,
        "earliest_retake_date": earliest_retake.isoformat(),
        "rule_regime": regime,
    }


def _cli() -> None:
    parser = argparse.ArgumentParser(description="FINRA SIE 2026-2027 Math & Calendar Verifier")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_t1 = sub.add_parser("t1", help="Compute T+1 settlement and Reg T (T+3) for a trade date (YYYY-MM-DD)")
    p_t1.add_argument("trade_date")

    p_ex = sub.add_parser("exdiv", help="Compute T+1 ex-dividend date for a record date (YYYY-MM-DD)")
    p_ex.add_argument("record_date")

    p_bond = sub.add_parser("bond", help="Analyze bond CY, approx YTM/YTC, YTW, and seesaw order")
    p_bond.add_argument("--coupon", type=float, required=True, help="Coupon rate in percent (e.g. 6.0)")
    p_bond.add_argument("--price", type=float, required=True, help="Dollar market price (e.g. 1080)")
    p_bond.add_argument("--ytm-years", type=float, required=True, help="Years to maturity")
    p_bond.add_argument("--call-years", type=float, default=None, help="Optional years to call")
    p_bond.add_argument("--call-price", type=float, default=None, help="Optional call price (default par)")

    p_opt = sub.add_parser("option", help="Compute single-leg option breakeven, max gain, and max loss")
    p_opt.add_argument("side", choices=["long", "short"])
    p_opt.add_argument("option_type", choices=["call", "put"])
    p_opt.add_argument("--strike", type=float, required=True)
    p_opt.add_argument("--premium", type=float, required=True)
    p_opt.add_argument("--contracts", type=int, default=1)

    p_tey = sub.add_parser("tey", help="Compute municipal Tax-Equivalent Yield")
    p_tey.add_argument("--muni", type=float, required=True, help="Municipal bond yield (%)")
    p_tey.add_argument("--bracket", type=float, required=True, help="Marginal tax bracket (%)")

    args = parser.parse_args()
    if args.cmd == "t1":
        res = t1_settlement_schedule(datetime.date.fromisoformat(args.trade_date))
    elif args.cmd == "exdiv":
        res = ex_dividend_date_under_t1(datetime.date.fromisoformat(args.record_date))
    elif args.cmd == "bond":
        res = analyze_bond(args.coupon, args.price, args.ytm_years, years_to_call=args.call_years, call_price=args.call_price).__dict__
    elif args.cmd == "option":
        res = option_payoff_profile(args.side, args.option_type, args.strike, args.premium, args.contracts)
    elif args.cmd == "tey":
        res = {"tax_equivalent_yield_pct": tax_equivalent_yield(args.muni, args.bracket)}
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    _cli()
