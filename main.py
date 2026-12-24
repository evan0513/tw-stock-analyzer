from indicators import (
    STOCKS,
    fetch_stock_data,
    add_technical_indicators,
    summarize_technical_signals,
)
from predictor import predict_trend


def analyze_all() -> None:
    print("=" * 64)
    print("台股技術分析與趨勢預測系統（台積電 / 聯發科 / 0050）")
    print("=" * 64)

    for ticker, name in STOCKS.items():
        print(f"\n【{name} ({ticker})】")
        try:
            raw_df = fetch_stock_data(ticker, period="2y")
            df = add_technical_indicators(raw_df)
            tech = summarize_technical_signals(df)
            pred = predict_trend(df, horizon=5)

            print(f"  資料日期：{tech['date']}  |  最新收盤價：{tech['close']:.2f}")
            print(
                f"  均線參考：MA5={tech['ma5']:.2f} / MA20={tech['ma20']:.2f} / MA60={tech['ma60']:.2f}"
            )
            print(
                f"  動能指標：RSI(14)={tech['rsi14']:.1f}  |  MACD柱={tech['macd_hist']:.2f}  |  量比={tech['vol_ratio']:.2f}x"
            )
            print(f"  技術面綜合評估：{tech['trend_label']}（評分 {tech['score']:+d}）")
            for sig in tech["signals"]:
                print(f"    - {sig}")

            print(
                f"  機器學習預測（未來 {pred['horizon_days']} 個交易日）："
                f"{pred['direction']}（上漲機率 {pred['prob_up']*100:.1f}%，"
                f"時間序列測試準確率 {pred['val_accuracy']*100:.1f}%）"
            )
        except Exception as exc:
            print(f"  分析失敗：{exc}")

    print("\n" + "=" * 64)
    print("免責聲明：本系統僅供技術分析與數據研究參考，不構成任何投資建議。")
    print("=" * 64)


if __name__ == "__main__":
    analyze_all()
