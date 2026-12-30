# encoding: utf-8

import pandas as pd


def ema(close, period):
    # exponential moving average, starting from the first price
    return pd.Series(close).ewm(span=period, adjust=False).mean().values


def rsi(close, period):
    # relative strength index with Wilder smoothing
    change = pd.Series(close).diff().iloc[1:]
    up = _wilder(change.clip(lower=0), period)
    down = _wilder(-change.clip(upper=0), period)
    return (100 * up / (up + down)).values


def stoch(high, low, close, kPeriod, kSlowing, dPeriod):
    # stochastic oscillator: returns the K and D lines
    highest = pd.Series(high).rolling(kPeriod).max()
    lowest = pd.Series(low).rolling(kPeriod).min()
    spread = highest - lowest
    fast = (100 * (pd.Series(close) - lowest) / spread).mask(spread == 0, 0)
    k = fast.rolling(kSlowing).mean()
    d = k.rolling(dPeriod).mean()
    return k.values, d.values


def _wilder(values, period):
    # the first value is the plain average of the first "period" values
    start = values.iloc[:period].mean()
    values = pd.concat([pd.Series([start]), values.iloc[period:]])
    return values.ewm(alpha=1 / period, adjust=False).mean()
