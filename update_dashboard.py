import json
import os
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
import pandas as pd
import requests
import yfinance as yf

KST = timezone(timedelta(hours=9))
NOW_KST = datetime.now(KST).strftime("%Y-%m-%d %H:%M KST")

ASSETS = [
    # 주요 지수
    ("^GSPC", "S&P 500", "index"),
    ("^IXIC", "나스닥 종합", "index"),
    ("^DJI", "다우존스", "index"),
    ("^RUT", "러셀 2000", "index"),
    ("^SOX", "필라델피아 반도체", "index"),
    ("^VIX", "VIX 변동성", "index"),
    # 국채 금리 (장기 차트용)
    ("^TNX", "미 국채 10년물", "bond"),
    ("^TYX", "미 국채 30년물", "bond"),
    ("^FVX", "미 국채 5년물", "bond"),
    ("^IRX", "미 국채 3개월물", "bond"),
    # 11개 섹터 ETF
    ("XLK", "정보기술(IT)", "sector"),
    ("XLC", "커뮤니케이션", "sector"),
    ("XLY", "경기소비재", "sector"),
    ("XLP", "필수소비재", "sector"),
    ("XLE", "에너지", "sector"),
    ("XLF", "금융", "sector"),
    ("XLV", "헬스케어", "sector"),
    ("XLI", "산업재", "sector"),
    ("XLB", "소재", "sector"),
    ("XLRE", "부동산", "sector"),
    ("XLU", "유틸리티", "sector"),
    # 주요 종목 & 레버리지 ETF
    ("NVDA", "엔비디아", "semi"),
    ("AMD", "AMD", "semi"),
    ("AVGO", "브로드컴", "semi"),
    ("MU", "마이크론", "semi"),
    ("GOOGL", "알파벳", "tech"),
    ("MSFT", "마이크로소프트", "tech"),
    ("AAPL", "애플", "tech"),
    ("META", "메타", "tech"),
    ("ORCL", "오라클", "tech"),
    ("TSLA", "테슬라", "tech"),
    ("TQQQ", "나스닥 3배 ETF", "etf"),
    ("SOXL", "반도체 3배 ETF", "etf"),
    ("QQQ", "나스닥100 ETF", "etf"),
    ("SOXX", "반도체 ETF", "etf"),
]

DEFENSIVE_SECTORS = {"XLP", "XLV", "XLRE", "XLU"}


def calc_rsi(series, period=14):
    delta = series.diff()
    gain = delta.clip(lower=0).rolling(period).mean()
    loss = (-delta.clip(upper=0)).rolling(period).mean()
    rs = gain / loss.replace(0, pd.NA)
    rsi = 100 - (100 / (1 + rs))
    valid = rsi.dropna()
    return round(float(valid.iloc[-1]), 2) if not valid.empty else 50.0


def compress_history(close_series, is_bond=False):
    """최근 3년은 일봉, 3년 이전~최초 시작일은 주봉으로 압축해 전 기간 스크롤 지원"""
    s = close_series.dropna()
    if s.empty:
        return []
    s.index = pd.to_datetime(s.index).tz_localize(None)
    s = s[~s.index.duplicated(keep="last")].sort_index()
    if is_bond:
        s = s.apply(lambda v: v / 10.0 if v > 25 else v)

    cutoff = s.index[-1] - pd.Timedelta(days=365 * 3)
    old = s[s.index < cutoff].resample("W-FRI").last().dropna()
    recent = s[s.index >= cutoff]
    combined = pd.concat([old, recent])
    combined = combined[~combined.index.duplicated(keep="last")].sort_index()
    return [[idx.strftime("%Y-%m-%d"), round(float(val), 2)] for idx, val in combined.items()]


def fetch_assets():
    meta = {}
    history = {}
    trade_date = ""
    spx_ma200, spx_ma_gap, spx_rsi = 0.0, 0.0, 50.0

    for sym, name, cat in ASSETS:
        try:
            df = yf.Ticker(sym).history(period="max", auto_adjust=True)
            if df.empty or "Close" not in df:
                continue
            s = df["Close"].dropna()
            s.index = pd.to_datetime(s.index).tz_localize(None)
            s = s[~s.index.duplicated(keep="last")].sort_index()
            is_bond = cat == "bond"
            if is_bond:
                s = s.apply(lambda v: v / 10.0 if v > 25 else v)
            if len(s) < 2:
                continue

            last = float(s.iloc[-1])
            prev = float(s.iloc[-2])
            diff = last - prev
            pct = (diff / prev) * 100 if prev else 0.0
            wk = ((last / float(s.iloc[-6])) - 1) * 100 if len(s) >= 6 else pct

            cur_year = s.index[-1].year
            prev_yr = s[s.index.year < cur_year]
            ytd_base = float(prev_yr.iloc[-1]) if not prev_yr.empty else float(s.iloc[0])
            ytd = ((last / ytd_base) - 1) * 100 if ytd_base else 0.0

            ma200 = round(float(s.rolling(200).mean().iloc[-1]), 2) if len(s) >= 200 else 0.0
            rsi14 = calc_rsi(s)

            if sym == "^GSPC":
                trade_date = s.index[-1].strftime("%Y-%m-%d")
                spx_ma200 = ma200
                spx_ma_gap = round(((last / ma200) - 1) * 100, 2) if ma200 else 0.0
                spx_rsi = rsi14

            meta[sym] = {
                "ticker": sym,
                "name": name,
                "cat": cat,
                "defensive": sym in DEFENSIVE_SECTORS,
                "last": round(last, 2),
                "diff": round(diff, 2),
                "pct": round(pct, 2),
                "wk": round(wk, 2),
                "ytd": round(ytd, 2),
                "ma200": ma200,
                "rsi": rsi14,
                "since": s.index[0].strftime("%Y-%m-%d"),
            }
            history[sym] = compress_history(s, is_bond=is_bond)
        except Exception as e:
            print(f"[WARN] Failed {sym}: {e}")

    return meta, history, trade_date, spx_ma200, spx_ma_gap, spx_rsi


def fetch_treasury(meta):
    year = datetime.now().year
    url = (
        f"https://home.treasury.gov/resource-center/data-chart-center/"
        f"interest-rates/daily-treasury-rates.csv/{year}/all"
        f"?type=daily_treasury_yield_curve&field_tdr_date_value={year}&page&_format=csv"
    )
    cols = ["1 Mo", "3 Mo", "1 Yr", "2 Yr", "5 Yr", "10 Yr", "30 Yr"]
    labels = ["1M", "3M", "1Y", "2Y", "5Y", "10Y", "30Y"]
    try:
        df = pd.read_csv(url).dropna(subset=["10 Yr", "2 Yr"]).head(7).iloc[::-1]
        dates, curves = [], {}
        for _, row in df.iterrows():
            d = str(row["Date"])[:5]
            vals = [round(float(row[c]), 2) if pd.notna(row[c]) else 0.0 for c in cols]
            dates.append(d)
            curves[d] = vals
        latest = curves[dates[-1]]
        return {
            "dates": dates,
            "maturities": labels,
            "curves": curves,
            "y10": latest[5],
            "y2": latest[3],
            "y3m": latest[1],
            "spread_10_2": round((latest[5] - latest[3]) * 100),
            "spread_10_3m": round((latest[5] - latest[1]) * 100),
        }
    except Exception:
        y10 = meta.get("^TNX", {}).get("last", 4.5)
        y30 = meta.get("^TYX", {}).get("last", 4.8)
        y5 = meta.get("^FVX", {}).get("last", 4.3)
        y3m = meta.get("^IRX", {}).get("last", 4.2)
        d = datetime.now().strftime("%m/%d")
        vals = [y3m, y3m, y3m, y5, y5, y10, y30]
        return {
            "dates": [d],
            "maturities": labels,
            "curves": {d: vals},
            "y10": y10,
            "y2": y5,
            "y3m": y3m,
            "spread_10_2": round((y10 - y5) * 100),
            "spread_10_3m": round((y10 - y3m) * 100),
        }


def fetch_fear_greed():
    try:
        r = requests.get(
            "https://production.dataviz.cnn.io/index/fearandgreed/graphdata",
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=12,
        )
        js = r.json()
        fg = js["fear_and_greed"]
        hist = []
        seen = set()
        for pt in js.get("fear_and_greed_historical", {}).get("data", []):
            dt = datetime.fromtimestamp(pt["x"] / 1000, tz=timezone.utc).strftime("%Y-%m-%d")
            if dt not in seen:
                seen.add(dt)
                hist.append([dt, round(float(pt["y"]), 1)])
        hist.sort(key=lambda x: x[0])
        return {"score": round(float(fg["score"])), "rating": fg["rating"].title(), "history": hist}
    except Exception:
        return {"score": 50, "rating": "Neutral", "history": []}


def fetch_news_headlines(limit=18):
    feeds = [
        ("CNBC", "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=15839069"),
        ("GoogleNews", "https://news.google.com/rss/search?q=US+stock+market+S%26P+500+Nasdaq+Treasury+when:1d&hl=en-US&gl=US&ceid=US:en"),
        ("Yahoo", "https://finance.yahoo.com/news/rssindex"),
    ]
    headlines = []
    seen = set()
    for src, url in feeds:
        try:
            res = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
            root = ET.fromstring(res.content)
            for item in root.findall(".//item"):
                title = (item.findtext("title") or "").strip()
                link = (item.findtext("link") or "").strip()
                if title and title not in seen:
                    seen.add(title)
                    headlines.append({"source": src, "title": title, "link": link})
                if len(headlines) >= limit:
                    return headlines
        except Exception as e:
            print(f"[WARN] RSS failed {src}: {e}")
    return headlines


def generate_ai_analysis(trade_date, meta, treasury, fg, spx_ma200, spx_ma_gap, spx_rsi, headlines):
    fallback = {
        "ai_enabled": False,
        "model": "none",
        "headline": f"{trade_date} 미 정규장 마감: S&P 500 {meta.get('^GSPC', {}).get('pct', 0):+.2f}%, 나스닥 {meta.get('^IXIC', {}).get('pct', 0):+.2f}%, SOX {meta.get('^SOX', {}).get('pct', 0):+.2f}%",
        "drivers": [
            {"title": "AI 해설 대기 중", "detail": "GitHub Settings → Secrets에 GEMINI_API_KEY를 등록하면 매일 RSS 뉴스와 확정 데이터를 교차 분석한 한국어 시황 해설이 자동 생성됩니다.", "type": "warn"}
        ],
        "calendar": [
            {"date": "주간 체크", "event": "미국 주요 거시지표(CPI/PPI/소매판매/고용)", "importance": "높음", "note": "GEMINI_API_KEY 연동 시 최신 일정이 자동 업데이트됩니다."}
        ],
        "scenarios": [
            {"title": "강세 시나리오", "prob": "35%", "trigger": f"S&P 500 200일선({spx_ma200:,.2f}) 지지 및 VIX 안정", "points": ["기술·반도체 중심 추세 추종", "국채 10년물 금리 안정 여부 확인"]},
            {"title": "중립·혼조 시나리오", "prob": "40%", "trigger": "거시지표 대기 속 섹터 순환매 지속", "points": ["박스권 지지/저항선 분할 대응", "실적 확실한 대형주 중심 선별"]},
            {"title": "경계 시나리오", "prob": "25%", "trigger": "미 국채 10년물 급등 또는 VIX 25 돌파", "points": ["3배 레버리지(TQQQ/SOXL) 변동성 끌림 주의", "현금 비중 확보 및 손절선 준수"]},
        ],
        "stock_notes": {},
    }

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return fallback

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        snapshot = {
            "trade_date": trade_date,
            "indices": {k: {"last": v["last"], "pct": v["pct"], "wk": v["wk"]} for k, v in meta.items() if v["cat"] == "index"},
            "sectors": sorted([{"name": v["name"], "ticker": k, "pct": v["pct"]} for k, v in meta.items() if v["cat"] == "sector"], key=lambda x: x["pct"], reverse=True),
            "stocks": {k: {"last": v["last"], "pct": v["pct"]} for k, v in meta.items() if v["cat"] in ("semi", "tech", "etf")},
            "treasury": {"10Y": treasury["y10"], "2Y": treasury["y2"], "spread_10_2_bp": treasury["spread_10_2"]},
            "fear_greed": {"score": fg["score"], "rating": fg["rating"]},
            "spx_tech": {"ma200": spx_ma200, "ma200_gap_pct": spx_ma_gap, "rsi14": spx_rsi},
            "news_headlines": [h["title"] for h in headlines],
        }

        prompt = f"""
당신은 미국 증시 전문 애널리스트입니다. 아래 제공된 확정 마감 데이터와 최신 RSS 뉴스 헤드라인만 근거로 한국어 JSON 보고서를 작성하세요.
제공되지 않은 숫자를 지어내지 마세요.

[데이터]
{json.dumps(snapshot, ensure_ascii=False)}

반드시 아래 JSON 스키마만 출력하세요:
{{
  "headline": "당일 시장을 관통하는 핵심 한 줄 요약 (50자 내외)",
  "drivers": [
    {{"title": "핵심 원인 제목 1", "detail": "구체적 수치와 뉴스를 연결한 2~3문장 해설", "type": "up|down|warn"}},
    {{"title": "핵심 원인 제목 2", "detail": "...", "type": "up|down|warn"}},
    {{"title": "핵심 원인 제목 3", "detail": "...", "type": "up|down|warn"}},
    {{"title": "핵심 원인 제목 4", "detail": "...", "type": "up|down|warn"}}
  ],
  "calendar": [
    {{"date": "MM/DD (요일)", "event": "향후 1~2주 내 핵심 경제지표/FOMC/실적 일정", "importance": "높음|중간", "note": "시장 관전 포인트"}}
  ],
  "scenarios": [
    {{"title": "시나리오 A: 강세", "prob": "30%", "trigger": "발동 조건", "points": ["관전 포인트 1", "대응 전략 2"]}},
    {{"title": "시나리오 B: 혼조", "prob": "45%", "trigger": "발동 조건", "points": ["관전 포인트 1", "대응 전략 2"]}},
    {{"title": "시나리오 C: 경계", "prob": "25%", "trigger": "발동 조건", "points": ["관전 포인트 1", "대응 전략 2"]}}
  ],
  "stock_notes": {{
    "NVDA": "한 줄 요약", "AMD": "한 줄 요약", "AVGO": "한 줄 요약", "MU": "한 줄 요약",
    "GOOGL": "한 줄 요약", "MSFT": "한 줄 요약", "AAPL": "한 줄 요약", "META": "한 줄 요약",
    "ORCL": "한 줄 요약", "TSLA": "한 줄 요약", "TQQQ": "한 줄 요약", "SOXL": "한 줄 요약"
  }}
}}
"""
        for model_id in ["gemini-3.8-flash", "gemini-2.5-flash-lite", "gemini-4-hydrogen"]:
            try:
                resp = client.models.generate_content(
                    model=model_id,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        temperature=0.3,
                    ),
                )
                parsed = json.loads(resp.text)
                parsed["ai_enabled"] = True
                parsed["model"] = model_id
                print(f"[INFO] AI commentary generated via {model_id}")
                return parsed
            except Exception as me:
                print(f"[WARN] Model {model_id} failed: {me}")
    except Exception as e:
        print(f"[WARN] Gemini SDK error: {e}")

    return fallback


def evaluate_and_notify(trade_date, meta, treasury, fg, spx_ma_gap, spx_rsi, ai):
    alerts_cfg = {"send_daily_briefing": True, "dashboard_url": "", "rules": []}
    if os.path.exists("alerts.json"):
        try:
            with open("alerts.json", "r", encoding="utf-8") as f:
                alerts_cfg = json.load(f)
        except Exception as e:
            print(f"[WARN] alerts.json parse error: {e}")

    metric_values = {k: v["last"] for k, v in meta.items()}
    metric_values.update({
        "US10Y": treasury["y10"],
        "US2Y": treasury["y2"],
        "SPREAD_10_2": treasury["spread_10_2"],
        "VIX": meta.get("^VIX", {}).get("last", 0),
        "FEAR_GREED": fg["score"],
        "SPX_MA200_GAP": spx_ma_gap,
        "SPX_RSI": spx_rsi,
    })

    triggered = []
    for r in alerts_cfg.get("rules", []):
        tgt = r.get("target")
        val = metric_values.get(tgt)
        if val is None:
            continue
        op = r.get("op", "<=")
        th = float(r.get("value", 0))
        hit = (val <= th) if op == "<=" else (val >= th)
        if hit:
            triggered.append({**r, "current": val})

    # 푸시 메시지 조립
    spx = meta.get("^GSPC", {})
    ixic = meta.get("^IXIC", {})
    sox = meta.get("^SOX", {})
    lines = [
        f"[{trade_date} 마감] {ai.get('headline', '')}",
        f"S&P {spx.get('last',0):,.2f} ({spx.get('pct',0):+.2f}%) | 나스닥 {ixic.get('pct',0):+.2f}% | SOX {sox.get('pct',0):+.2f}%",
        f"10Y {treasury['y10']:.2f}% | VIX {metric_values['VIX']:.2f} | 공포탐욕 {fg['score']}",
    ]
    if triggered:
        lines.append("")
        lines.append(f"🚨 알림 발동 ({len(triggered)}건):")
        for t in triggered:
            lines.append(f"- [{t.get('tag','알림')}] {t['target']} 현재 {t['current']} ({t['op']} {t['value']}) · {t.get('memo','')}")
    if alerts_cfg.get("dashboard_url"):
        lines.append(f"\n대시보드: {alerts_cfg['dashboard_url']}")

    msg = "\n".join(lines)
    should_send = bool(triggered) or alerts_cfg.get("send_daily_briefing", False)

    # 1) ntfy.sh 푸시 (무료 앱)
    ntfy_topic = os.environ.get("NTFY_TOPIC", "").strip()
    if ntfy_topic and should_send:
        try:
            title = f"US Market ALERT ({len(triggered)})" if triggered else f"US Market Daily ({trade_date})"
            requests.post(
                f"https://ntfy.sh/{ntfy_topic}",
                data=msg.encode("utf-8"),
                headers={
                    "Title": title,
                    "Priority": "high" if triggered else "default",
                    "Click": alerts_cfg.get("dashboard_url", ""),
                },
                timeout=10,
            )
            print("[INFO] ntfy push sent")
        except Exception as e:
            print(f"[WARN] ntfy failed: {e}")

    # 2) Telegram 봇 푸시 (선택)
    tg_token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    tg_chat = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if tg_token and tg_chat and should_send:
        try:
            requests.post(
                f"https://api.telegram.org/bot{tg_token}/sendMessage",
                json={"chat_id": tg_chat, "text": msg},
                timeout=10,
            )
            print("[INFO] Telegram push sent")
        except Exception as e:
            print(f"[WARN] Telegram failed: {e}")

    return alerts_cfg.get("rules", []), triggered


def main():
    meta, history, trade_date, spx_ma200, spx_ma_gap, spx_rsi = fetch_assets()
    treasury = fetch_treasury(meta)
    fg = fetch_fear_greed()
    if fg["history"]:
        history["CNN_FG"] = fg["history"]
    headlines = fetch_news_headlines()
    ai = generate_ai_analysis(trade_date, meta, treasury, fg, spx_ma200, spx_ma_gap, spx_rsi, headlines)
    default_rules, triggered = evaluate_and_notify(trade_date, meta, treasury, fg, spx_ma_gap, spx_rsi, ai)

    payload = {
        "updated_kst": NOW_KST,
        "trade_date": trade_date or datetime.now().strftime("%Y-%m-%d"),
        "meta": meta,
        "history": history,
        "spx_ma200": spx_ma200,
        "spx_ma_gap": spx_ma_gap,
        "spx_rsi": spx_rsi,
        "treasury": treasury,
        "fg": {"score": fg["score"], "rating": fg["rating"]},
        "news": headlines[:10],
        "ai": ai,
        "default_alerts": default_rules,
        "triggered_server": triggered,
    }
    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
    print("data.json generated:", payload["trade_date"])


if __name__ == "__main__":
    main()
