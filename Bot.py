import requests
import pandas as pd
import time
from datetime import datetime, timedelta

# ====== CONFIGURATION ======
API_KEY = "934e3f5a0dd34d44b2f9958805d45ecc"      # Your TwelveData key
TELEGRAM_TOKEN = "8200313635:AAEjb2BmLrQdGD2I6y-CfmemB8zrAJh0WsI"   # Telegram BotFather token
TELEGRAM_CHAT_ID = "5025816574"        # Your Telegram chat ID

# Symbols to monitor
SYMBOLS = ["GBP/USD", "EUR/JPY", "USD/JPY", "GBP/JPY"]

INTERVAL = "15min"
LIMIT = 200
SLEEP_SECONDS = 15 * 60  # 15 minutes

# ====== FUNCTIONS ======
def now_eat():
    return datetime.utcnow() + timedelta(hours=3)

def send_telegram(msg):
    """Send message to Telegram chat."""
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {"chat_id": TELEGRAM_CHAT_ID, "text": msg}
    try:
        requests.post(url, data=payload, timeout=10)
    except Exception as e:
        print(f"Telegram error: {e}")

def fetch_twelvedata(symbol):
    url = f"https://api.twelvedata.com/time_series?symbol={symbol}&interval={INTERVAL}&outputsize={LIMIT}&apikey={API_KEY}"
    r = requests.get(url, timeout=15)
    data = r.json()
    if "values" not in data:
        raise RuntimeError(data)
    df = pd.DataFrame(data["values"])
    df = df.rename(columns={"datetime": "time"})
    for c in ["open", "high", "low", "close"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df.dropna(inplace=True)
    df["time"] = pd.to_datetime(df["time"])
    df = df.iloc[::-1].reset_index(drop=True)
    return df

def add_indicators(df):
    df["EMA20"] = df["close"].ewm(span=20, adjust=False).mean()
    df["EMA50"] = df["close"].ewm(span=50, adjust=False).mean()

    delta = df["close"].diff()
    gain = delta.where(delta > 0, 0.0)
    loss = -delta.where(delta < 0, 0.0)
    avg_gain = gain.rolling(window=14).mean()
    avg_loss = loss.rolling(window=14).mean()
    rs = avg_gain / avg_loss
    df["RSI14"] = 100 - (100 / (1 + rs))

    ema12 = df["close"].ewm(span=12, adjust=False).mean()
    ema26 = df["close"].ewm(span=26, adjust=False).mean()
    df["MACD"] = ema12 - ema26
    df["MACD_signal"] = df["MACD"].ewm(span=9, adjust=False).mean()
    df["MACD_hist"] = df["MACD"] - df["MACD_signal"]

    return df

def decide_signal(df):
    """Decide signal and confidence (0–100%)."""
    ema20 = df["EMA20"].iloc[-1]
    ema50 = df["EMA50"].iloc[-1]
    rsi = df["RSI14"].iloc[-1]
    macd_hist = df["MACD_hist"].iloc[-1]

    # Buy/Sell indicator checks
    trend_buy = ema20 > ema50
    trend_sell = ema20 < ema50
    macd_buy = macd_hist > 0
    macd_sell = macd_hist < 0
    rsi_buy = rsi < 70
    rsi_sell = rsi > 30

    # Calculate buy and sell confidence
    buy_score = sum([trend_buy, macd_buy, rsi_buy])
    sell_score = sum([trend_sell, macd_sell, rsi_sell])
    total_checks = 3
    buy_conf = (buy_score / total_checks) * 100
    sell_conf = (sell_score / total_checks) * 100

    if buy_conf > sell_conf and buy_conf >= 50:
        return "BUY", buy_conf
    elif sell_conf > buy_conf and sell_conf >= 50:
        return "SELL", sell_conf
    else:
        return "HOLD", max(buy_conf, sell_conf)

def main_loop():
    print("Smart bot started. Showing all signals with confidence levels.")
    while True:
        now = now_eat()
        for symbol in SYMBOLS:
            try:
                df = fetch_twelvedata(symbol)
                df = add_indicators(df)
                signal, confidence = decide_signal(df)
                price = df["close"].iloc[-1]
                msg = (f"{symbol}\n"
                       f"Price: {price:.5f}\n"
                       f"Signal: {signal} ({confidence:.0f}% confidence)\n"
                       f"Time: {now.strftime('%Y-%m-%d %H:%M:%S')} EAT")
                print(msg)
                send_telegram(msg)
            except Exception as e:
                print(f"{symbol} error: {e}")
        time.sleep(SLEEP_SECONDS)

# ====== MAIN ======
if __name__ == "__main__":
    main_loop()
