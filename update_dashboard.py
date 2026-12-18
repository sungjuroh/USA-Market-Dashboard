import json
from datetime import datetime, timezone, timedelta
import requests
import pandas as pd
import yfinance as yf

KST = timezone(timedelta(hours=9))
NOW_KST = datetime.now(KST).strftime("%Y-%m-%d %H:%M KST")

def get_hist(symbol, period="1y"):
    df = yf.Ticker(symbol).history(period=period, auto_adjust=True)
    return df.dropna(subset=["Close"]) if not df.empty else pd.DataFrame()

def pct_change_last(df):
    if len(df) < 2:
        return 0.0, 0.0, 0.0
    last = float(df["Close"].iloc[-1])
    prev = float(df["Close"].iloc[-2])
    diff = last - prev
    pct = (diff / prev) * 100 if prev else 0.0
    return round(last, 2), round(diff, 2), round(pct, 2)

def calc_rsi(series, period=14):
    delta = series.diff()
    gain = delta.clip(lower=0).rolling(period).mean()
    loss = (-delta.clip(upper=0)).rolling(period).mean()
    rs = gain / loss.replace(0, pd.NA)
    rsi = 100 - (100 / (1 + rs))
    return round(float(rsi.iloc[-1]), 2) if not rsi.dropna().empty else 50.0

def fetch_treasury():
    year = datetime.now().year
    url = (
        f"https://home.treasury.gov/resource-center/data-chart-center/"
        f"interest-rates/daily-treasury-rates.csv/{year}/all"
        f"?type=daily_treasury_yield_curve&field_tdr_date_value={year}&page&_format=csv"
    )
    cols = ["1 Mo", "3 Mo", "1 Yr", "2 Yr", "5 Yr", "10 Yr", "30 Yr"]
    labels = ["1M", "3M", "1Y", "2Y", "5Y", "10Y", "30Y"]
    try:
        df = pd.read_csv(url)
        df = df.head(5).iloc[::-1]
        dates = [str(d)[:5] for d in df["Date"].tolist()]
        curves = {}
        for _, row in df.iterrows():
            d = str(row["Date"])[:5]
            curves[d] = [round(float(row[c]), 2) for c in cols]
        latest = curves[dates[-1]]
        return {"dates": dates, "maturities": labels, "curves": curves, "y10": latest[5], "y2": latest[3], "y3m": latest[1]}
    except Exception:
        tnx = pct_change_last(get_hist("^TNX", "1mo"))[0] / 10.0
        fvx = pct_change_last(get_hist("^FVX", "1mo"))[0] / 10.0
        tyx = pct_change_last(get_hist("^TYX", "1mo"))[0] / 10.0
        irx = pct_change_last(get_hist("^IRX", "1mo"))[0] / 10.0
        d = datetime.now().strftime("%m/%d")
        vals = [round(irx, 2), round(irx, 2), round(irx, 2), round(fvx, 2), round(fvx, 2), round(tnx, 2), round(tyx, 2)]
        return {"dates": [d], "maturities": labels, "curves": {d: vals}, "y10": vals[5], "y2": vals[3], "y3m": vals[1]}

def fetch_fear_greed():
    try:
        r = requests.get(
            "https://production.dataviz.cnn.io/index/fearandgreed/graphdata",
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=10,
        )
        fg = r.json()["fear_and_greed"]
        return round(float(fg["score"])), fg["rating"].title()
    except Exception:
        return 50, "N/A"

def collect_all():
    idx_map = [
        ("S&P 500", "^GSPC"), ("나스닥 종합", "^IXIC"), ("다우존스", "^DJI"),
        ("러셀 2000", "^RUT"), ("필라델피아 반도체", "^SOX"), ("VIX 변동성", "^VIX")
    ]
    indices = {}
    spx_ma200, spx_rsi, trade_date = 0.0, 50.0, ""
    for name, sym in idx_map:
        df = get_hist(sym, "1y")
        last, diff, pct = pct_change_last(df)
        wk_pct = round(((last / float(df["Close"].iloc[-6])) - 1) * 100, 2) if len(df) >= 6 else pct
        indices[sym] = {"name": name, "last": last, "diff": diff, "pct": pct, "wk": wk_pct}
        if sym == "^GSPC" and len(df) >= 200:
            spx_ma200 = round(float(df["Close"].rolling(200).mean().iloc[-1]), 2)
            spx_rsi = calc_rsi(df["Close"])
            trade_date = df.index[-1].strftime("%Y-%m-%d")

    sec_map = [
        ("정보기술(IT)", "XLK", "cyclical"), ("커뮤니케이션", "XLC", "cyclical"),
        ("경기소비재", "XLY", "cyclical"), ("필수소비재", "XLP", "defensive"),
        ("에너지", "XLE", "cyclical"), ("금융", "XLF", "cyclical"),
        ("헬스케어", "XLV", "defensive"), ("산업재", "XLI", "cyclical"),
        ("소재", "XLB", "cyclical"), ("부동산", "XLRE", "defensive"),
        ("유틸리티", "XLU", "defensive")
    ]
    sectors = []
    for name, sym, cat in sec_map:
        last, _, pct = pct_change_last(get_hist(sym, "1mo"))
        sectors.append({"name": name, "ticker": sym, "price": last, "val": pct, "cat": cat})
    sectors.sort(key=lambda x: x["val"], reverse=True)

    stk_map = [
        ("NVDA", "엔비디아", "semi"), ("AMD", "AMD", "semi"), ("AVGO", "브로드컴", "semi"),
        ("MU", "마이크론", "semi"), ("GOOGL", "알파벳", "tech"), ("MSFT", "마이크로소프트", "tech"),
        ("AAPL", "애플", "tech"), ("META", "메타", "tech"), ("ORCL", "오라클", "tech"),
        ("TSLA", "테슬라", "tech"), ("TQQQ", "나스닥 3배 ETF", "etf"), ("SOXL", "반도체 3배 ETF", "etf")
    ]
    stocks = []
    for sym, name, cat in stk_map:
        last, _, pct = pct_change_last(get_hist(sym, "1mo"))
        stocks.append({"ticker": sym, "name": name, "price": last, "pct": pct, "cat": cat})

    treasury = fetch_treasury()
    fg_score, fg_rating = fetch_fear_greed()
    ma_gap = round(((indices["^GSPC"]["last"] / spx_ma200) - 1) * 100, 2) if spx_ma200 else 0.0

    return {
        "updated_kst": NOW_KST,
        "trade_date": trade_date or datetime.now().strftime("%Y-%m-%d"),
        "indices": indices,
        "spx_ma200": spx_ma200,
        "spx_ma_gap": ma_gap,
        "spx_rsi": spx_rsi,
        "sectors": sectors,
        "stocks": stocks,
        "treasury": treasury,
        "fg": {"score": fg_score, "rating": fg_rating},
    }

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="ko" data-theme="dark">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<meta name="apple-mobile-web-app-capable" content="yes" />
<title>데일리 미국 증시 스터디 대시보드</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>
<style>
  :root{--bg:#0b1120;--elev:#111827;--card:#161f33;--bd:#26334d;--txt:#f1f5f9;--mut:#94a3b8;--acc:#38bdf8;--up:#22c55e;--dn:#ef4444;--wn:#f59e0b;}
  [data-theme="light"]{--bg:#f1f5f9;--elev:#fff;--card:#fff;--bd:#dbe3ee;--txt:#0f172a;--mut:#475569;--acc:#0284c7;--up:#16a34a;--dn:#dc2626;--wn:#d97706;}
  *{box-sizing:border-box;margin:0;padding:0}
  body{font-family:-apple-system,BlinkMacSystemFont,"Pretendard",sans-serif;background:var(--bg);color:var(--txt);line-height:1.5}
  .wrap{max-width:1360px;margin:0 auto;padding:14px 14px 48px}
  header{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px;padding:14px 16px;background:var(--elev);border:1px solid var(--bd);border-radius:12px;margin-bottom:12px}
  h1{font-size:1.1rem} .sub{font-size:.78rem;color:var(--mut)}
  .btn{background:var(--card);color:var(--txt);border:1px solid var(--bd);padding:6px 11px;border-radius:8px;font-size:.8rem;font-weight:600;cursor:pointer}
  .btn.active{background:var(--acc);color:#fff;border-color:var(--acc)}
  .kpi-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-bottom:14px}
  @media(min-width:1100px){.kpi-grid{grid-template-columns:repeat(8,1fr)}}
  @media(max-width:560px){.kpi-grid{grid-template-columns:repeat(2,1fr)}}
  .kpi{background:var(--card);border:1px solid var(--bd);border-radius:10px;padding:10px}
  .kpi .lbl{font-size:.72rem;color:var(--mut)} .kpi .val{font-size:1rem;font-weight:800;margin:2px 0} .kpi .chg{font-size:.74rem;font-weight:700}
  .up{color:var(--up)} .dn{color:var(--dn)} .wn{color:var(--wn)}
  .tabs{display:flex;gap:6px;overflow-x:auto;padding-bottom:6px;margin-bottom:14px;border-bottom:1px solid var(--bd)}
  .tab-btn{background:transparent;color:var(--mut);border:none;padding:8px 13px;border-radius:8px;font-size:.84rem;font-weight:700;cursor:pointer;white-space:nowrap}
  .tab-btn.active{background:var(--acc);color:#fff}
  .panel{display:none} .panel.active{display:block}
  .g2{display:grid;grid-template-columns:repeat(2,1fr);gap:14px;margin-bottom:14px}
  .g3{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin-bottom:14px}
  @media(max-width:900px){.g2,.g3{grid-template-columns:1fr}}
  .card{background:var(--card);border:1px solid var(--bd);border-radius:12px;padding:14px;margin-bottom:14px}
  .g2 .card,.g3 .card{margin-bottom:0}
  .chead{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:10px}
  .ctitle{font-size:.95rem;font-weight:700}
  .cbox{position:relative;height:270px} .cbox.tall{height:330px} .cbox.sm{height:210px}
  .sgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(165px,1fr));gap:8px}
  .scard{background:var(--elev);border:1px solid var(--bd);border-radius:9px;padding:10px}
  .gauge{margin-bottom:12px} .gmeta{display:flex;justify-content:space-between;font-size:.8rem;margin-bottom:4px}
  .track{height:9px;background:var(--elev);border:1px solid var(--bd);border-radius:99px;overflow:hidden}
  .fill{height:100%;border-radius:99px}
  input[type=range]{width:100%;accent-color:var(--acc)}
  input[type=text],input[type=number]{width:100%;padding:8px;border-radius:8px;border:1px solid var(--bd);background:var(--elev);color:var(--txt);margin-bottom:10px}
  .res{display:grid;grid-template-columns:1fr 1fr;gap:8px;background:var(--elev);border:1px solid var(--bd);border-radius:9px;padding:10px;margin-top:8px}
  .term{background:var(--elev);border:1px solid var(--bd);border-radius:9px;padding:12px;margin-bottom:8px}
  .today{font-size:.78rem;background:rgba(56,189,248,.12);padding:6px 8px;border-radius:6px;margin-top:6px}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1>데일리 미국 증시 스터디 대시보드</h1>
      <div class="sub" id="metaLine"></div>
    </div>
    <button id="themeBtn" class="btn">☀️ 라이트</button>
  </header>

  <section class="kpi-grid" id="kpiBar"></section>

  <nav class="tabs">
    <button class="tab-btn active" data-t="t1">1. 국채·지수·섹터</button>
    <button class="tab-btn" data-t="t2">2. 마감 해부 & 체력</button>
    <button class="tab-btn" data-t="t3">3. 관전 포인트</button>
    <button class="tab-btn" data-t="t4">4. VIX·금리 계산기</button>
    <button class="tab-btn" data-t="t5">5. 14대 용어 사전</button>
  </nav>

  <section id="t1" class="panel active">
    <div class="g2">
      <div class="card">
        <div class="chead"><div class="ctitle">미 국채 7개 만기 수익률</div>
          <div><button class="btn active" id="ycBtn">수익률 곡선</button> <button class="btn" id="ysBtn">시계열</button></div>
        </div>
        <div class="cbox"><canvas id="cTr"></canvas></div>
      </div>
      <div class="card">
        <div class="chead"><div class="ctitle">6대 지수 등락률 (%)</div>
          <div><button class="btn active" id="idDaily">일간</button> <button class="btn" id="idWk">주간(5일)</button></div>
        </div>
        <div class="cbox"><canvas id="cIdx"></canvas></div>
      </div>
    </div>
    <div class="card">
      <div class="chead"><div class="ctitle">S&amp;P 500 11개 섹터 ETF</div>
        <div>
          <button class="btn active" data-sf="all">전체</button>
          <button class="btn" data-sf="up">상승</button>
          <button class="btn" data-sf="down">하락</button>
          <button class="btn" data-sf="defensive">방어</button>
        </div>
      </div>
      <div class="cbox tall"><canvas id="cSec"></canvas></div>
    </div>
  </section>

  <section id="t2" class="panel">
    <div class="g2">
      <div class="card">
        <div class="chead"><div class="ctitle">장 마감 자동 요약</div></div>
        <div id="autoSummary" style="display:grid;gap:8px;font-size:.85rem"></div>
      </div>
      <div class="card">
        <div class="chead"><div class="ctitle">섹터 시장폭 &amp; S&amp;P 500 내부 체력</div></div>
        <div class="cbox sm"><canvas id="cBr"></canvas></div>
        <div id="gauges" style="margin-top:12px"></div>
      </div>
    </div>
    <div class="card">
      <div class="chead"><div class="ctitle">핵심 종목 · 레버리지 ETF</div>
        <div>
          <button class="btn active" data-stf="all">전체</button>
          <button class="btn" data-stf="semi">반도체</button>
          <button class="btn" data-stf="tech">빅테크</button>
          <button class="btn" data-stf="etf">3배 ETF</button>
        </div>
      </div>
      <div class="sgrid" id="stkGrid"></div>
    </div>
  </section>

  <section id="t3" class="panel">
    <div class="g3" id="scenarios"></div>
  </section>

  <section id="t4" class="panel">
    <div class="g3">
      <div class="card">
        <div class="ctitle" style="margin-bottom:8px">VIX 내재 변동성 계산기</div>
        <div class="sub">VIX: <b id="vDisp"></b></div>
        <input type="range" id="vRng" min="10" max="50" step="0.01" />
        <div class="sub">S&amp;P 500 기준가</div>
        <input type="number" id="spxIn" step="0.01" />
        <div class="res">
          <div><div class="sub">일간 예상(1σ)</div><b id="vDay"></b></div>
          <div><div class="sub">주간 예상(1σ)</div><b id="vWk"></b></div>
          <div><div class="sub">월간 예상</div><b id="vMo"></b></div>
          <div><div class="sub">일간 레인지</div><b id="vRg" style="font-size:.82rem"></b></div>
        </div>
      </div>
      <div class="card">
        <div class="ctitle" style="margin-bottom:8px">장단기 금리차 계산기</div>
        <div class="sub">10Y: <b id="y10D"></b></div><input type="range" id="y10R" min="2" max="6.5" step="0.01" />
        <div class="sub">2Y: <b id="y2D"></b></div><input type="range" id="y2R" min="2" max="6.5" step="0.01" />
        <div class="sub">3M: <b id="y3mD"></b></div><input type="range" id="y3mR" min="2" max="6.5" step="0.01" />
        <div class="res">
          <div><div class="sub">10Y - 2Y</div><b id="sp102"></b></div>
          <div><div class="sub">10Y - 3M</div><b id="sp103"></b></div>
        </div>
      </div>
      <div class="card">
        <div class="ctitle" style="margin-bottom:8px">투자 심리 · 추세 진단</div>
        <div class="sub">공포·탐욕 점수: <b id="fgD"></b></div><input type="range" id="fgR" min="0" max="100" step="1" />
        <div class="sub">200일선 이격(%): <b id="maD"></b></div><input type="range" id="maR" min="-15" max="15" step="0.1" />
        <div class="today" id="sentMsg"></div>
      </div>
    </div>
  </section>

  <section id="t5" class="panel">
    <div class="card">
      <div class="ctitle" style="margin-bottom:8px">14대 핵심 용어 사전 (당일 확정치 대입)</div>
      <input type="text" id="gSearch" placeholder="용어 검색 (예: VIX, 200일선, RSI, 장단기 금리차...)" />
      <div id="gList"></div>
    </div>
  </section>
</div>

<script>
const D = __DATA_JSON__;
const fmt = n => Number(n).toLocaleString('en-US', {maximumFractionDigits:2});
const sgn = n => (n > 0 ? '+' : '') + n.toFixed(2) + '%';
const cls = (n, inv=false) => (inv ? n <= 0 : n >= 0) ? 'up' : 'dn';

document.getElementById('metaLine').textContent = `확정 거래일: ${D.trade_date} 미 정규장 마감 | 자동 갱신: ${D.updated_kst}`;

const kpis = [
  ['S&P 500', fmt(D.indices['^GSPC'].last), sgn(D.indices['^GSPC'].pct), cls(D.indices['^GSPC'].pct)],
  ['나스닥 종합', fmt(D.indices['^IXIC'].last), sgn(D.indices['^IXIC'].pct), cls(D.indices['^IXIC'].pct)],
  ['다우존스', fmt(D.indices['^DJI'].last), sgn(D.indices['^DJI'].pct), cls(D.indices['^DJI'].pct)],
  ['러셀 2000', fmt(D.indices['^RUT'].last), sgn(D.indices['^RUT'].pct), cls(D.indices['^RUT'].pct)],
  ['반도체(SOX)', fmt(D.indices['^SOX'].last), sgn(D.indices['^SOX'].pct), cls(D.indices['^SOX'].pct)],
  ['미 국채 10Y', D.treasury.y10.toFixed(2)+'%', `2Y ${D.treasury.y2.toFixed(2)}%`, 'wn'],
  ['VIX 변동성', D.indices['^VIX'].last.toFixed(2), sgn(D.indices['^VIX'].pct), cls(D.indices['^VIX'].pct, true)],
  ['공포·탐욕', D.fg.score, D.fg.rating, D.fg.score <= 40 ? 'dn' : (D.fg.score >= 60 ? 'up' : 'wn')]
];
document.getElementById('kpiBar').innerHTML = kpis.map(k =>
  `<div class="kpi"><div class="lbl">${k[0]}</div><div class="val">${k[1]}</div><div class="chg ${k[3]}">${k[2]}</div></div>`
).join('');

let chTr, chIdx, chSec, chBr, yMode='curve', iMode='daily', sFil='all';
const tc = () => {
  const dk = document.documentElement.dataset.theme === 'dark';
  return {t: dk?'#cbd5e1':'#334155', g: dk?'rgba(148,163,184,.14)':'rgba(15,23,42,.08)', up:'#22c55e', dn:'#ef4444', ac:'#38bdf8', wn:'#f59e0b'};
};

function drawTr(){
  const c = tc(); if(chTr) chTr.destroy();
  const ds = yMode === 'curve'
    ? D.treasury.dates.slice(-2).map((d,i)=>({label:d, data:D.treasury.curves[d], borderColor:i===1?c.ac:c.wn, borderWidth:i===1?3:2, tension:.25}))
    : [{label:'10Y',data:D.treasury.dates.map(d=>D.treasury.curves[d][5]),borderColor:c.ac},{label:'2Y',data:D.treasury.dates.map(d=>D.treasury.curves[d][3]),borderColor:c.wn},{label:'3M',data:D.treasury.dates.map(d=>D.treasury.curves[d][1]),borderColor:c.dn}];
  chTr = new Chart(document.getElementById('cTr'), {type:'line', data:{labels: yMode==='curve'?D.treasury.maturities:D.treasury.dates, datasets:ds}, options:{responsive:true,maintainAspectRatio:false,scales:{x:{ticks:{color:c.t},grid:{color:c.g}},y:{ticks:{color:c.t},grid:{color:c.g}}},plugins:{legend:{labels:{color:c.t}}}}});
}
function drawIdx(){
  const c = tc(); if(chIdx) chIdx.destroy();
  const ks = Object.keys(D.indices);
  const vals = ks.map(k => iMode==='daily'?D.indices[k].pct:D.indices[k].wk);
  chIdx = new Chart(document.getElementById('cIdx'), {type:'bar', data:{labels:ks.map(k=>D.indices[k].name), datasets:[{data:vals, backgroundColor:vals.map(v=>v>=0?c.up:c.dn), borderRadius:5}]}, options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{display:false}},scales:{x:{ticks:{color:c.t},grid:{color:c.g}},y:{ticks:{color:c.t},grid:{color:c.g}}}}});
}
function drawSec(){
  const c = tc(); if(chSec) chSec.destroy();
  const arr = D.sectors.filter(s => sFil==='all' || (sFil==='up'&&s.val>0) || (sFil==='down'&&s.val<0) || s.cat===sFil);
  chSec = new Chart(document.getElementById('cSec'), {type:'bar', data:{labels:arr.map(s=>`${s.name}(${s.ticker})`), datasets:[{data:arr.map(s=>s.val), backgroundColor:arr.map(s=>s.val>=0?c.up:c.dn), borderRadius:5}]}, options:{indexAxis:'y',responsive:true,maintainAspectRatio:false,plugins:{legend:{display:false}},scales:{x:{ticks:{color:c.t},grid:{color:c.g}},y:{ticks:{color:c.t},grid:{color:c.g}}}}});
}
function drawBr(){
  const c = tc(); if(chBr) chBr.destroy();
  const upN = D.sectors.filter(s=>s.val>0).length, dnN = D.sectors.length - upN;
  chBr = new Chart(document.getElementById('cBr'), {type:'doughnut', data:{labels:[`상승 섹터 (${upN})`,`하락 섹터 (${dnN})`], datasets:[{data:[upN,dnN], backgroundColor:[c.up,c.dn], borderWidth:0}]}, options:{responsive:true,maintainAspectRatio:false,cutout:'60%',plugins:{legend:{position:'bottom',labels:{color:c.t}}}}});
}

const topS = D.sectors[0], botS = D.sectors[D.sectors.length-1];
const sp102Val = Math.round((D.treasury.y10 - D.treasury.y2)*100);
document.getElementById('autoSummary').innerHTML = `
  <div class="term"><b>지수 흐름</b><br>S&amp;P 500 ${sgn(D.indices['^GSPC'].pct)}, 나스닥 ${sgn(D.indices['^IXIC'].pct)}, 반도체(SOX) ${sgn(D.indices['^SOX'].pct)} 마감.</div>
  <div class="term"><b>주도·약세 섹터</b><br>강세 1위: <span class="up">${topS.name} (${sgn(topS.val)})</span> / 약세: <span class="dn">${botS.name} (${sgn(botS.val)})</span>.</div>
  <div class="term"><b>금리·변동성 체크</b><br>미 국채 10Y ${D.treasury.y10.toFixed(2)}% (10Y-2Y ${sp102Val>=0?'+':''}${sp102Val}bp), VIX ${D.indices['^VIX'].last.toFixed(2)}, 공포·탐욕 ${D.fg.score}(${D.fg.rating}).</div>
`;

document.getElementById('gauges').innerHTML = `
  <div class="gauge"><div class="gmeta"><span>S&amp;P 500 vs 200일선 (${fmt(D.spx_ma200)})</span><span class="${cls(D.spx_ma_gap)}">${sgn(D.spx_ma_gap)}</span></div><div class="track"><div class="fill" style="width:${Math.min(100,Math.max(5,50+D.spx_ma_gap*4))}%;background:${D.spx_ma_gap>=0?'var(--up)':'var(--dn)'}"></div></div></div>
  <div class="gauge"><div class="gmeta"><span>S&amp;P 500 RSI(14)</span><span>${D.spx_rsi}</span></div><div class="track"><div class="fill" style="width:${D.spx_rsi}%;background:var(--acc)"></div></div></div>
`;

function renderStk(f='all'){
  const arr = f==='all'?D.stocks:D.stocks.filter(s=>s.cat===f);
  document.getElementById('stkGrid').innerHTML = arr.map(s=>`<div class="scard"><div style="display:flex;justify-content:space-between"><b>${s.ticker}</b><b class="${cls(s.pct)}">${sgn(s.pct)}</b></div><div class="sub">${s.name} · $${fmt(s.price)}</div></div>`).join('');
}

document.getElementById('scenarios').innerHTML = `
  <div class="card"><div class="ctitle up">강세 시나리오</div><p class="sub" style="margin-top:8px">S&amp;P 500 200일선(${fmt(D.spx_ma200)}) 상회 안착 및 VIX 20 하향 안정 시 기술·반도체 추세 추종 유리.</p></div>
  <div class="card"><div class="ctitle wn">중립·혼조 시나리오</div><p class="sub" style="margin-top:8px">10년물 금리 ${D.treasury.y10.toFixed(2)}% 부근 등락 및 섹터 순환매 지속 시 추격 매수 자제·분할 대응.</p></div>
  <div class="card"><div class="ctitle dn">경계 시나리오</div><p class="sub" style="margin-top:8px">VIX 25 돌파 또는 200일선 하방 이격 확대 시 레버리지 ETF 변동성 끌림 주의·현금 비중 확보.</p></div>
`;

const terms = [
  ['Par Yield', '미 재무부 공식 만기별 기준 국채 수익률', `10Y ${D.treasury.y10}%, 2Y ${D.treasury.y2}%`],
  ['장단기 금리차(10Y-2Y)', '10년물과 2년물 국채 금리 차이', `${sp102Val>=0?'+':''}${sp102Val}bp`],
  ['VIX 지수', 'S&P 500 옵션 기반 30일 예상 변동성', `${D.indices['^VIX'].last} (일간 ±${(D.indices['^VIX'].last/15.87).toFixed(2)}%)`],
  ['CNN 공포·탐욕', '7개 지표로 산출한 0~100 투자 심리', `${D.fg.score}점 (${D.fg.rating})`],
  ['200일 이동평균선', '기관의 장기 강세·약세 분기 추세선', `S&P 500 기준 ${fmt(D.spx_ma200)} (이격 ${sgn(D.spx_ma_gap)})`],
  ['RSI(14)', '14일 상대강도지수 (30 이하 과매도, 70 이상 과매수)', `S&P 500 RSI ${D.spx_rsi}`],
  ['SOX 지수', '글로벌 핵심 반도체 30개 기업 지수', `${fmt(D.indices['^SOX'].last)} (${sgn(D.indices['^SOX'].pct)})`],
  ['시장폭(Breadth)', '전체 상승·하락 참여 비중으로 보는 내부 체력', `11개 섹터 중 ${D.sectors.filter(s=>s.val>0).length}개 상승`],
  ['러셀 2000', '미국 중소형주 2,000개 지수 (금리 민감)', `${fmt(D.indices['^RUT'].last)} (${sgn(D.indices['^RUT'].pct)})`],
  ['방어 섹터', '경기 변동에 둔감한 필수소비·헬스케어·유틸리티', `최상위 섹터 ${topS.name}(${sgn(topS.val)})`],
  ['변동성 끌림', '횡보·급등락장에서 레버리지 ETF 수익률이 녹는 현상', `TQQQ ${sgn(D.stocks.find(s=>s.ticker==='TQQQ').pct)}, SOXL ${sgn(D.stocks.find(s=>s.ticker==='SOXL').pct)}`],
  ['1σ 일간 레인지', 'VIX ÷ √252로 추정한 68% 확률 하루 등락폭', `±${(D.indices['^VIX'].last/15.87).toFixed(2)}%`],
  ['플래트닝', '장단기 금리차가 좁아지는 채권 곡선 형태', `10Y-3M ${Math.round((D.treasury.y10-D.treasury.y3m)*100)}bp`],
  ['주간 모멘텀', '최근 5거래일 누적 방향성', `S&P 500 5일 ${sgn(D.indices['^GSPC'].wk)}`]
];
function renderGloss(q=''){
  const f = q.toLowerCase();
  document.getElementById('gList').innerHTML = terms.filter(t=>!f||t[0].toLowerCase().includes(f)||t[1].includes(f)).map(t=>`<div class="term"><b>${t[0]}</b><div class="sub">${t[1]}</div><div class="today">당일 반영: ${t[2]}</div></div>`).join('');
}

// Calculators init
document.getElementById('vRng').value = D.indices['^VIX'].last;
document.getElementById('spxIn').value = D.indices['^GSPC'].last;
document.getElementById('y10R').value = D.treasury.y10;
document.getElementById('y2R').value = D.treasury.y2;
document.getElementById('y3mR').value = D.treasury.y3m;
document.getElementById('fgR').value = D.fg.score;
document.getElementById('maR').value = D.spx_ma_gap;

function upCalc(){
  const v = +vRng.value, spx = +spxIn.value || D.indices['^GSPC'].last;
  vDisp.textContent = v.toFixed(2);
  const d = v/Math.sqrt(252);
  vDay.textContent = '±'+d.toFixed(2)+'%';
  vWk.textContent = '±'+(v/Math.sqrt(52)).toFixed(2)+'%';
  vMo.textContent = '±'+(v/Math.sqrt(12)).toFixed(2)+'%';
  vRg.textContent = `${Math.round(spx*(1-d/100)).toLocaleString()} ~ ${Math.round(spx*(1+d/100)).toLocaleString()}`;
  y10D.textContent = (+y10R.value).toFixed(2)+'%';
  y2D.textContent = (+y2R.value).toFixed(2)+'%';
  y3mD.textContent = (+y3mR.value).toFixed(2)+'%';
  sp102.textContent = Math.round((+y10R.value - +y2R.value)*100)+' bp';
  sp103.textContent = Math.round((+y10R.value - +y3mR.value)*100)+' bp';
  fgD.textContent = fgR.value; maD.textContent = (+maR.value).toFixed(2)+'%';
  sentMsg.textContent = (+fgR.value <= 25 && +maR.value < 0) ? '극단적 공포 + 장기 추세 하회: 분할 관심권이나 변동성 관리 우선.' : (+fgR.value >= 75 ? '과열 경계 구간: 차익 실현 점검.' : '중립·추세 확인 구간: 비중 유지.');
}

document.querySelectorAll('.tab-btn').forEach(b=>b.onclick=()=>{
  document.querySelectorAll('.tab-btn,.panel').forEach(e=>e.classList.remove('active'));
  b.classList.add('active'); document.getElementById(b.dataset.t).classList.add('active');
});
ycBtn.onclick=()=>{yMode='curve';ycBtn.classList.add('active');ysBtn.classList.remove('active');drawTr();};
ysBtn.onclick=()=>{yMode='series';ysBtn.classList.add('active');ycBtn.classList.remove('active');drawTr();};
idDaily.onclick=()=>{iMode='daily';idDaily.classList.add('active');idWk.classList.remove('active');drawIdx();};
idWk.onclick=()=>{iMode='wk';idWk.classList.add('active');idDaily.classList.remove('active');drawIdx();};
document.querySelectorAll('[data-sf]').forEach(b=>b.onclick=()=>{document.querySelectorAll('[data-sf]').forEach(x=>x.classList.remove('active'));b.classList.add('active');sFil=b.dataset.sf;drawSec();});
document.querySelectorAll('[data-stf]').forEach(b=>b.onclick=()=>{document.querySelectorAll('[data-stf]').forEach(x=>x.classList.remove('active'));b.classList.add('active');renderStk(b.dataset.stf);});
gSearch.oninput = e => renderGloss(e.target.value);
[vRng,spxIn,y10R,y2R,y3mR,fgR,maR].forEach(el=>el.oninput=upCalc);
themeBtn.onclick=()=>{const dk=document.documentElement.dataset.theme==='dark';document.documentElement.dataset.theme=dk?'light':'dark';themeBtn.textContent=dk?'🌙 다크':'☀️ 라이트';drawTr();drawIdx();drawSec();drawBr();};

drawTr(); drawIdx(); drawSec(); drawBr(); renderStk(); renderGloss(); upCalc();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    data = collect_all()
    html = HTML_TEMPLATE.replace("__DATA_JSON__", json.dumps(data, ensure_ascii=False))
    with open("index.html", "w", encoding="utf-8") as f:
        f.write(html)
    print("Dashboard generated successfully:", data["trade_date"])
