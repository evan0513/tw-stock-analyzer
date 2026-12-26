import json
from datetime import datetime, timezone, timedelta
from pathlib import Path

from indicators import (
    STOCKS,
    fetch_stock_data,
    add_technical_indicators,
    summarize_technical_signals,
)
from predictor import predict_trend
from news_sentiment import fetch_stock_news, compute_composite_evaluation

TW_TZ = timezone(timedelta(hours=8))


def build_payload(history_days: int = 120, fetch_period: str = "6y") -> dict:
    stocks_data = {}
    for ticker, name in STOCKS.items():
        raw_df = fetch_stock_data(ticker, period=fetch_period)
        df = add_technical_indicators(raw_df)
        tech = summarize_technical_signals(df)
        pred = predict_trend(df, horizon=5, auto_select_window=True)
        news = fetch_stock_news(ticker, max_articles=12, days_window=14)
        composite = compute_composite_evaluation(tech["score"], news, pred)

        recent = df.tail(history_days)
        series = []
        for idx, row in recent.iterrows():
            series.append(
                {
                    "date": idx.strftime("%Y-%m-%d"),
                    "close": round(float(row["Close"]), 2),
                    "open": round(float(row["Open"]), 2),
                    "high": round(float(row["High"]), 2),
                    "low": round(float(row["Low"]), 2),
                    "volume": int(row["Volume"]),
                    "ma5": round(float(row["MA5"]), 2),
                    "ma20": round(float(row["MA20"]), 2),
                    "ma60": round(float(row["MA60"]), 2),
                    "rsi14": round(float(row["RSI14"]), 2),
                    "macd": round(float(row["MACD"]), 2),
                    "macd_signal": round(float(row["MACD_Signal"]), 2),
                    "macd_hist": round(float(row["MACD_Hist"]), 2),
                    "bb_upper": round(float(row["BB_Upper"]), 2),
                    "bb_lower": round(float(row["BB_Lower"]), 2),
                }
            )

        prev_close = float(df.iloc[-2]["Close"])
        change = tech["close"] - prev_close
        change_pct = (change / prev_close) * 100 if prev_close else 0.0

        stocks_data[ticker] = {
            "ticker": ticker,
            "name": name,
            "date": tech["date"],
            "close": round(tech["close"], 2),
            "prev_close": round(prev_close, 2),
            "change": round(change, 2),
            "change_pct": round(change_pct, 2),
            "ma5": round(tech["ma5"], 2),
            "ma20": round(tech["ma20"], 2),
            "ma60": round(tech["ma60"], 2),
            "rsi14": round(tech["rsi14"], 2),
            "macd_hist": round(tech["macd_hist"], 2),
            "vol_ratio": round(tech["vol_ratio"], 2),
            "score": tech["score"],
            "trend_label": tech["trend_label"],
            "signals": tech["signals"],
            "prediction": {
                "horizon_days": pred["horizon_days"],
                "direction": pred["direction"],
                "prob_up": round(pred["prob_up"] * 100, 1),
                "val_accuracy": round(pred["val_accuracy"] * 100, 1),
                "train_samples": pred["train_samples"],
                "selected_window": pred["selected_window"],
                "total_available_samples": pred["total_available_samples"],
                "base_up_rate": pred["base_up_rate"],
                "window_comparison": pred["window_comparison"],
            },
            "news": news,
            "composite": composite,
            "series": series,
        }

    return {
        "updated_at": datetime.now(TW_TZ).strftime("%Y-%m-%d %H:%M:%S CST"),
        "stocks": stocks_data,
    }


def main() -> None:
    out_dir = Path(__file__).parent / "docs" / "data"
    out_dir.mkdir(parents=True, exist_ok=True)
    payload = build_payload(history_days=120, fetch_period="6y")
    out_path = out_dir / "latest.json"
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"已輸出分析數據（含新聞情緒與綜合評估）至 {out_path}")


if __name__ == "__main__":
    main()
