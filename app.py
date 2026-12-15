
import os, time, requests
from datetime import datetime, timezone
import pandas as pd
import numpy as np
import streamlit as st
import yfinance as yf

st.set_page_config(page_title="Market Analyzer Pro", page_icon="📈", layout="wide")

# ------------------------- CONFIG -------------------------
ASSETS = {
    "Crypto": {
        "BTC/USDT": {"kind":"crypto","symbol":"BTCUSDT","label":"Bitcoin"},
        "ETH/USDT": {"kind":"crypto","symbol":"ETHUSDT","label":"Ethereum"},
        "SOL/USDT": {"kind":"crypto","symbol":"SOLUSDT","label":"Solana"},
        "BNB/USDT": {"kind":"crypto","symbol":"BNBUSDT","label":"BNB"},
        "XRP/USDT": {"kind":"crypto","symbol":"XRPUSDT","label":"XRP"},
    },
    "Forex": {
        "EUR/USD": {"kind":"yf","symbol":"EURUSD=X","label":"Euro / US Dollar"},
        "GBP/USD": {"kind":"yf","symbol":"GBPUSD=X","label":"British Pound / US Dollar"},
        "USD/JPY": {"kind":"yf","symbol":"USDJPY=X","label":"US Dollar / Japanese Yen"},
        "AUD/USD": {"kind":"yf","symbol":"AUDUSD=X","label":"Australian Dollar / US Dollar"},
    },
    "Metals & Energy": {
        "Gold (XAU/USD)": {"kind":"yf","symbol":"GC=F","label":"Gold futures (proxy)"},
        "Silver (XAG/USD)": {"kind":"yf","symbol":"SI=F","label":"Silver futures (proxy)"},
        "WTI Oil": {"kind":"yf","symbol":"CL=F","label":"WTI crude futures"},
    },
    "Indices": {
        "NASDAQ 100": {"kind":"yf","symbol":"NQ=F","label":"Nasdaq 100 futures"},
        "S&P 500": {"kind":"yf","symbol":"ES=F","label":"S&P 500 futures"},
        "Dow Jones": {"kind":"yf","symbol":"YM=F","label":"Dow futures"},
        "IDX Composite": {"kind":"yf","symbol":"^JKSE","label":"Jakarta Composite Index"},
    },
    "Stocks": {
        "Apple": {"kind":"yf","symbol":"AAPL","label":"Apple"},
        "Nvidia": {"kind":"yf","symbol":"NVDA","label":"Nvidia"},
        "Microsoft": {"kind":"yf","symbol":"MSFT","label":"Microsoft"},
        "BBCA": {"kind":"yf","symbol":"BBCA.JK","label":"Bank Central Asia"},
        "BBRI": {"kind":"yf","symbol":"BBRI.JK","label":"Bank Rakyat Indonesia"},
    }
}

YF_INTERVALS = {"1m":"1m", "5m":"5m", "15m":"15m"}
BINANCE_INTERVALS = {"1m":"1m", "5m":"5m", "15m":"15m"}

# ------------------------- DATA -------------------------
@st.cache_data(ttl=20, show_spinner=False)
def get_binance(symbol, interval, limit=500):
    url = "https://api.binance.com/api/v3/klines"
    r = requests.get(url, params={"symbol":symbol,"interval":interval,"limit":limit}, timeout=12)
    r.raise_for_status()
    rows = r.json()
    df = pd.DataFrame(rows, columns=["time","Open","High","Low","Close","Volume","close_time","qav","trades","tb_base","tb_quote","ignore"])
    df["time"] = pd.to_datetime(df["time"], unit="ms", utc=True)
    for c in ["Open","High","Low","Close","Volume"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df.set_index("time")[["Open","High","Low","Close","Volume"]].dropna()

@st.cache_data(ttl=45, show_spinner=False)
def get_yahoo(symbol, interval):
    period = "5d" if interval == "1m" else "30d"
    df = yf.download(symbol, period=period, interval=interval, progress=False, auto_adjust=True, threads=False)
    if df is None or df.empty:
        raise ValueError("Data tidak tersedia dari Yahoo Finance untuk simbol/timeframe ini.")
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = df.rename_axis("time")
    df.index = pd.to_datetime(df.index, utc=True)
    return df[["Open","High","Low","Close","Volume"]].dropna()

def get_data(asset, interval):
    if asset["kind"] == "crypto":
        return get_binance(asset["symbol"], BINANCE_INTERVALS[interval])
    return get_yahoo(asset["symbol"], YF_INTERVALS[interval])

# ------------------------- INDICATORS -------------------------
def rsi(series, period=14):
    delta = series.diff()
    gain = delta.clip(lower=0).ewm(alpha=1/period, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1/period, adjust=False).mean()
    rs = gain / loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))

def enrich(df):
    d = df.copy()
    close = d["Close"]
    d["EMA9"] = close.ewm(span=9, adjust=False).mean()
    d["EMA20"] = close.ewm(span=20, adjust=False).mean()
    d["EMA50"] = close.ewm(span=50, adjust=False).mean()
    d["RSI"] = rsi(close)
    fast = close.ewm(span=12, adjust=False).mean()
    slow = close.ewm(span=26, adjust=False).mean()
    d["MACD"] = fast - slow
    d["MACD_signal"] = d["MACD"].ewm(span=9, adjust=False).mean()
    d["ATR"] = pd.concat([
        d["High"]-d["Low"],
        (d["High"]-d["Close"].shift()).abs(),
        (d["Low"]-d["Close"].shift()).abs()
    ], axis=1).max(axis=1).rolling(14).mean()
    return d.dropna()

def levels(df, lookback=160, order=3):
    d = df.tail(lookback).copy()
    highs, lows = [], []
    h = d["High"].to_numpy()
    l = d["Low"].to_numpy()
    for i in range(order, len(d)-order):
        if h[i] == max(h[i-order:i+order+1]):
            highs.append(float(h[i]))
        if l[i] == min(l[i-order:i+order+1]):
            lows.append(float(l[i]))
    price = float(d["Close"].iloc[-1])
    def nearest(vals, above):
        vals = sorted(set(round(x, 8) for x in vals))
        selected = [x for x in vals if (x > price if above else x < price)]
        selected.sort(key=lambda x: abs(x-price))
        return selected[:2]
    return nearest(lows, False), nearest(highs, True)

def trend_label(df):
    d = enrich(df)
    if len(d) < 5:
        return "UNKNOWN", 0, d
    x = d.iloc[-1]
    score = 0
    score += 1 if x["Close"] > x["EMA20"] else -1
    score += 1 if x["EMA20"] > x["EMA50"] else -1
    score += 1 if x["MACD"] > x["MACD_signal"] else -1
    score += 1 if x["RSI"] > 52 else (-1 if x["RSI"] < 48 else 0)
    label = "BULLISH" if score >= 2 else ("BEARISH" if score <= -2 else "SIDEWAYS")
    return label, score, d

def analyze(asset):
    frames = {}
    for tf in ["1m","5m","15m"]:
        raw = get_data(asset, tf)
        label, score, enriched = trend_label(raw)
        frames[tf] = (raw, label, score, enriched)
    raw, label1, score1, d1 = frames["1m"]
    _, label5, score5, d5 = frames["5m"]
    _, label15, score15, d15 = frames["15m"]
    price = float(d1["Close"].iloc[-1])
    r = float(d1["RSI"].iloc[-1])
    atr = float(d1["ATR"].iloc[-1])
    supports, resistances = levels(d5)
    # Weighted directional score; higher timeframes have more weight.
    total = score1*1 + score5*2 + score15*3
    # Avoid buying into extreme RSI or selling into oversold RSI.
    if total >= 7 and r < 75:
        signal = "BUY"
    elif total <= -7 and r > 25:
        signal = "SELL"
    else:
        signal = "WAIT"
    # A basic ATR-based plan, illustrative until user sets their own risk.
    if signal == "BUY":
        sl = price - 1.5*atr
        tp1, tp2 = price + 1.5*atr, price + 2.5*atr
    elif signal == "SELL":
        sl = price + 1.5*atr
        tp1, tp2 = price - 1.5*atr, price - 2.5*atr
    else:
        sl = tp1 = tp2 = None
    return {
        "price":price, "signal":signal, "total":total, "rsi":r,
        "atr":atr, "frames":frames, "supports":supports, "resistances":resistances,
        "sl":sl, "tp1":tp1, "tp2":tp2
    }

# ------------------------- NEWS -------------------------
@st.cache_data(ttl=900, show_spinner=False)
def get_news(query):
    # GDELT is a broad news discovery source, not a dedicated economic calendar.
    url = "https://api.gdeltproject.org/api/v2/doc/doc"
    params = {"query":query, "mode":"ArtList", "format":"json", "maxrecords":8, "sort":"DateDesc"}
    try:
        r = requests.get(url, params=params, timeout=12)
        r.raise_for_status()
        articles = r.json().get("articles", [])
        return [{"title":a.get("title",""),"url":a.get("url",""),"source":a.get("domain",""),"date":a.get("seendate","")} for a in articles]
    except Exception:
        return []

def send_telegram(message):
    token = st.secrets.get("TELEGRAM_BOT_TOKEN", os.getenv("TELEGRAM_BOT_TOKEN",""))
    chat_id = st.secrets.get("TELEGRAM_CHAT_ID", os.getenv("TELEGRAM_CHAT_ID",""))
    if not token or not chat_id:
        return False, "Token bot dan Chat ID belum diatur."
    try:
        resp = requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                             data={"chat_id":chat_id,"text":message}, timeout=10)
        resp.raise_for_status()
        return True, "Notifikasi terkirim."
    except Exception as e:
        return False, f"Gagal mengirim Telegram: {e}"

# ------------------------- UI -------------------------
st.title("📈 Market Analyzer Pro")
st.caption("Scalping multi-market • Support/Resistance • Multi-timeframe • News • Telegram")
st.warning("Mode analisis, bukan auto-trading. Data provider dapat terlambat/tidak tersedia. Selalu cek spread, slippage, jam pasar, dan berita sebelum entry.")

with st.sidebar:
    st.header("Pengaturan Market")
    category = st.selectbox("Kategori", list(ASSETS.keys()))
    asset_name = st.selectbox("Instrumen", list(ASSETS[category].keys()))
    refresh = st.slider("Refresh dashboard (detik)", 15, 120, 30, 5)
    st.caption("Refresh hanya memperbarui data saat halaman direrun; Streamlit Cloud tidak menjamin streaming tick.")
    st.divider()
    st.subheader("Telegram")
    telegram_enabled = st.checkbox("Aktifkan notifikasi saat sinyal BUY/SELL", value=False)
    st.caption("Atur TELEGRAM_BOT_TOKEN dan TELEGRAM_CHAT_ID di Streamlit Secrets.")

asset = ASSETS[category][asset_name]
st.subheader(f"{asset_name}  ·  {asset['label']}")

try:
    with st.spinner("Mengambil data pasar dan menghitung indikator..."):
        result = analyze(asset)
    c1,c2,c3,c4 = st.columns(4)
    c1.metric("Harga terakhir", f"{result['price']:,.5f}")
    c2.metric("Sinyal", result["signal"], f"Score {result['total']}")
    c3.metric("RSI 1m", f"{result['rsi']:.1f}")
    c4.metric("ATR 1m", f"{result['atr']:.5f}")

    st.subheader("Arah tren multi-timeframe")
    cols = st.columns(3)
    for col, tf in zip(cols, ["1m","5m","15m"]):
        label = result["frames"][tf][1]
        score = result["frames"][tf][2]
        col.metric(tf, label, f"Score {score:+d}")

    left,right = st.columns(2)
    with left:
        st.markdown("**Support terdekat (dari swing 5m)**")
        if result["supports"]:
            for i,v in enumerate(result["supports"],1): st.write(f"S{i}: `{v:,.5f}`")
        else: st.write("Belum terdeteksi.")
    with right:
        st.markdown("**Resistance terdekat (dari swing 5m)**")
        if result["resistances"]:
            for i,v in enumerate(result["resistances"],1): st.write(f"R{i}: `{v:,.5f}`")
        else: st.write("Belum terdeteksi.")

    st.subheader("Trading plan indikatif")
    if result["signal"] == "WAIT":
        st.info("WAIT / NO TRADE — konfirmasi belum cukup kuat. Hindari memaksakan entry.")
    else:
        p1,p2,p3 = st.columns(3)
        p1.metric("Stop Loss indikatif", f"{result['sl']:,.5f}")
        p2.metric("Take Profit 1", f"{result['tp1']:,.5f}")
        p3.metric("Take Profit 2", f"{result['tp2']:,.5f}")
        st.caption("SL/TP dihitung dari ATR 1m, bukan level broker. Sesuaikan dengan spread, struktur harga, ukuran kontrak, dan risiko akun.")

    st.subheader("Chart 1m")
    chart = result["frames"]["1m"][3].tail(180)
    st.line_chart(chart[["Close","EMA9","EMA20","EMA50"]], height=320)
    st.subheader("Berita terbaru")
    news_query = {"Crypto":asset["label"],"Forex":asset_name+" currency","Metals & Energy":asset_name,"Indices":asset_name,"Stocks":asset_name}[category]
    news = get_news(news_query)
    if news:
        for item in news:
            st.markdown(f"- [{item['title']}]({item['url']}) · {item['source']} · {item['date']}")
    else:
        st.caption("Berita belum tersedia. Filter berita ini bersifat discovery, bukan kalender ekonomi terverifikasi.")

    if telegram_enabled and result["signal"] in ("BUY","SELL"):
        key = f"{asset_name}-{result['signal']}-{int(result['price']*10000)}"
        if st.session_state.get("last_alert") != key:
            msg = (f"📊 MARKET ANALYZER PRO\n{asset_name}\nSignal: {result['signal']}\n"
                   f"Price: {result['price']}\nTrend 1m/5m/15m: "
                   f"{result['frames']['1m'][1]}/{result['frames']['5m'][1]}/{result['frames']['15m'][1]}\n"
                   f"RSI 1m: {result['rsi']:.1f}\nScore: {result['total']}\n"
                   "Periksa spread, news, dan konfirmasi chart sebelum entry.")
            ok, detail = send_telegram(msg)
            if ok: st.session_state["last_alert"] = key
            st.caption(detail)
    st.caption(f"Data diperbarui: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}")
except Exception as e:
    st.error(f"Data/analisis gagal: {e}")
    st.info("Coba instrumen lain atau tunggu beberapa saat. Provider gratis dapat membatasi request dan ketersediaan candle.")

with st.expander("Cara membaca skor & batasan versi 1"):
    st.markdown("""
- Skor tren tiap timeframe berasal dari posisi harga terhadap EMA20, EMA20 terhadap EMA50, MACD, dan RSI.
- Skor gabungan memberi bobot lebih besar pada 15m, lalu 5m, lalu 1m. BUY/SELL hanya muncul saat ambang skor terpenuhi.
- Support/resistance memakai swing high/low sederhana dari candle 5m. Ini zona kandidat, bukan level yang dijamin bertahan.
- News memakai GDELT untuk pencarian artikel. Belum ada penilaian dampak otomatis, kalender ekonomi real-time, atau pemahaman konteks AI.
- Belum ada backtest, paper trading, broker execution, position sizing presisi, atau pengenalan spread.
- Untuk modal di bawah USD100, biaya transaksi, minimum lot, leverage, dan risiko likuidasi sangat penting. Jangan gunakan sinyal otomatis tanpa pengujian.
""")
