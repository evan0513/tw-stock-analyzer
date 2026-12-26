import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime

TW_TZ = timezone(timedelta(hours=8))

# 各標的對應的新聞搜尋關鍵字與標題相關性過濾詞
NEWS_CONFIG = {
    "2330.TW": {
        "queries": ["台積電 2330 股價", "台積電 營收 法說"],
        "must_match": ["台積電", "2330", "TSMC"],
    },
    "2454.TW": {
        "queries": ["聯發科 2454 股價", "聯發科 營收 AI"],
        "must_match": ["聯發科", "2454", "MediaTek"],
    },
    "0050.TW": {
        "queries": ["0050 元大台灣50", "台灣50 ETF 0050"],
        "must_match": ["0050", "台灣50", "元大台灣"],
    },
}

# 繁體中文財經新聞情緒詞庫：(關鍵字, 權重)
POSITIVE_TERMS = [
    ("沒理由不看好", 2.0),
    ("創歷史新高", 2.5),
    ("再創新高", 2.2),
    ("創新高", 2.0),
    ("創高", 1.8),
    ("買氣爆棚", 2.0),
    ("優於預期", 2.0),
    ("超預期", 2.0),
    ("目標價上調", 2.0),
    ("調升目標價", 2.0),
    ("上調評等", 2.0),
    ("上修", 1.8),
    ("暴增", 2.0),
    ("狂飆", 2.0),
    ("飆漲", 2.0),
    ("暴漲", 2.0),
    ("大漲", 2.0),
    ("漲停", 2.0),
    ("照漲", 1.6),
    ("逆勢漲", 1.8),
    ("產能賣光", 1.6),
    ("倍增", 1.8),
    ("翻倍", 1.8),
    ("大增", 1.6),
    ("激增", 1.6),
    ("爆發", 1.6),
    ("發威", 1.4),
    ("點火", 1.4),
    ("大單", 1.3),
    ("逆襲", 1.3),
    ("亮眼", 1.3),
    ("強勢", 1.2),
    ("看好", 1.2),
    ("看旺", 1.4),
    ("利多", 1.4),
    ("成長動能", 1.2),
    ("成長", 0.9),
    ("上漲", 1.1),
    ("走高", 1.0),
    ("走揚", 1.0),
    ("收紅", 1.0),
    ("反彈", 1.0),
    ("回升", 1.0),
    ("突破", 1.1),
    ("站穩", 1.1),
    ("站上", 1.0),
    ("受惠", 1.1),
    ("買超", 1.2),
    ("買股", 1.1),
    ("加碼", 1.2),
    ("買進", 1.2),
    ("敲進", 1.2),
    ("樂觀", 1.1),
    ("增溫", 1.0),
    ("獲利", 0.9),
    ("訂單滿載", 1.6),
    ("填息", 1.1),
    ("新高", 1.4),
    ("真金白銀", 1.0),
    ("看多", 1.4),
    ("偏多", 1.2),
]

NEGATIVE_TERMS = [
    ("目標價下調", -2.0),
    ("調降目標價", -2.0),
    ("下調評等", -2.0),
    ("低於預期", -2.0),
    ("不如預期", -2.0),
    ("遜於預期", -2.0),
    ("創新低", -2.0),
    ("創低", -1.8),
    ("破底", -2.0),
    ("暴跌", -2.0),
    ("大跌", -2.0),
    ("重挫", -2.0),
    ("崩盤", -2.2),
    ("跌停", -2.0),
    ("急殺", -1.8),
    ("重跌", -1.8),
    ("腰斬", -2.0),
    ("下修", -1.8),
    ("虧損", -1.8),
    ("大減", -1.6),
    ("驟減", -1.6),
    ("驟降", -1.6),
    ("倒貨", -1.4),
    ("拋售", -1.6),
    ("砍單", -1.8),
    ("利空", -1.5),
    ("示警", -1.4),
    ("警告", -1.3),
    ("失靈", -1.3),
    ("下跌", -1.1),
    ("走弱", -1.1),
    ("走低", -1.0),
    ("收黑", -1.0),
    ("收低", -1.0),
    ("跌破", -1.4),
    ("失守", -1.3),
    ("回檔", -0.8),
    ("拉回", -0.7),
    ("賣壓", -1.1),
    ("賣超", -1.2),
    ("減碼", -1.1),
    ("看淡", -1.3),
    ("看壞", -1.5),
    ("看空", -1.4),
    ("偏空", -1.2),
    ("承壓", -1.1),
    ("疲弱", -1.2),
    ("衰退", -1.4),
    ("下滑", -1.0),
    ("滑落", -1.0),
    ("萎縮", -1.2),
    ("放緩", -1.0),
    ("縮水", -1.1),
    ("套牢", -1.1),
    ("套在", -0.9),
    ("疑慮", -0.9),
    ("懸念", -0.6),
    ("風險", -0.7),
    ("保守", -0.7),
]

# 排除低資訊價值的非新聞頁面
SKIP_TITLE_KEYWORDS = ("個股概覽", "漫畫：", "漫畫:")

# 否定詞前綴（檢查目標詞前方 3 個字元內）
NEGATION_PREFIXES = ("不", "沒", "未", "無", "非", "別", "難")


def _clean_title(raw_title: str, source_name: str = "") -> str:
    title = (raw_title or "").strip()
    if source_name and title.endswith(f" - {source_name}"):
        title = title[: -(len(source_name) + 3)].strip()
    else:
        title = re.sub(r"\s+-\s+[^-]{2,25}$", "", title).strip()
    # 移除常見尾端分類標籤
    title = re.sub(r"\s*-\s*(?:財經|基金|上市櫃|股市|財經要聞|工商時報)$", "", title).strip()
    return title


def _normalize_for_dedup(title: str) -> str:
    return re.sub(r"[\s\W_]+", "", title.lower())[:28]


def _parse_pub_date(pub_str: str) -> datetime:
    try:
        dt = parsedate_to_datetime(pub_str)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(TW_TZ)
    except Exception:
        return datetime.now(TW_TZ)


def score_headline(title: str) -> dict:
    """以繁體中文財經情緒詞庫評估單則新聞標題的多空傾向。"""
    text = title
    masked = text  # 移除已匹配的長片語避免重複計分
    matched_pos = []
    matched_neg = []
    raw_score = 0.0

    # 依關鍵字長度由長到短匹配（確保「沒理由不看好」先於「看好」）
    all_terms = [(t, w, "pos") for t, w in POSITIVE_TERMS] + [
        (t, w, "neg") for t, w in NEGATIVE_TERMS
    ]
    all_terms.sort(key=lambda x: len(x[0]), reverse=True)

    for term, weight, kind in all_terms:
        idx = masked.find(term)
        if idx == -1:
            continue

        # 檢查前方 3 字是否出現否定詞（例如「不敢太樂觀」、「並未下滑」）
        is_negated = False
        if not any(ch in term for ch in ("不", "沒", "未", "無")):
            prefix = masked[max(0, idx - 3) : idx]
            if any(p in prefix for p in NEGATION_PREFIXES):
                is_negated = True

        # 將命中區間替換成空白，避免短詞重複計分
        masked = masked[:idx] + (" " * len(term)) + masked[idx + len(term) :]

        eff_weight = -weight * 0.7 if is_negated else weight
        raw_score += eff_weight

        tag = f"非{term}" if is_negated else term
        if eff_weight > 0:
            matched_pos.append(tag)
        else:
            matched_neg.append(tag)

    # 正規化到 -1.0 ~ +1.0
    norm_score = max(-1.0, min(1.0, raw_score / 2.5))
    if norm_score >= 0.25:
        label = "利多"
    elif norm_score <= -0.25:
        label = "利空"
    else:
        label = "中性"

    return {
        "score": round(norm_score, 2),
        "raw_score": round(raw_score, 2),
        "label": label,
        "keywords": (matched_pos + matched_neg)[:5],
    }


def _fetch_rss_items(query: str, timeout: int = 12) -> list[dict]:
    url = (
        "https://news.google.com/rss/search?q="
        + urllib.parse.quote(query)
        + "&hl=zh-TW&gl=TW&ceid=TW:zh-Hant"
    )
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
            )
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        xml_bytes = resp.read()
    root = ET.fromstring(xml_bytes)

    items = []
    for node in root.findall(".//item"):
        raw_title = node.findtext("title", "")
        link = node.findtext("link", "")
        pub_raw = node.findtext("pubDate", "")
        src_node = node.find("source")
        source = (src_node.text or "").strip() if src_node is not None else "新聞來源"
        title = _clean_title(raw_title, source)
        if not title:
            continue
        pub_dt = _parse_pub_date(pub_raw)
        items.append(
            {
                "title": title,
                "link": link,
                "source": source,
                "pub_dt": pub_dt,
            }
        )
    return items


def fetch_stock_news(ticker: str, max_articles: int = 12, days_window: int = 14) -> dict:
    """自動爬取指定台股標的近期新聞並進行加權情緒評估。"""
    cfg = NEWS_CONFIG.get(ticker)
    if not cfg:
        raise ValueError(f"未設定 {ticker} 的新聞搜尋規則")

    now = datetime.now(TW_TZ)
    collected = []
    seen = set()
    errors = []

    for q in cfg["queries"]:
        # 優先抓取近 14 天內新聞，若失敗或過少再不加時間限制
        queries_to_try = [f"{q} when:{days_window}d", q]
        got_items = False
        for attempt_q in queries_to_try:
            for retry in range(2):
                try:
                    raw_items = _fetch_rss_items(attempt_q)
                    for item in raw_items:
                        title = item["title"]
                        # 相關性與雜訊過濾：標題須包含標的名稱或代號，且非概覽/漫畫頁
                        if any(skip in title for skip in SKIP_TITLE_KEYWORDS):
                            continue
                        if not any(kw.lower() in title.lower() for kw in cfg["must_match"]):
                            continue
                        dedup_key = _normalize_for_dedup(title)
                        if dedup_key in seen:
                            continue
                        seen.add(dedup_key)
                        collected.append(item)
                    if collected:
                        got_items = True
                    break
                except Exception as exc:
                    if retry == 1:
                        errors.append(str(exc))
                    else:
                        time.sleep(1)
            if got_items:
                break

    # 依發布時間由新到舊排序，取最新的 max_articles 則
    collected.sort(key=lambda x: x["pub_dt"], reverse=True)
    selected = collected[:max_articles]

    articles = []
    weighted_sum = 0.0
    total_weight = 0.0
    bull_count = 0
    bear_count = 0
    neutral_count = 0

    for item in selected:
        sentiment = score_headline(item["title"])
        age_days = max(0.0, (now - item["pub_dt"]).total_seconds() / 86400.0)
        # 越新的新聞權重越高
        if age_days <= 1.0:
            recency_w = 1.5
        elif age_days <= 3.0:
            recency_w = 1.2
        elif age_days <= 7.0:
            recency_w = 1.0
        else:
            recency_w = 0.7

        weighted_sum += sentiment["score"] * recency_w
        total_weight += recency_w

        if sentiment["label"] == "利多":
            bull_count += 1
        elif sentiment["label"] == "利空":
            bear_count += 1
        else:
            neutral_count += 1

        articles.append(
            {
                "title": item["title"],
                "source": item["source"],
                "link": item["link"],
                "published_at": item["pub_dt"].strftime("%Y-%m-%d %H:%M"),
                "date": item["pub_dt"].strftime("%Y-%m-%d"),
                "sentiment_label": sentiment["label"],
                "sentiment_score": sentiment["score"],
                "keywords": sentiment["keywords"],
            }
        )

    if total_weight > 0:
        avg_norm = weighted_sum / total_weight
        score_100 = round(avg_norm * 100, 1)
    else:
        avg_norm = 0.0
        score_100 = 0.0

    # 轉為 -2 ~ +2 的整數/小數評分，供綜合評估合併計算
    news_component = round(max(-2.0, min(2.0, avg_norm * 2.5)), 2)

    if score_100 >= 15:
        label = "偏多"
    elif score_100 <= -15:
        label = "偏空"
    else:
        label = "中性"

    if articles:
        summary = (
            f"近期共分析 {len(articles)} 則相關新聞："
            f"利多 {bull_count} 則 / 中性 {neutral_count} 則 / 利空 {bear_count} 則，"
            f"加權情緒分數 {score_100:+.1f}（{label}）。"
        )
    else:
        summary = "暫無可擷取的相關新聞，本次新聞情緒評分採中性（0.0）。"

    return {
        "ticker": ticker,
        "fetched_at": now.strftime("%Y-%m-%d %H:%M:%S CST"),
        "article_count": len(articles),
        "bull_count": bull_count,
        "neutral_count": neutral_count,
        "bear_count": bear_count,
        "sentiment_score": score_100,
        "component_score": news_component,
        "sentiment_label": label,
        "summary": summary,
        "articles": articles,
        "fetch_errors": errors if not articles else [],
    }


def compute_composite_evaluation(tech_score: int, news_info: dict, pred: dict) -> dict:
    """整合技術面、新聞情緒面與機器學習預測，產出綜合多空評估。"""
    # 技術面原始範圍約 -5 ~ +5，正規化至 -50 ~ +50
    tech_norm = max(-1.0, min(1.0, tech_score / 4.0)) * 50.0
    # 新聞面原始範圍 -100 ~ +100，權重占 25%
    news_norm = max(-100.0, min(100.0, news_info["sentiment_score"])) * 0.25
    # ML 模型：上漲機率 0~1 轉為 -100~+100，權重占 25%
    ml_norm = ((pred["prob_up"] - 0.5) * 2.0) * 100.0 * 0.25

    total_score = round(tech_norm + news_norm + ml_norm, 1)
    if total_score >= 20:
        label = "綜合偏多"
    elif total_score >= 6:
        label = "中性偏多"
    elif total_score <= -20:
        label = "綜合偏空"
    elif total_score <= -6:
        label = "中性偏空"
    else:
        label = "盤整 / 觀望"

    return {
        "total_score": total_score,
        "label": label,
        "breakdown": {
            "technical": round(tech_norm, 1),
            "news": round(news_norm, 1),
            "ml": round(ml_norm, 1),
        },
        "weights": {
            "technical": 50,
            "news": 25,
            "ml": 25,
        },
    }
