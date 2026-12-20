import unittest

from checkout_agent import respond


class CheckoutAgentTests(unittest.TestCase):
    def test_full_price_quote(self):
        self.assertEqual(respond("quote", 50, 2), "Your total is INR 100.00.")

    def test_coupon_quote(self):
        self.assertEqual(respond("quote", 100, 1, "QUARTER_OFF"), "Your total is INR 75.00.")

    def test_unknown_coupon(self):
        self.assertEqual(respond("quote", 100, 1, "UNKNOWN"), "I don’t recognize that coupon.")

    def test_invalid_cart(self):
        self.assertEqual(respond("quote", -1, 1), "I couldn’t quote that cart.")

    def test_refund_handoff(self):
        self.assertEqual(respond("refund", 100, 1), "Please contact support for refund requests.")
