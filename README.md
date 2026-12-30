# Trading_Bot

A self project: a trading bot that runs on an [Alpaca](https://alpaca.markets) paper trading account.

For one US stock, the bot:

1. finds the trend from EMA 9/26/50 on 30-minute candles, and confirms it on 5-minute candles
2. filters the entry with RSI and the stochastic oscillator
3. enters with a limit order, sized by `maxSpentEquity`
4. exits with a market order on take profit, stop loss, a stochastic crossing or a timeout

Prices come from Yahoo Finance (`yfinance`); orders and positions go through `alpaca-py`.
Margins, retries and waiting times are set in `gvars.py`.

## Run it

Starting the bot cancels all open orders on the account.

```bash
pip install -r requirements.txt
export ALPACA_API_KEY=your_paper_key
export ALPACA_SECRET_KEY=your_paper_secret
python bot.py
```

## Tests

The tests use a fake Alpaca client, so they need no account and place no orders.

```bash
python -m unittest
```
