import time
import pandas as pd
import numpy as np
import yfinance as yf

STOCKS = {
    "2330.TW": "台積電 (TSMC)",
    "2454.TW": "聯發科 (MediaTek)",
    "0050.TW": "元大台灣50 (0050)",
}


def fetch_stock_data(ticker: str, period: str = "2y", retries: int = 4) -> pd.DataFrame:
    """從 Yahoo Finance 擷取台股歷史資料（含重試機制）。"""
    df = pd.DataFrame()
    for attempt in range(1, retries + 1):
        try:
            if attempt % 2 == 1:
                df = yf.Ticker(ticker).history(period=period, auto_adjust=True)
            else:
                df = yf.download(ticker, period=period, progress=False, auto_adjust=True)
        except Exception:
            df = pd.DataFrame()
        if df is not None and not df.empty:
            break
        if attempt < retries:
            time.sleep(2 * attempt)
    if df is None or df.empty:
        raise ValueError(f"無法取得 {ticker} 的股價資料")
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = df.dropna().copy()
    return df


def add_technical_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """計算常見技術指標：MA、RSI、MACD、布林通道與動能指標。"""
    data = df.copy()

    # 移動平均線
    data["MA5"] = data["Close"].rolling(window=5).mean()
    data["MA20"] = data["Close"].rolling(window=20).mean()
    data["MA60"] = data["Close"].rolling(window=60).mean()

    # RSI (14)
    delta = data["Close"].diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / 14, min_periods=14, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / 14, min_periods=14, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    data["RSI14"] = 100 - (100 / (1 + rs))

    # MACD (12, 26, 9)
    ema12 = data["Close"].ewm(span=12, adjust=False).mean()
    ema26 = data["Close"].ewm(span=26, adjust=False).mean()
    data["MACD"] = ema12 - ema26
    data["MACD_Signal"] = data["MACD"].ewm(span=9, adjust=False).mean()
    data["MACD_Hist"] = data["MACD"] - data["MACD_Signal"]

    # 布林通道 (20, 2)
    std20 = data["Close"].rolling(window=20).std()
    data["BB_Upper"] = data["MA20"] + 2 * std20
    data["BB_Lower"] = data["MA20"] - 2 * std20

    # 報酬率與量能特徵
    data["Return_1d"] = data["Close"].pct_change(1)
    data["Return_5d"] = data["Close"].pct_change(5)
    data["Return_20d"] = data["Close"].pct_change(20)
    data["Vol_MA20"] = data["Volume"].rolling(window=20).mean()
    data["Vol_Ratio"] = data["Volume"] / data["Vol_MA20"].replace(0, np.nan)

    return data.dropna().copy()


def summarize_technical_signals(df: pd.DataFrame) -> dict:
    """根據最新一筆技術指標產出多空訊號摘要。"""
    latest = df.iloc[-1]
    prev = df.iloc[-2]

    close = float(latest["Close"])
    ma5 = float(latest["MA5"])
    ma20 = float(latest["MA20"])
    ma60 = float(latest["MA60"])
    rsi = float(latest["RSI14"])
    macd_hist = float(latest["MACD_Hist"])
    prev_macd_hist = float(prev["MACD_Hist"])

    signals = []
    score = 0

    # 均線排列
    if close > ma5 > ma20 > ma60:
        signals.append("均線呈多頭排列（股價 > MA5 > MA20 > MA60）")
        score += 2
    elif close < ma5 < ma20 < ma60:
        signals.append("均線呈空頭排列（股價 < MA5 < MA20 < MA60）")
        score -= 2
    elif close > ma20:
        signals.append("股價站上月線（MA20）之上，中期偏多")
        score += 1
    else:
        signals.append("股價位於月線（MA20）之下，中期偏弱")
        score -= 1

    # RSI 判斷
    if rsi >= 70:
        signals.append(f"RSI(14) = {rsi:.1f}，進入超買區，留意短線回檔")
        score -= 1
    elif rsi <= 30:
        signals.append(f"RSI(14) = {rsi:.1f}，進入超賣區，具反彈機會")
        score += 1
    else:
        signals.append(f"RSI(14) = {rsi:.1f}，處於中性區間")

    # MACD 動能
    if macd_hist > 0 and prev_macd_hist <= 0:
        signals.append("MACD 柱狀體由負翻正（黃金交叉訊號）")
        score += 2
    elif macd_hist < 0 and prev_macd_hist >= 0:
        signals.append("MACD 柱狀體由正翻負（死亡交叉訊號）")
        score -= 2
    elif macd_hist > 0:
        signals.append("MACD 位於零軸上方，多方動能延續")
        score += 1
    else:
        signals.append("MACD 位於零軸下方，空方動能較強")
        score -= 1

    if score >= 2:
        trend_label = "偏多"
    elif score <= -2:
        trend_label = "偏空"
    else:
        trend_label = "盤整 / 中性"

    return {
        "date": df.index[-1].strftime("%Y-%m-%d"),
        "close": close,
        "ma5": ma5,
        "ma20": ma20,
        "ma60": ma60,
        "rsi14": rsi,
        "macd_hist": macd_hist,
        "vol_ratio": float(latest["Vol_Ratio"]),
        "score": score,
        "trend_label": trend_label,
        "signals": signals,
    }
