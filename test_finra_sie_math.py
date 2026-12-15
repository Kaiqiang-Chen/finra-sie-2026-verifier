#!/usr/bin/env python3
"""Unit test suite verifying FINRA SIE 2026-2027 quantitative and calendar assertions."""

import datetime
import unittest

from finra_sie_math import (
    analyze_bond,
    convertible_bond_parity,
    ex_dividend_date_under_t1,
    forward_stock_split,
    is_trading_day,
    margin_reg_t_initial,
    mutual_fund_pop,
    mutual_fund_sales_charge_pct,
    option_payoff_profile,
    retake_waiting_period_days,
    t1_settlement_schedule,
    tax_equivalent_yield,
    tax_free_equivalent_yield,
)


class TestFinraSieMath(unittest.TestCase):
    def test_t1_friday_trade_skips_weekend(self):
        # Friday May 8, 2026 -> T+1 Monday May 11 -> Reg T Wednesday May 13
        res = t1_settlement_schedule(datetime.date(2026, 5, 8))
        self.assertEqual(res["regular_way_t1_settlement"], "2026-05-11")
        self.assertEqual(res["reg_t_payment_due_t3"], "2026-05-13")

    def test_t1_across_good_friday_2026(self):
        # Thursday April 2, 2026; April 3 is Good Friday (NYSE closed)
        self.assertFalse(is_trading_day(datetime.date(2026, 4, 3)))
        res = t1_settlement_schedule(datetime.date(2026, 4, 2))
        self.assertEqual(res["regular_way_t1_settlement"], "2026-04-06")
        self.assertEqual(res["reg_t_payment_due_t3"], "2026-04-08")

    def test_t1_across_juneteenth_2026(self):
        # Thursday June 18, 2026; June 19 is Juneteenth (NYSE closed)
        res = t1_settlement_schedule(datetime.date(2026, 6, 18))
        self.assertEqual(res["regular_way_t1_settlement"], "2026-06-22")
        self.assertEqual(res["reg_t_payment_due_t3"], "2026-06-24")

    def test_ex_dividend_same_as_record_date_under_t1(self):
        # Record date Thursday June 11, 2026 -> ex-date same day; must buy by Wed June 10
        res = ex_dividend_date_under_t1(datetime.date(2026, 6, 11))
        self.assertEqual(res["ex_dividend_date"], "2026-06-11")
        self.assertEqual(res["last_trade_date_to_receive_dividend"], "2026-06-10")

    def test_ex_dividend_on_holiday_moves_to_prior_business_day(self):
        # Record date Friday June 19, 2026 (Juneteenth) -> ex-date moves to Thu June 18
        res = ex_dividend_date_under_t1(datetime.date(2026, 6, 19))
        self.assertEqual(res["ex_dividend_date"], "2026-06-18")
        self.assertEqual(res["last_trade_date_to_receive_dividend"], "2026-06-17")

    def test_premium_callable_bond_yield_to_worst(self):
        # 6% bond at 108 ($1,080), 10y maturity, callable in 5y at par
        b = analyze_bond(6.0, 1080.0, 10.0, years_to_call=5.0)
        self.assertEqual(b.pricing_regime, "premium")
        self.assertEqual(b.current_yield_pct, 5.56)
        self.assertLess(b.approx_ytc_pct, b.approx_ytm_pct)
        self.assertEqual(b.yield_to_worst_pct, b.approx_ytc_pct)
        self.assertEqual(b.yield_order_high_to_low, ["Nominal (Coupon)", "Current Yield (CY)", "YTM", "YTC"])

    def test_discount_bond_current_yield(self):
        # 5% bond at 80 ($800) -> CY = 6.25%
        b = analyze_bond(5.0, 800.0, 10.0)
        self.assertEqual(b.pricing_regime, "discount")
        self.assertEqual(b.current_yield_pct, 6.25)
        self.assertGreater(b.approx_ytm_pct, b.current_yield_pct)

    def test_tax_equivalent_yield_and_inverse(self):
        self.assertEqual(tax_equivalent_yield(4.50, 25.0), 6.00)
        self.assertEqual(tax_free_equivalent_yield(6.00, 25.0), 4.50)

    def test_options_all_four_legs(self):
        lc = option_payoff_profile("long", "call", 50, 4)
        self.assertEqual(lc["breakeven"], 54.0)
        self.assertEqual(lc["max_gain"], "Unlimited")
        self.assertEqual(lc["max_loss"], 400.0)

        sc = option_payoff_profile("short", "call", 50, 4)
        self.assertEqual(sc["breakeven"], 54.0)
        self.assertEqual(sc["max_gain"], 400.0)
        self.assertEqual(sc["max_loss"], "Unlimited")

        lp = option_payoff_profile("long", "put", 60, 3)
        self.assertEqual(lp["breakeven"], 57.0)
        self.assertEqual(lp["max_gain"], 5700.0)
        self.assertEqual(lp["max_loss"], 300.0)

        sp = option_payoff_profile("short", "put", 60, 3)
        self.assertEqual(sp["breakeven"], 57.0)
        self.assertEqual(sp["max_gain"], 300.0)
        self.assertEqual(sp["max_loss"], 5700.0)

    def test_mutual_fund_pop_and_sales_charge(self):
        self.assertEqual(mutual_fund_pop(18.40, 8.0), 20.00)
        self.assertEqual(mutual_fund_sales_charge_pct(20.00, 18.40), 8.0)

    def test_convertible_bond_parity(self):
        res = convertible_bond_parity(40.0, 45.0)
        self.assertEqual(res["conversion_ratio_shares"], 25.0)
        self.assertEqual(res["bond_parity_value"], 1125.0)

    def test_forward_stock_split(self):
        res = forward_stock_split(200, 60.0, 3, 2)
        self.assertEqual(res["new_shares"], 300.0)
        self.assertEqual(res["new_price"], 40.0)
        self.assertEqual(res["total_value"], 12000.0)

    def test_margin_reg_t_and_minimum(self):
        # Standard $10,000 purchase -> 50% = $5,000, debit $5,000, rehypothecation $7,000
        m1 = margin_reg_t_initial(10000.0)
        self.assertEqual(m1["required_initial_deposit"], 5000.0)
        self.assertEqual(m1["max_rehypothecation_140pct"], 7000.0)

        # $3,000 purchase -> FINRA $2,000 minimum overrides 50% ($1,500)
        m2 = margin_reg_t_initial(3000.0)
        self.assertEqual(m2["required_initial_deposit"], 2000.0)

        # $1,500 purchase -> paid in full ($1,500)
        m3 = margin_reg_t_initial(1500.0)
        self.assertEqual(m3["required_initial_deposit"], 1500.0)

    def test_retake_waiting_period_notice_26_18(self):
        r_2026 = retake_waiting_period_days(datetime.date(2026, 12, 15), 1)
        self.assertEqual(r_2026["waiting_days"], 30)

        r_2027 = retake_waiting_period_days(datetime.date(2027, 1, 19), 1)
        self.assertEqual(r_2027["waiting_days"], 15)
        self.assertEqual(r_2027["earliest_retake_date"], "2027-02-03")

        r_third_legacy = retake_waiting_period_days(datetime.date(2026, 12, 15), 3)
        self.assertEqual(r_third_legacy["waiting_days"], 180)

        r_third_2027 = retake_waiting_period_days(datetime.date(2027, 2, 1), 3)
        self.assertEqual(r_third_2027["waiting_days"], 60)


if __name__ == "__main__":
    unittest.main()
