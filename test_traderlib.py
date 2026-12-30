import unittest
from types import SimpleNamespace
from unittest.mock import create_autospec, patch

import pandas as pd
from alpaca.common.exceptions import APIError
from alpaca.trading.client import TradingClient
from alpaca.trading.enums import OrderSide, OrderType

import gvars
from traderlib import Trader

ORDER_ID = '61e69015-8549-4bfd-b9c3-01e75843f47d'


def api_error(status):
    http_error = SimpleNamespace(response=SimpleNamespace(status_code=status))
    return APIError('{"code": 0, "message": "error"}', http_error)


def position(price, entry=100):
    return SimpleNamespace(current_price=str(price), avg_entry_price=str(entry))


class TraderTest(unittest.TestCase):
    def setUp(self):
        # autospec rejects methods and arguments that alpaca-py does not have
        self.api = create_autospec(TradingClient, instance=True)
        self.api.submit_order.return_value = SimpleNamespace(id=ORDER_ID)
        self.api.get_account.return_value = SimpleNamespace(equity='100000')
        self.trader = Trader('AAPL', self.api)
        sleep = patch('traderlib.time.sleep')
        sleep.start()
        self.addCleanup(sleep.stop)

    def test_order_sides_and_limit_prices(self):
        cases = [('long', False, OrderSide.BUY, 102), ('short', False, OrderSide.SELL, 98),
                 ('long', True, OrderSide.SELL, None), ('short', True, OrderSide.BUY, None)]
        for trend, leaving, side, limit in cases:
            with self.subTest(trend=trend, exit=leaving):
                kind = 'market' if leaving else 'limit'
                self.assertTrue(self.trader.submit_order(kind, trend, 'AAPL', 5, 100, exit=leaving))
                order = self.api.submit_order.call_args.args[0]
                self.assertEqual((order.side, order.type, order.qty), (side, OrderType(kind), 5))
                self.assertEqual(getattr(order, 'limit_price', None), limit)

    def test_cancel_uses_order_id(self):
        self.trader.orderId = ORDER_ID
        self.assertTrue(self.trader.cancel_pending_order('AAPL'))
        self.api.cancel_order_by_id.assert_called_once_with(ORDER_ID)

    def test_missing_position(self):
        self.api.get_open_position.side_effect = api_error(404)
        self.assertFalse(self.trader.check_position('AAPL', doNotFind=True))

    def test_failed_check_is_not_a_missing_position(self):
        self.api.get_open_position.side_effect = api_error(500)
        with self.assertRaises(SystemExit):
            self.trader.check_position('AAPL', doNotFind=True)

    def test_take_profit_and_stop_loss(self):
        for trend, price, result in [('long', 102, True), ('long', 98, False),
                                     ('short', 98, True), ('short', 102, False)]:
            with self.subTest(trend=trend, price=price):
                self.api.get_open_position.return_value = position(price)
                self.assertIs(self.trader.enter_position_mode('AAPL', trend), result)

    def test_full_trade(self):
        # no position, then filled, entry price, current price, then closed
        self.api.get_open_position.side_effect = [
            api_error(404), position(100), position(100), position(102), api_error(404)]
        candles = pd.DataFrame({'Close': [100.0]})
        with patch.multiple(self.trader, get_general_trend=lambda t: 'long',
                            get_instant_trend=lambda *a: True, get_rsi=lambda *a: True,
                            get_stochastic=lambda *a: True,
                            load_historical_data=lambda *a, **k: candles):
            self.assertTrue(self.trader.run('AAPL'))
        entry, leave = [c.args[0] for c in self.api.submit_order.call_args_list]
        self.assertEqual((entry.side, entry.type), (OrderSide.BUY, OrderType.LIMIT))
        self.assertEqual((leave.side, leave.type), (OrderSide.SELL, OrderType.MARKET))
        self.assertEqual(entry.qty, gvars.maxSpentEquity // 100)
        self.assertEqual(leave.qty, entry.qty)


if __name__ == '__main__':
    unittest.main()
