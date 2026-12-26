from indicators import (
    STOCKS,
    fetch_stock_data,
    add_technical_indicators,
    summarize_technical_signals,
)
from predictor import predict_trend
from news_sentiment import fetch_stock_news, compute_composite_evaluation


def analyze_all() -> None:
    print("=" * 68)
    print("台股綜合分析與趨勢預測系統（技術面 + 新聞情緒 + 機器學習）")
    print("=" * 68)

    for ticker, name in STOCKS.items():
        print(f"\n【{name} ({ticker})】")
        try:
            raw_df = fetch_stock_data(ticker, period="6y")
            df = add_technical_indicators(raw_df)
            tech = summarize_technical_signals(df)
            pred = predict_trend(df, horizon=5, auto_select_window=True)
            news = fetch_stock_news(ticker, max_articles=12, days_window=14)
            comp = compute_composite_evaluation(tech["score"], news, pred)

            print(f"  資料日期：{tech['date']}  |  最新收盤價：{tech['close']:.2f}")
            print(
                f"  均線參考：MA5={tech['ma5']:.2f} / MA20={tech['ma20']:.2f} / MA60={tech['ma60']:.2f}"
            )
            print(
                f"  動能指標：RSI(14)={tech['rsi14']:.1f}  |  MACD柱={tech['macd_hist']:.2f}  |  量比={tech['vol_ratio']:.2f}x"
            )
            print(f"  技術面評估：{tech['trend_label']}（評分 {tech['score']:+d}）")
            for sig in tech["signals"]:
                print(f"    - {sig}")

            win_str = " / ".join(
                f"{w['label']}({w['samples']}筆):{w['accuracy']}%"
                for w in pred["window_comparison"]
            )
            print(
                f"  機器學習預測（未來 {pred['horizon_days']} 日）："
                f"{pred['direction']}（上漲機率 {pred['prob_up']*100:.1f}%，"
                f"自動選用 {pred['selected_window']}={pred['train_samples']} 筆，"
                f"近一年滾動準確率 {pred['val_accuracy']*100:.1f}%）"
            )
            if win_str:
                print(f"    視窗比較：{win_str}")

            print(f"  新聞情緒：{news['summary']}")
            for art in news["articles"][:4]:
                kw = f" [{', '.join(art['keywords'])}]" if art["keywords"] else ""
                print(
                    f"    - [{art['sentiment_label']} {art['sentiment_score']:+.2f}] "
                    f"({art['date']} {art['source']}) {art['title']}{kw}"
                )

            bd = comp["breakdown"]
            print(
                f"  ★ 綜合評估：{comp['label']}（總分 {comp['total_score']:+.1f} / "
                f"技術 {bd['technical']:+.1f} + 新聞 {bd['news']:+.1f} + ML {bd['ml']:+.1f}）"
            )
        except Exception as exc:
            print(f"  分析失敗：{exc}")

    print("\n" + "=" * 68)
    print("免責聲明：本系統僅供技術分析與數據研究參考，不構成任何投資建議。")
    print("=" * 68)


if __name__ == "__main__":
    analyze_all()
