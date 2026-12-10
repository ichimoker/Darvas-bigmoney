# screener.py - Versi GitHub Actions
import yfinance as yf
import pandas as pd
import numpy as np
import urllib.parse, urllib.request, time, logging, warnings, os
from datetime import datetime
import pytz

logging.getLogger('yfinance').setLevel(logging.CRITICAL)
warnings.filterwarnings('ignore')

# Ambil dari Secrets GitHub, bukan hardcode biar aman
TOKEN = os.environ.get("TELE_TOKEN")
CHAT_ID = os.environ.get("TELE_CHAT_ID")

HARGA_MIN = 70
HARGA_MAX = 1000
DARVAS_BOX_MAX = 15
DARVAS_VOL_MIN = 1.5
DARVAS_NAIK_MAX = 10
HAKA_VOL_MIN_LOT = 50000
HAKA_VOL_MAX_RATIO = 1.1
HAKA_FREQ_MIN = 1000
HAKA_MIN_POSISI = 80

daftar_saham = ["GOTO","BUMI","DEWA","BBRI","BBCA","BRPT","CUAN","PTRO","CDIA","COAL","RAJA","WIFI","BREN","BRMS","ANTM","INCO","MDKA","EXCL","TLKM","ASII","UNVR","ICBP","KLBF","ADRO","ITMG","PTBA","PGAS","TOWR","FILM","BUKA","BRIS","SRTG","MAPI","ERAA","ASSA","BIRD","SMDR","PGEO","ENRG","ELSA","MEDC","TINS","MBMA","AMMN","PANI","BBNI","BMRI","INET","DWGL","FISH","AMAR","GOTO","BUMI","DEWA","BBRI","BBCA","BRPT","CUAN","PTRO","CDIA","COAL","RAJA","WIFI","BREN","BRMS","ANTM","INCO","MDKA","EXCL","TLKM","ASII","UNVR","ICBP","INDF","KLBF","ADRO","ITMG","PTBA","PGAS","TOWR","TBIG","SCMA","FILM","BUKA","BANK","ARTO","BRIS","SRTG","MAPI","MAPA","ACES","MIDI","ERAA","ASSA","BIRD","SMDR","POWR","PGEO","ENRG","ELSA","DOID","MEDC","TINS","NCKL","MBMA","AMMN","PANI","BBNI","BMRI","INET","KETR","CBDK","DADA","AADI","SUPA","CASA","AEGS","OBAT","SUNI","HAIS","BULL","BLOG","FUTR","PTMP","BBHI","PNLF","NICE","MSIN","MGRO","RANS","DKHH","TAPG","SSMS","LSIP","SGRO","AALI","BWPT","DSNG","BEEF","CMRY","GOOD","HOKI","TBLA","BISI","CPRO","JPFA","MAIN","WMUU","GOLD","HRTA","PSAB","BUMA","DWGL","FISH","GTRA","BEBS","KIOS","IOTF"]

def kirim_telegram(pesan):
    try:
        url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
        data = urllib.parse.urlencode({"chat_id": CHAT_ID, "text": pesan}).encode()
        urllib.request.urlopen(url, data, timeout=15)
        print("✅ Terkirim!")
    except Exception as e:
        print(f"❌ Gagal kirim: {e}")

def hitung_rsi(series, period=14):
    delta = series.diff()
    gain = delta.where(delta > 0, 0).rolling(window=period).mean()
    loss = -delta.where(delta < 0, 0).rolling(window=period).mean()
    rs = gain / loss
    return 100 - (100 / (1 + rs))

# Jam WIB buat pesan
wib = pytz.timezone('Asia/Jakarta')
tanggal = datetime.now(wib).strftime("%d-%m-%Y %H:%M WIB")
print(f"🚀 MULAI: {tanggal}")

tickers = sorted(set([k.strip().upper()+".JK" for k in daftar_saham]))
hasil_darvas = []
hasil_haka = []

print(f"Download {len(tickers)} saham...")
try:
    data = yf.download(tickers, period="3mo", auto_adjust=False, progress=False, threads=True, group_by="ticker")
except Exception as e:
    print(f"Gagal download: {e}")
    kirim_telegram(f"❌ Gagal download Yahoo: {e}")
    raise SystemExit()

for ticker in tickers:
    kode = ticker.replace(".JK","")
    try:
        try: df = data[ticker]
        except: df = data
        df = df.dropna()
        if len(df) < 30: continue
        if df["Close"].isna().all(): continue
        close = df["Close"]
        harga_now = float(close.iloc[-1])
        harga_prev = float(close.iloc[-2])
        open_now = float(df["Open"].iloc[-1])
        high_now = float(df["High"].iloc[-1])
        low_now = float(df["Low"].iloc[-1])
        vol_now = float(df["Volume"].iloc[-1])
        vol_ma20 = float(df["Volume"].iloc[-21:-1].mean())
        if vol_ma20 == 0 or harga_prev == 0: continue
        vol_ratio = vol_now / vol_ma20
        vol_lot = vol_now / 100
        value = vol_now * harga_now
        persen_naik = (harga_now - harga_prev) / harga_prev * 100
        ma5 = float(close.rolling(5).mean().iloc[-1])
        rsi = float(hitung_rsi(close, 14).iloc[-1])
        box_data = df.iloc[-21:-1]
        box_high = float(box_data["High"].max())
        box_low = float(box_data["Low"].min())
        box_persen = (box_high - box_low) / box_low * 100 if box_low>0 else 999
        posisi_close = (harga_now - low_now) / (high_now - low_now) * 100 if high_now != low_now else 0
        freq_est = int(vol_now / 1000)
        is_haka = harga_now > open_now and posisi_close >= HAKA_MIN_POSISI

        if (HARGA_MIN <= harga_now <= HARGA_MAX and box_persen <= DARVAS_BOX_MAX and harga_now > box_high and harga_now > ma5 and vol_ratio >= DARVAS_VOL_MIN and 0 < persen_naik <= DARVAS_NAIK_MAX):
            hasil_darvas.append({"Kode": kode, "Harga": int(harga_now), "Naik %": round(persen_naik,2), "Box": f"{int(box_low)}-{int(box_high)}", "Box %": round(box_persen,1), "Vol": round(vol_ratio,2), "RSI": round(rsi,1)})
        if (HARGA_MIN <= harga_now <= HARGA_MAX and vol_now >= HAKA_VOL_MIN_LOT * 100 and vol_ratio <= HAKA_VOL_MAX_RATIO and freq_est >= HAKA_FREQ_MIN and is_haka):
            hasil_haka.append({"Kode": kode, "Harga": int(harga_now), "Naik %": round(persen_naik,2), "Vol Lot": int(vol_lot), "Vol Ratio": round(vol_ratio,2), "Freq": freq_est, "Haka %": round(posisi_close,0), "Value": int(value)})
    except: continue

print(f"Selesai. Darvas: {len(hasil_darvas)} | Haka: {len(hasil_haka)}")

if hasil_darvas:
    df_d = pd.DataFrame(hasil_darvas).sort_values("Vol", ascending=False)
    pesan_d = f"🔥 DARVAS BREAKOUT - {tanggal}\n"
    for i, r in enumerate(df_d.itertuples(), 1):
        pesan_d += f"{i}. {r.Kode} | Rp {r.Harga} | +{r._3}% | Box {r.Box} ({r._5}%) | Vol {r.Vol}x | RSI {r.RSI}\n"
    kirim_telegram(pesan_d[:4000])
else:
    kirim_telegram(f"❌ 0 Darvas Breakout - {tanggal}\nMarket sepi / belum ada yang jebol Box")

if hasil_haka:
    df_h = pd.DataFrame(hasil_haka).sort_values("Value", ascending=False)
    pesan_h = f"💰 BIG MONEY HAKA - {tanggal}\n"
    for i, r in enumerate(df_h.itertuples(), 1):
        val_str = f"Rp {r.Value/1_000_000_000:.1f}M" if r.Value>=1_000_000_000 else f"Rp {r.Value/1_000_000:.0f}JT"
        pesan_h += f"{i}. {r.Kode} | Rp {r.Harga} | +{r._3}% | Vol {r._4:,} lot ({r._5}x) | Haka {r._7:.0f}% | {val_str}\n"
    kirim_telegram(pesan_h[:4000])
else:
    kirim_telegram(f"❌ 0 Big Money Haka - {tanggal}")

if hasil_darvas and hasil_haka:
    irisan = set([x["Kode"] for x in hasil_darvas]) & set([x["Kode"] for x in hasil_haka])
    if irisan:
        kirim_telegram(f"⭐ IRISAN EMAS - LOLOS DARVAS + HAKA:\n{', '.join(irisan)}")
print("✅ Selesai!")
