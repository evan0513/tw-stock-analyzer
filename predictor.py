import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score


FEATURE_COLS = [
    "MA5_Ratio",
    "MA20_Ratio",
    "MA60_Ratio",
    "RSI14",
    "MACD_Hist",
    "Return_1d",
    "Return_5d",
    "Return_20d",
    "Vol_Ratio",
]


def prepare_features(df: pd.DataFrame, horizon: int = 5) -> tuple[pd.DataFrame, pd.Series, pd.DataFrame]:
    """建立機器學習特徵與未來 N 日漲跌標籤。"""
    feat = df.copy()
    feat["MA5_Ratio"] = feat["Close"] / feat["MA5"] - 1
    feat["MA20_Ratio"] = feat["Close"] / feat["MA20"] - 1
    feat["MA60_Ratio"] = feat["Close"] / feat["MA60"] - 1

    # 預測目標：未來 horizon 個交易日收盤價是否高於今日
    feat["Target"] = (feat["Close"].shift(-horizon) > feat["Close"]).astype(int)

    latest_row = feat.iloc[[-1]][FEATURE_COLS]
    trainable = feat.iloc[:-horizon].dropna(subset=FEATURE_COLS + ["Target"])

    X = trainable[FEATURE_COLS]
    y = trainable["Target"]
    return X, y, latest_row


def predict_trend(df: pd.DataFrame, horizon: int = 5) -> dict:
    """使用隨機森林模型進行時間序列驗證並預測未來趨勢。"""
    X, y, latest_row = prepare_features(df, horizon=horizon)

    if len(X) < 60:
        raise ValueError("歷史資料筆數不足，無法訓練預測模型")

    # 依時間順序切分 80% 訓練集、20% 測試集（避免未來資料洩漏）
    split_idx = int(len(X) * 0.8)
    X_train, X_test = X.iloc[:split_idx], X.iloc[split_idx:]
    y_train, y_test = y.iloc[:split_idx], y.iloc[split_idx:]

    model = RandomForestClassifier(
        n_estimators=200,
        max_depth=6,
        min_samples_leaf=5,
        random_state=42,
    )
    model.fit(X_train, y_train)
    test_preds = model.predict(X_test)
    val_accuracy = float(accuracy_score(y_test, test_preds))

    # 使用全部可用資料重新訓練後，預測最新一筆
    model.fit(X, y)
    prob_up = float(model.predict_proba(latest_row)[0][1])
    direction = "看漲" if prob_up >= 0.5 else "看跌"

    return {
        "horizon_days": horizon,
        "direction": direction,
        "prob_up": prob_up,
        "val_accuracy": val_accuracy,
        "train_samples": len(X),
    }
