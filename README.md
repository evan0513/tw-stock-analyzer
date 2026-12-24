# 台股分析與預測系統（台積電 / 聯發科 / 0050）

本專案使用 `yfinance` 擷取台積電（`2330.TW`）、聯發科（`2454.TW`）與元大台灣50（`0050.TW`）的歷史股價，計算常見技術指標（均線、RSI、MACD、布林通道、量比），並以隨機森林（Random Forest）模型預測未來 5 個交易日的漲跌趨勢，同時提供互動式網頁儀表板。

## 功能特色

- **技術指標計算**：MA5 / MA20 / MA60、RSI(14)、MACD(12, 26, 9)、布林通道(20, 2) 與量比。
- **趨勢預測模型**：使用 `scikit-learn` 隨機森林分類器，並以時間序列切分（前 80% 訓練 / 後 20% 測試）評估準確率。
- **互動式儀表板**：位於 `docs/index.html`，可切換標的、調整顯示天數（30 / 60 / 120 日）、開關均線與布林通道、切換 RSI / MACD 副圖。
- **自動排程更新**：透過 `.github/workflows/update_dashboard.yml` 於平日台灣時間 14:30 自動更新 `docs/data/latest.json`。

## 本地安裝與執行

```bash
pip install -r requirements.txt

# 終端機執行分析
python main.py

# 產生儀表板最新數據
python export_data.py
```

若要在本地預覽 `docs/index.html`，建議啟動簡單 HTTP 伺服器後開啟 `http://localhost:8000`：

```bash
python -m http.server 8000 --directory docs
```

## GitHub Pages 部署說明

1. 將此專案推送至 GitHub 儲存庫。
2. 前往儲存庫的 **Settings → Pages**。
3. 在 **Source** 選擇 **Deploy from a branch**，分支選 `main`、資料夾選 `/docs`，按下 **Save**。
4. 前往 **Actions** 啟用 workflow，即可每天自動更新數據（也可手動觸發 `workflow_dispatch`）。

## 免責聲明

本系統僅供技術分析與數據研究參考，不構成任何投資建議。
