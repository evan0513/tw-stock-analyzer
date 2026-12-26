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

WINDOW_OPTIONS = [
    ("1年", 240),
    ("2年", 480),
    ("3年", 720),
    ("5年", 1200),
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


def _walk_forward_accuracy(
    X: pd.DataFrame,
    y: pd.Series,
    window_size: int,
    eval_days: int = 240,
    step: int = 30,
) -> float | None:
    """使用時間序列滾動視窗（Walk-Forward）評估特定訓練樣本數的樣本外準確率。"""
    if len(X) < window_size + 40:
        return None

    preds = []
    trues = []
    start_eval = max(window_size, len(X) - eval_days)

    for end in range(start_eval, len(X), step):
        X_train = X.iloc[end - window_size : end]
        y_train = y.iloc[end - window_size : end]
        X_test = X.iloc[end : min(end + step, len(X))]
        y_test = y.iloc[end : min(end + step, len(X))]
        if len(X_test) == 0:
            continue

        model = RandomForestClassifier(
            n_estimators=120,
            max_depth=6,
            min_samples_leaf=5,
            random_state=42,
        )
        model.fit(X_train, y_train)
        preds.extend(model.predict(X_test))
        trues.extend(y_test)

    if not trues:
        return None
    return float(accuracy_score(trues, preds))


def compare_training_windows(
    X: pd.DataFrame,
    y: pd.Series,
    eval_days: int = 240,
) -> list[dict]:
    """比較不同訓練視窗（1年 / 2年 / 3年 / 5年）在近一年樣本外資料的準確率。"""
    results = []
    for label, size in WINDOW_OPTIONS:
        acc = _walk_forward_accuracy(X, y, window_size=size, eval_days=eval_days, step=30)
        if acc is not None:
            results.append(
                {
                    "label": label,
                    "samples": size,
                    "accuracy": round(acc * 100, 1),
                }
            )
    return results


def predict_trend(df: pd.DataFrame, horizon: int = 5, auto_select_window: bool = True) -> dict:
    """使用隨機森林模型進行多視窗時間序列驗證並預測未來趨勢。"""
    X, y, latest_row = prepare_features(df, horizon=horizon)

    if len(X) < 120:
        raise ValueError("歷史資料筆數不足，無法訓練預測模型")

    window_comparison = compare_training_windows(X, y, eval_days=240)
    base_up_rate = float(y.iloc[-min(240, len(y)) :].mean())

    if auto_select_window and window_comparison:
        # 優先選擇近一年滾動驗證準確率最高的視窗；同分時偏好較大樣本數增加穩定度
        best = max(window_comparison, key=lambda item: (item["accuracy"], item["samples"]))
        chosen_label = best["label"]
        chosen_samples = min(best["samples"], len(X))
        val_accuracy = best["accuracy"] / 100.0
    else:
        split_idx = int(len(X) * 0.8)
        model = RandomForestClassifier(
            n_estimators=200,
            max_depth=6,
            min_samples_leaf=5,
            random_state=42,
        )
        model.fit(X.iloc[:split_idx], y.iloc[:split_idx])
        val_accuracy = float(accuracy_score(y.iloc[split_idx:], model.predict(X.iloc[split_idx:])))
        chosen_label = "全部"
        chosen_samples = len(X)

    # 使用選定視窗的最近資料重新訓練並預測最新一筆
    X_final = X.iloc[-chosen_samples:]
    y_final = y.iloc[-chosen_samples:]
    model = RandomForestClassifier(
        n_estimators=200,
        max_depth=6,
        min_samples_leaf=5,
        random_state=42,
    )
    model.fit(X_final, y_final)
    prob_up = float(model.predict_proba(latest_row)[0][1])
    direction = "看漲" if prob_up >= 0.5 else "看跌"

    return {
        "horizon_days": horizon,
        "direction": direction,
        "prob_up": prob_up,
        "val_accuracy": val_accuracy,
        "train_samples": chosen_samples,
        "selected_window": chosen_label,
        "total_available_samples": len(X),
        "base_up_rate": round(base_up_rate * 100, 1),
        "window_comparison": window_comparison,
    }
