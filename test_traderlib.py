import unittest
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import create_autospec, patch

import pandas as pd
from alpaca.common.exceptions import APIError
from alpaca.data.models import BarSet
from alpaca.trading.client import TradingClient
from alpaca.trading.enums import OrderSide, OrderType

import gvars
import indicators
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

    def test_prices_keep_market_hours_only(self):
        bar = {'o': 1, 'h': 3, 'l': 0.5, 'v': 10, 'n': 1, 'vw': 1}
        times = {'2026-12-29T14:25:00Z': 10, '2026-12-29T14:30:00Z': 11,
                 '2026-12-29T20:55:00Z': 12, '2026-12-29T21:00:00Z': 13}
        bars = BarSet({'AAPL': [dict(bar, t=t, c=c) for t, c in times.items()]})
        now = datetime.now()
        with patch.object(self.trader.data, 'get_stock_bars', return_value=bars) as get:
            data = self.trader.load_historical_data('AAPL', '5m', now - timedelta(days=5), now)
        self.assertEqual(list(data.Close), [11, 12])
        self.assertEqual(data.High.iloc[0], 3)
        request = get.call_args.args[0]
        self.assertEqual(request.timeframe.value, '5Min')
        self.assertEqual(request.end, datetime.fromtimestamp(now.timestamp(), UTC).replace(tzinfo=None))

    def test_no_prices_stops_the_bot(self):
        now = datetime.now()
        with patch.object(self.trader.data, 'get_stock_bars', return_value=BarSet({'AAPL': []})):
            with self.assertRaises(SystemExit):
                self.trader.load_historical_data('AAPL', '5m', now - timedelta(days=5), now)

    def test_indicators(self):
        self.assertEqual(list(indicators.ema([1, 2, 3], 3)), [1, 1.5, 2.25])
        self.assertAlmostEqual(indicators.rsi([1, 2, 1, 2], 2)[-1], 75)
        k, d = indicators.stoch([2, 3, 4], [0, 1, 2], [1, 2, 3], 2, 1, 2)
        self.assertAlmostEqual(k[-1], 200 / 3)
        self.assertAlmostEqual(d[-1], 200 / 3)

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
