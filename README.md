# Trading_Bot

A self project: a trading bot that runs on an [Alpaca](https://alpaca.markets) paper trading account.

For one US stock, the bot:

1. finds the trend from EMA 9/26/50 on 30-minute candles, and confirms it on 5-minute candles
2. filters the entry with RSI and the stochastic oscillator
3. enters with a limit order, sized by `maxSpentEquity`
4. exits with a market order on take profit, stop loss, a stochastic crossing or a timeout

Prices (IEX feed), orders and positions all go through `alpaca-py`. The indicators are in `indicators.py`.

## Setup

```bash
pip install -r requirements.txt
cp gvars.example.py gvars.py
```

Open `gvars.py` and add your Alpaca paper trading keys. Margins, retries and waiting times are set there too.

`gvars.py` holds your keys, so it is listed in `.gitignore`. Never commit it.

## Run it

Starting the bot cancels all open orders on the account.

```bash
python bot.py
```

The bot then asks for the ticker to trade.

## Tests

The tests use a fake Alpaca client, so they place no orders. Create `gvars.py` first, because the tests import it.

```bash
python -m unittest
```
