import json
import os
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
import pandas as pd
import requests
import yfinance as yf

KST = timezone(timedelta(hours=9))
NOW_KST = datetime.now(KST).strftime("%Y-%m-%d %H:%M KST")

ASSETS = [
    # 1. 주요 지수 (12)
    ("^GSPC", "S&P 500", "index"),
    ("^IXIC", "나스닥 종합", "index"),
    ("^NDX", "나스닥 100", "index"),
    ("^DJI", "다우존스", "index"),
    ("^RUT", "러셀 2000", "index"),
    ("^SOX", "필라델피아 반도체", "index"),
    ("^KS11", "코스피(KOSPI)", "index"),
    ("^KQ11", "코스닥(KOSDAQ)", "index"),
    ("^N225", "일본 닛케이225", "index"),
    ("^HSI", "홍콩 항셍", "index"),
    ("^GDAXI", "독일 DAX", "index"),
    ("^FTSE", "영국 FTSE100", "index"),

    # 2. 공포·변동성·국채·달러 (9)
    ("^VIX", "VIX 공포지수", "macro"),
    ("^VXN", "나스닥 VXN 변동성", "macro"),
    ("VIXY", "VIX 단기선물 ETF", "macro"),
    ("UVXY", "VIX 1.5배 ETF", "macro"),
    ("^TNX", "미 국채 10년물", "bond"),
    ("^TYX", "미 국채 30년물", "bond"),
    ("^FVX", "미 국채 5년물", "bond"),
    ("^IRX", "미 국채 3개월물", "bond"),
    ("DX-Y.NYB", "달러 인덱스(DXY)", "macro"),

    # 3. 환율·원자재·크립토 (9)
    ("KRW=X", "원/달러 환율", "macro"),
    ("JPY=X", "엔/달러 환율", "macro"),
    ("GC=F", "금 선물 (Gold)", "macro"),
    ("SI=F", "은 선물 (Silver)", "macro"),
    ("CL=F", "WTI 원유 선물", "macro"),
    ("HG=F", "구리 선물 (Copper)", "macro"),
    ("NG=F", "천연가스 선물", "macro"),
    ("BTC-USD", "비트코인 (BTC)", "macro"),
    ("ETH-USD", "이더리움 (ETH)", "macro"),

    # 4. S&P 500 11개 섹터 ETF (11)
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

    # 5. 미국 대표·레버리지·배당·채권 ETF (18)
    ("SPY", "S&P 500 ETF", "etf"),
    ("QQQ", "나스닥100 ETF", "etf"),
    ("QQQM", "나스닥100 미니 ETF", "etf"),
    ("DIA", "다우존스 ETF", "etf"),
    ("IWM", "러셀2000 ETF", "etf"),
    ("SOXX", "반도체 ETF", "etf"),
    ("SMH", "반도체 대형주 ETF", "etf"),
    ("TQQQ", "나스닥100 3배 ETF", "etf"),
    ("SQQQ", "나스닥100 -3배 인버스", "etf"),
    ("SOXL", "반도체 3배 ETF", "etf"),
    ("SOXS", "반도체 -3배 인버스", "etf"),
    ("UPRO", "S&P500 3배 ETF", "etf"),
    ("QLD", "나스닥100 2배 ETF", "etf"),
    ("USD", "반도체 2배 ETF", "etf"),
    ("SCHD", "미국 배당성장 ETF", "etf"),
    ("JEPI", "커버드콜 고배당 ETF", "etf"),
    ("TLT", "미 국채 20년+ ETF", "etf"),
    ("TMF", "미 국채 20년+ 3배 ETF", "etf"),
    ("GLD", "금 현물 ETF", "etf"),

    # 6. 미국 빅테크·AI·소프트웨어 (20)
    ("NVDA", "엔비디아", "us_semi"),
    ("AAPL", "애플", "us_tech"),
    ("MSFT", "마이크로소프트", "us_tech"),
    ("GOOGL", "알파벳(구글)", "us_tech"),
    ("AMZN", "아마존", "us_tech"),
    ("META", "메타", "us_tech"),
    ("TSLA", "테슬라", "us_tech"),
    ("ORCL", "오라클", "us_tech"),
    ("PLTR", "팔란티어", "us_tech"),
    ("NFLX", "넷플릭스", "us_tech"),
    ("CRM", "세일즈포스", "us_tech"),
    ("ADBE", "어도비", "us_tech"),
    ("NOW", "서비스나우", "us_tech"),
    ("CRWD", "크라우드스트라이크", "us_tech"),
    ("PANW", "팔로알토네트웍스", "us_tech"),
    ("NET", "클라우드플레어", "us_tech"),
    ("SNOW", "스노우플레이크", "us_tech"),
    ("IBM", "IBM", "us_tech"),
    ("APP", "앱러빈", "us_tech"),
    ("UBER", "우버", "us_tech"),

    # 7. 미국 반도체·인프라 (13)
    ("AMD", "AMD", "us_semi"),
    ("AVGO", "브로드컴", "us_semi"),
    ("MU", "마이크론", "us_semi"),
    ("TSM", "TSMC ADR", "us_semi"),
    ("ASML", "ASML", "us_semi"),
    ("INTC", "인텔", "us_semi"),
    ("QCOM", "퀄컴", "us_semi"),
    ("ARM", "ARM", "us_semi"),
    ("AMAT", "어플라이드머티리얼즈", "us_semi"),
    ("LRCX", "램리서치", "us_semi"),
    ("KLAC", "KLA", "us_semi"),
    ("TXN", "텍사스인스트루먼트", "us_semi"),
    ("MRVL", "마벨테크놀로지", "us_semi"),

    # 8. 미국 금융·헬스·소비·에너지·방산·전력·크립토주 (18)
    ("BRK-B", "버크셔해서웨이 B", "us_etc"),
    ("JPM", "JP모건", "us_etc"),
    ("GS", "골드만삭스", "us_etc"),
    ("V", "비자", "us_etc"),
    ("MA", "마스터카드", "us_etc"),
    ("LLY", "일라이릴리", "us_etc"),
    ("UNH", "유나이티드헬스", "us_etc"),
    ("JNJ", "존슨앤드존슨", "us_etc"),
    ("WMT", "월마트", "us_etc"),
    ("COST", "코스트코", "us_etc"),
    ("XOM", "엑슨모빌", "us_etc"),
    ("CVX", "셰브론", "us_etc"),
    ("LMT", "록히드마틴", "us_etc"),
    ("BA", "보잉", "us_etc"),
    ("GE", "GE 에어로스페이스", "us_etc"),
    ("VST", "비스트라 에너지", "us_etc"),
    ("CEG", "콘스텔레이션 에너지", "us_etc"),
    ("COIN", "코인베이스", "us_etc"),

    # 9. 한국 코스피·코스닥 핵심 대표주 (24)
    ("005930.KS", "삼성전자", "kr"),
    ("000660.KS", "SK하이닉스", "kr"),
    ("042700.KS", "한미반도체", "kr"),
    ("373220.KS", "LG에너지솔루션", "kr"),
    ("207940.KS", "삼성바이오로직스", "kr"),
    ("005380.KS", "현대차", "kr"),
    ("000270.KS", "기아", "kr"),
    ("068270.KS", "셀트리온", "kr"),
    ("105560.KS", "KB금융", "kr"),
    ("055550.KS", "신한지주", "kr"),
    ("035420.KS", "NAVER", "kr"),
    ("035720.KS", "카카오", "kr"),
    ("005490.KS", "POSCO홀딩스", "kr"),
    ("006400.KS", "삼성SDI", "kr"),
    ("051910.KS", "LG화학", "kr"),
    ("028260.KS", "삼성물산", "kr"),
    ("012330.KS", "현대모비스", "kr"),
    ("012450.KS", "한화에어로스페이스", "kr"),
    ("329180.KS", "HD현대중공업", "kr"),
    ("267260.KS", "HD현대일렉트릭", "kr"),
    ("034020.KS", "두산에너빌리티", "kr"),
    ("259960.KS", "크래프톤", "kr"),
    ("196170.KQ", "알테오젠", "kr"),
    ("247540.KQ", "에코프로비엠", "kr"),
]

# watchlist.json에 사용자가 추가한 종목 자동 병합
if os.path.exists("watchlist.json"):
    try:
        with open("watchlist.json", "r", encoding="utf-8") as _f:
            _existing = {a[0] for a in ASSETS}
            for _w in json.load(_f):
                if _w["ticker"] not in _existing:
                    ASSETS.append((_w["ticker"], _w["name"], _w.get("cat", "us_etc")))
                    _existing.add(_w["ticker"])
    except Exception as _e:
        print(f"[WARN] watchlist.json error: {_e}")

DEFENSIVE_SECTORS = {"XLP", "XLV", "XLRE", "XLU"}


def safe_filename(sym):
    return "s_" + re.sub(r"[^A-Za-z0-9]", "_", sym)


def calc_rsi(series, period=14):
    delta = series.diff()
    gain = delta.clip(lower=0).rolling(period).mean()
    loss = (-delta.clip(upper=0)).rolling(period).mean()
    rs = gain / loss.replace(0, pd.NA)
    rsi = 100 - (100 / (1 + rs))
    valid = rsi.dropna()
    return round(float(valid.iloc[-1]), 2) if not valid.empty else 50.0


def extract_ticker_df(raw_df, sym, total_in_chunk):
    if raw_df is None or raw_df.empty:
        return pd.DataFrame()
    if total_in_chunk == 1 and not isinstance(raw_df.columns, pd.MultiIndex):
        return raw_df
    if isinstance(raw_df.columns, pd.MultiIndex) and sym in raw_df.columns.get_level_values(0):
        return raw_df[sym]
    return pd.DataFrame()


def fetch_all_assets():
    os.makedirs("history", exist_ok=True)
    meta = {}
    trade_date = ""
    spx_ma200, spx_ma_gap, spx_rsi = 0.0, 0.0, 50.0

    chunk_size = 25
    for i in range(0, len(ASSETS), chunk_size):
        chunk = ASSETS[i : i + chunk_size]
        syms = [c[0] for c in chunk]
        try:
            raw = yf.download(
                syms,
                period="max",
                group_by="ticker",
                auto_adjust=True,
                threads=True,
                progress=False,
            )
        except Exception as e:
            print(f"[WARN] Batch download failed ({i}): {e}")
            continue

        for sym, name, cat in chunk:
            try:
                df = extract_ticker_df(raw, sym, len(syms))
                if df.empty or "Close" not in df:
                    continue
                df = df.dropna(subset=["Close"]).copy()
                if len(df) < 2:
                    continue
                df.index = pd.to_datetime(df.index).tz_localize(None)
                df = df[~df.index.duplicated(keep="last")].sort_index()

                is_bond = cat == "bond"
                is_kr = cat == "kr"
                for col in ["Open", "High", "Low", "Close"]:
                    if col not in df:
                        df[col] = df["Close"]
                    df[col] = df[col].fillna(df["Close"])
                    if is_bond:
                        df[col] = df[col].apply(lambda v: v / 10.0 if v > 25 else v)

                close_s = df["Close"]
                last = float(close_s.iloc[-1])
                prev = float(close_s.iloc[-2])
                diff = last - prev
                pct = (diff / prev) * 100 if prev else 0.0
                wk = ((last / float(close_s.iloc[-6])) - 1) * 100 if len(close_s) >= 6 else pct

                cur_yr = close_s.index[-1].year
                prev_yr = close_s[close_s.index.year < cur_yr]
                ytd_base = float(prev_yr.iloc[-1]) if not prev_yr.empty else float(close_s.iloc[0])
                ytd = ((last / ytd_base) - 1) * 100 if ytd_base else 0.0

                ma200 = round(float(close_s.rolling(200).mean().iloc[-1]), 2) if len(close_s) >= 200 else 0.0
                rsi14 = calc_rsi(close_s)

                if sym == "^GSPC":
                    trade_date = close_s.index[-1].strftime("%Y-%m-%d")
                    spx_ma200 = ma200
                    spx_ma_gap = round(((last / ma200) - 1) * 100, 2) if ma200 else 0.0
                    spx_rsi = rsi14

                # 종목별 전체 일봉 OHLC 저장 (일/주/월/연봉 + MA5~600 계산용)
                dec = 0 if is_kr else 2
                rows = [
                    [
                        idx.strftime("%Y-%m-%d"),
                        round(float(r["Open"]), dec),
                        round(float(r["High"]), dec),
                        round(float(r["Low"]), dec),
                        round(float(r["Close"]), dec),
                    ]
                    for idx, r in df.iterrows()
                ]
                fname = f"history/{safe_filename(sym)}.json"
                with open(fname, "w", encoding="utf-8") as hf:
                    json.dump(rows, hf, separators=(",", ":"))

                meta[sym] = {
                    "ticker": sym,
                    "name": name,
                    "cat": cat,
                    "defensive": sym in DEFENSIVE_SECTORS,
                    "last": round(last, dec),
                    "diff": round(diff, dec),
                    "pct": round(pct, 2),
                    "wk": round(wk, 2),
                    "ytd": round(ytd, 2),
                    "ma200": ma200,
                    "rsi": rsi14,
                    "since": close_s.index[0].strftime("%Y-%m-%d"),
                    "bars": len(rows),
                    "file": fname,
                }
            except Exception as e:
                print(f"[WARN] Symbol {sym} failed: {e}")

    print(f"[INFO] Collected {len(meta)} symbols")
    return meta, trade_date, spx_ma200, spx_ma_gap, spx_rsi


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
    """CNN 공포·탐욕 지수(0~100) 실측 데이터 누적 (2011 공개 아카이브 + CNN 공식 API)"""
    os.makedirs("history", exist_ok=True)
    fg_file = "history/CNN_FG.json"
    by_date = {}

    # 1) 기존 저장소 누적 캐시 로드
    if os.path.exists(fg_file):
        try:
            with open(fg_file, "r", encoding="utf-8") as f:
                for row in json.load(f):
                    by_date[row[0]] = float(row[-1])
        except Exception:
            pass

    # 2) 2011~2023 공개 CNN 실측 아카이브 CSV 병합 (최초 1회 대량 보충)
    if len(by_date) < 2000:
        archive_urls = [
            "https://raw.githubusercontent.com/whit3rabbit/fear-greed-data/main/fear-greed-2011-2023.csv",
        ]
        for aurl in archive_urls:
            try:
                adf = pd.read_csv(aurl)
                dcol = [c for c in adf.columns if "date" in c.lower()][0]
                vcol = [c for c in adf.columns if "fear" in c.lower() or "greed" in c.lower() or "value" in c.lower()][0]
                for _, r in adf.dropna(subset=[dcol, vcol]).iterrows():
                    dt = pd.to_datetime(r[dcol]).strftime("%Y-%m-%d")
                    val = round(float(r[vcol]), 1)
                    if 0 <= val <= 100:
                        by_date[dt] = val
                print(f"[INFO] Loaded CNN F&G archive ({len(by_date)} days)")
                break
            except Exception as e:
                print(f"[WARN] F&G archive skipped: {e}")

    # 3) CNN 공식 API (2020-09-19 이후 최신 실측치 + 오늘 점수)
    score, rating = 50.0, "Neutral"
    prev_info = {}
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    for api_url in [
        "https://production.dataviz.cnn.io/index/fearandgreed/graphdata/2020-09-19",
        "https://production.dataviz.cnn.io/index/fearandgreed/graphdata",
    ]:
        try:
            r = requests.get(api_url, headers=headers, timeout=15)
            if r.status_code != 200:
                continue
            js = r.json()
            fg = js.get("fear_and_greed", {})
            score = round(float(fg.get("score", score)), 1)
            rating = str(fg.get("rating", rating)).title()
            prev_info = {
                "prev_close": round(float(fg.get("previous_close", score)), 1),
                "prev_week": round(float(fg.get("previous_1_week", score)), 1),
                "prev_month": round(float(fg.get("previous_1_month", score)), 1),
                "prev_year": round(float(fg.get("previous_1_year", score)), 1),
            }
            for pt in js.get("fear_and_greed_historical", {}).get("data", []):
                dt = datetime.fromtimestamp(pt["x"] / 1000, tz=timezone.utc).strftime("%Y-%m-%d")
                by_date[dt] = round(float(pt["y"]), 1)
            break
        except Exception as e:
            print(f"[WARN] CNN F&G API failed ({api_url}): {e}")

    sorted_dates = sorted(by_date.keys())
    if sorted_dates:
        # [date, o, h, l, c] 형식으로 저장해 일/주/월/연봉 + MA5~600 엔진과 100% 호환
        rows = [[d, by_date[d], by_date[d], by_date[d], by_date[d]] for d in sorted_dates]
        with open(fg_file, "w", encoding="utf-8") as f:
            json.dump(rows, f, separators=(",", ":"))
        if score == 50.0 and rating == "Neutral":
            score = by_date[sorted_dates[-1]]

    return {
        "score": round(score),
        "score_exact": score,
        "rating": rating,
        "since": sorted_dates[0] if sorted_dates else "",
        "count": len(sorted_dates),
        "file": fg_file,
        **prev_info,
    }


def fetch_news_headlines(limit=18):
    feeds = [
        ("CNBC", "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=15839069"),
        ("GoogleNews", "https://news.google.com/rss/search?q=US+stock+market+S%26P+500+Nasdaq+Treasury+when:1d&hl=en-US&gl=US&ceid=US:en"),
        ("Yahoo", "https://finance.yahoo.com/news/rssindex"),
    ]
    headlines, seen = [], set()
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
        "headline": f"{trade_date} 마감: S&P 500 {meta.get('^GSPC', {}).get('pct', 0):+.2f}%, 나스닥 {meta.get('^IXIC', {}).get('pct', 0):+.2f}%, SOX {meta.get('^SOX', {}).get('pct', 0):+.2f}%",
        "drivers": [
            {"title": "AI 해설 안내", "detail": "GitHub Secrets에 GEMINI_API_KEY를 등록하면 매일 뉴스와 확정 종가를 교차 분석한 한국어 해설이 자동 생성됩니다.", "type": "warn"}
        ],
        "calendar": [
            {"date": "주간 체크", "event": "미국 주요 거시지표(CPI/PPI/소매판매/고용)", "importance": "높음", "note": "GEMINI_API_KEY 연동 시 자동 업데이트"}
        ],
        "scenarios": [
            {"title": "강세 시나리오", "prob": "35%", "trigger": f"S&P 500 200일선({spx_ma200:,.2f}) 상회 안착", "points": ["반도체·빅테크 추세 추종", "VIX 20 하향 안정 확인"]},
            {"title": "혼조 시나리오", "prob": "40%", "trigger": "거시지표 대기 속 섹터 순환매", "points": ["차트 수평선 지지/저항 분할 대응", "실적 대형주 선별"]},
            {"title": "경계 시나리오", "prob": "25%", "trigger": "국채 10년물 급등 또는 VIX 25 돌파", "points": ["TQQQ/SOXL 변동성 끌림 주의", "현금 비중 관리"]},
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
        key_stocks = ["NVDA", "AMD", "AVGO", "MU", "GOOGL", "MSFT", "AAPL", "META", "ORCL", "TSLA", "TQQQ", "SOXL", "005930.KS", "000660.KS", "042700.KS"]
        snapshot = {
            "trade_date": trade_date,
            "indices": {k: {"last": v["last"], "pct": v["pct"], "wk": v["wk"]} for k, v in meta.items() if v["cat"] == "index"},
            "sectors": sorted([{"name": v["name"], "ticker": k, "pct": v["pct"]} for k, v in meta.items() if v["cat"] == "sector"], key=lambda x: x["pct"], reverse=True),
            "stocks": {k: {"last": meta[k]["last"], "pct": meta[k]["pct"]} for k in key_stocks if k in meta},
            "treasury": {"10Y": treasury["y10"], "2Y": treasury["y2"], "spread_10_2_bp": treasury["spread_10_2"]},
            "fear_greed": {"score": fg["score"], "rating": fg["rating"]},
            "spx_tech": {"ma200": spx_ma200, "ma200_gap_pct": spx_ma_gap, "rsi14": spx_rsi},
            "news_headlines": [h["title"] for h in headlines],
        }

        prompt = f"""
당신은 미국·글로벌 증시 전문 애널리스트입니다. 아래 제공된 확정 마감 데이터와 RSS 뉴스 헤드라인만 근거로 한국어 JSON 보고서를 작성하세요. 없는 숫자를 지어내지 마세요.

[데이터]
{json.dumps(snapshot, ensure_ascii=False)}

JSON 스키마만 출력:
{{
  "headline": "당일 시장 핵심 한 줄 요약 (50자 내외)",
  "drivers": [
    {{"title": "원인 제목 1", "detail": "수치와 뉴스 연결 2~3문장", "type": "up|down|warn"}},
    {{"title": "원인 제목 2", "detail": "...", "type": "up|down|warn"}},
    {{"title": "원인 제목 3", "detail": "...", "type": "up|down|warn"}},
    {{"title": "원인 제목 4", "detail": "...", "type": "up|down|warn"}}
  ],
  "calendar": [
    {{"date": "MM/DD (요일)", "event": "향후 1~2주 핵심 일정", "importance": "높음|중간", "note": "관전 포인트"}}
  ],
  "scenarios": [
    {{"title": "시나리오 A: 강세", "prob": "30%", "trigger": "조건", "points": ["포인트1", "대응2"]}},
    {{"title": "시나리오 B: 혼조", "prob": "45%", "trigger": "조건", "points": ["포인트1", "대응2"]}},
    {{"title": "시나리오 C: 경계", "prob": "25%", "trigger": "조건", "points": ["포인트1", "대응2"]}}
  ],
  "stock_notes": {{
    "NVDA": "한 줄 요약", "AMD": "한 줄 요약", "AVGO": "한 줄 요약", "MU": "한 줄 요약",
    "GOOGL": "한 줄 요약", "MSFT": "한 줄 요약", "AAPL": "한 줄 요약", "META": "한 줄 요약",
    "TSLA": "한 줄 요약", "TQQQ": "한 줄 요약", "SOXL": "한 줄 요약", "005930.KS": "한 줄 요약"
  }}
}}
"""
        for model_id in ["gemini-3.8-flash", "gemini-2.5-flash-lite", "gemini-4-hydrogen"]:
            try:
                resp = client.models.generate_content(
                    model=model_id,
                    contents=prompt,
                    config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.3),
                )
                parsed = json.loads(resp.text)
                parsed["ai_enabled"] = True
                parsed["model"] = model_id
                return parsed
            except Exception as me:
                print(f"[WARN] Model {model_id} failed: {me}")
    except Exception as e:
        print(f"[WARN] Gemini error: {e}")

    return fallback


def evaluate_and_notify(trade_date, meta, treasury, fg, spx_ma_gap, spx_rsi, ai):
    alerts_cfg = {"send_daily_briefing": True, "dashboard_url": "", "rules": []}
    if os.path.exists("alerts.json"):
        try:
            with open("alerts.json", "r", encoding="utf-8") as f:
                alerts_cfg = json.load(f)
        except Exception:
            pass

    metric_values = {k: v["last"] for k, v in meta.items()}
    metric_values.update({
        "US10Y": treasury["y10"],
        "US2Y": treasury["y2"],
        "SPREAD_10_2": treasury["spread_10_2"],
        "VIX": meta.get("^VIX", {}).get("last", 0),
        "FEAR_GREED": fg["score"],
        "CNN_FG": fg["score"],
        "SPX_MA200_GAP": spx_ma_gap,
        "SPX_RSI": spx_rsi,
    })

    triggered = []
    for r in alerts_cfg.get("rules", []):
        tgt = r.get("target")
        val = metric_values.get(tgt)
        if val is None:
            continue
        op, th = r.get("op", "<="), float(r.get("value", 0))
        if (op == "<=" and val <= th) or (op == ">=" and val >= th):
            triggered.append({**r, "current": val})

    spx = meta.get("^GSPC", {})
    ixic = meta.get("^IXIC", {})
    sox = meta.get("^SOX", {})
    lines = [
        f"[{trade_date}] {ai.get('headline', '')}",
        f"S&P {spx.get('last',0):,.2f} ({spx.get('pct',0):+.2f}%) | 나스닥 {ixic.get('pct',0):+.2f}% | SOX {sox.get('pct',0):+.2f}%",
        f"10Y {treasury['y10']:.2f}% | VIX {metric_values['VIX']:.2f} | CNN공탐 {fg['score']} ({fg['rating']})",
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

    ntfy_topic = os.environ.get("NTFY_TOPIC", "").strip()
    if ntfy_topic and should_send:
        try:
            title = f"US Market ALERT ({len(triggered)})" if triggered else f"US Market Daily ({trade_date})"
            requests.post(
                f"https://ntfy.sh/{ntfy_topic}",
                data=msg.encode("utf-8"),
                headers={"Title": title, "Priority": "high" if triggered else "default", "Click": alerts_cfg.get("dashboard_url", "")},
                timeout=10,
            )
        except Exception as e:
            print(f"[WARN] ntfy failed: {e}")

    return alerts_cfg.get("rules", []), triggered


def main():
    meta, trade_date, spx_ma200, spx_ma_gap, spx_rsi = fetch_all_assets()
    treasury = fetch_treasury(meta)
    fg = fetch_fear_greed()
    headlines = fetch_news_headlines()
    ai = generate_ai_analysis(trade_date, meta, treasury, fg, spx_ma200, spx_ma_gap, spx_rsi, headlines)
    default_rules, triggered = evaluate_and_notify(trade_date, meta, treasury, fg, spx_ma_gap, spx_rsi, ai)

    payload = {
        "updated_kst": NOW_KST,
        "trade_date": trade_date or datetime.now().strftime("%Y-%m-%d"),
        "meta": meta,
        "spx_ma200": spx_ma200,
        "spx_ma_gap": spx_ma_gap,
        "spx_rsi": spx_rsi,
        "treasury": treasury,
        "fg": fg,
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
