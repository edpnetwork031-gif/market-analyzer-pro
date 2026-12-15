# Market Analyzer Pro — MVP v1

Dashboard web untuk analisis scalping multi-market (crypto, forex, metals, indices, stocks).

## Fitur v1
- Multi-timeframe 1m / 5m / 15m
- EMA 9/20/50, RSI, MACD, ATR
- Deteksi swing support/resistance sederhana dari candle 5m
- Skor tren dan status BUY / SELL / WAIT
- Rencana SL/TP indikatif berbasis ATR
- Feed berita discovery via GDELT
- Notifikasi Telegram saat sinyal BUY/SELL berubah

## Sumber data
- Crypto: Binance public market-data API.
- Forex, metals, indices, stocks: Yahoo Finance melalui `yfinance`.
- News: GDELT DOC API.

**Penting:** ini MVP riset, bukan sistem trading profesional siap-live. Data gratis dapat delay, dibatasi, tidak lengkap, atau gagal. Simbol futures (emas/indeks) adalah proxy, bukan harga spot/CFD broker. Untuk eksekusi scalping, verifikasi harga dan spread langsung di broker/exchange. Jangan menganggap berita GDELT sebagai kalender ekonomi.

## Jalankan lokal
1. Install Python 3.10+.
2. Ekstrak ZIP.
3. Di folder project jalankan:
   ```bash
   pip install -r requirements.txt
   streamlit run app.py
   ```
4. Buka URL lokal yang ditampilkan Streamlit.

## Deploy agar bisa diakses dari mana saja
1. Buat repository GitHub dan upload `app.py` serta `requirements.txt`.
2. Buka https://share.streamlit.io/ dan hubungkan GitHub.
3. Pilih repository, branch, dan `app.py`, lalu deploy.
4. Simpan URL aplikasi Streamlit Cloud untuk akses dari HP/laptop.

## Aktifkan Telegram
1. Buat bot melalui Telegram `@BotFather`, salin bot token.
2. Kirim pesan `/start` ke bot yang baru dibuat.
3. Ambil chat ID melalui endpoint `getUpdates` Telegram Bot API.
4. Di Streamlit Cloud, buka App → Settings → Secrets, isi:
   ```toml
   TELEGRAM_BOT_TOKEN = "token_bot_anda"
   TELEGRAM_CHAT_ID = "chat_id_anda"
   ```
5. Restart aplikasi dan centang notifikasi Telegram.

Jangan pernah memasukkan token Telegram ke kode publik/GitHub.

## Rencana v1.1 sebelum dipakai uang real
- Backtest dengan spread, komisi, slippage dan aturan ukuran kontrak.
- Paper trading dan pencatatan hasil minimal beberapa minggu.
- News calendar berdampak tinggi dari provider terstruktur.
- Filter jam pasar dan volatilitas.
- Position sizing sesuai risiko nominal; khusus akun kecil perlu dukungan minimum lot broker.
- Alert deduplication persisten (database), bukan hanya session state.
- Data feed yang sesuai broker dan latensi yang dapat diverifikasi.

## Disclaimer
Sinyal adalah hasil aturan teknikal sederhana, bukan rekomendasi investasi atau jaminan profit. Uji di akun demo/paper terlebih dahulu.
