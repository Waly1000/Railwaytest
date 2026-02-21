# ==========================================================
# BINANCE TESTNET FULL CAPABILITY STRESS TEST
# Compatible con Railway
# ==========================================================

import time
import json
import hmac
import hashlib
import threading
import traceback
import requests
from urllib.parse import urlencode

# ==========================================================
# CONFIG
# ==========================================================

API_KEY = "YOUR_TESTNET_KEY"
API_SECRET = "YOUR_TESTNET_SECRET"

BASE_URL = "https://testnet.binancefuture.com"
WS_BASE = "wss://stream.binancefuture.com/ws"

SYMBOL = "BTCUSDT"
TEST_QTY = 0.001

LOOP_CYCLES = 5
SLEEP_INTERVAL = 3

report = {
    "REST": {},
    "WebSocket": {},
    "Technical": {},
    "Loop": {},
    "Dependencies": {}
}

# ==========================================================
# OPTIONAL DEPENDENCIES CHECK
# ==========================================================

try:
    import pandas as pd
    import numpy as np
    report["Dependencies"]["pandas_numpy"] = True
except:
    report["Dependencies"]["pandas_numpy"] = False

# ==========================================================
# HELPER
# ==========================================================

def sign(params):
    query_string = urlencode(params)
    signature = hmac.new(
        API_SECRET.encode(),
        query_string.encode(),
        hashlib.sha256
    ).hexdigest()
    return signature

def safe_test(section, name, func):
    try:
        func()
        report[section][name] = "✔ OK"
    except Exception as e:
        report[section][name] = f"✖ FAIL: {str(e)}"

# ==========================================================
# REST TESTS
# ==========================================================

def rest_exchange_info():
    r = requests.get(BASE_URL + "/fapi/v1/exchangeInfo")
    r.raise_for_status()

def rest_balance():
    params = {"timestamp": int(time.time() * 1000)}
    params["signature"] = sign(params)
    headers = {"X-MBX-APIKEY": API_KEY}
    r = requests.get(BASE_URL + "/fapi/v2/balance", headers=headers, params=params)
    r.raise_for_status()

def rest_place_market():
    params = {
        "symbol": SYMBOL,
        "side": "BUY",
        "type": "MARKET",
        "quantity": TEST_QTY,
        "timestamp": int(time.time() * 1000)
    }
    params["signature"] = sign(params)
    headers = {"X-MBX-APIKEY": API_KEY}
    r = requests.post(BASE_URL + "/fapi/v1/order", headers=headers, params=params)
    r.raise_for_status()

def rest_cancel_all():
    params = {
        "symbol": SYMBOL,
        "timestamp": int(time.time() * 1000)
    }
    params["signature"] = sign(params)
    headers = {"X-MBX-APIKEY": API_KEY}
    r = requests.delete(BASE_URL + "/fapi/v1/allOpenOrders", headers=headers, params=params)
    r.raise_for_status()

# ==========================================================
# WEBSOCKET TEST
# ==========================================================

def websocket_test():
    try:
        import websocket
    except:
        raise Exception("websocket-client not installed")

    received = {"ok": False}

    def on_message(ws, message):
        received["ok"] = True
        ws.close()

    def on_error(ws, error):
        pass

    def on_close(ws, a, b):
        pass

    ws = websocket.WebSocketApp(
        f"{WS_BASE}/{SYMBOL.lower()}@trade",
        on_message=on_message,
        on_error=on_error,
        on_close=on_close
    )

    thread = threading.Thread(target=ws.run_forever)
    thread.start()
    time.sleep(5)

    if not received["ok"]:
        raise Exception("No message received")

# ==========================================================
# TECHNICAL ANALYSIS TEST
# ==========================================================

def technical_test():

    r = requests.get(BASE_URL + f"/fapi/v1/klines?symbol={SYMBOL}&interval=1m&limit=50")
    r.raise_for_status()
    data = r.json()

    closes = [float(k[4]) for k in data]

    if report["Dependencies"]["pandas_numpy"]:
        series = pd.Series(closes)
        sma = series.rolling(14).mean().iloc[-1]
        rsi = 100 - (100 / (1 + (series.diff().clip(lower=0).mean() /
                                 -series.diff().clip(upper=0).mean())))
        report["Technical"]["SMA"] = float(sma)
        report["Technical"]["RSI"] = float(rsi.iloc[-1])
    else:
        sma = sum(closes[-14:]) / 14
        report["Technical"]["SMA_basic"] = sma

# ==========================================================
# SCANNER TEST
# ==========================================================

def scanner_test():
    r = requests.get(BASE_URL + "/fapi/v1/ticker/price")
    r.raise_for_status()
    prices = r.json()
    volatile = sorted(prices, key=lambda x: float(x["price"]))[-5:]
    report["REST"]["Scanner Top Symbols"] = [v["symbol"] for v in volatile]

# ==========================================================
# LOOP STABILITY TEST
# ==========================================================

def loop_test():

    for i in range(LOOP_CYCLES):
        try:
            time.sleep(SLEEP_INTERVAL)
        except:
            pass

    report["Loop"]["Cycles"] = f"{LOOP_CYCLES} completed"

# ==========================================================
# MAIN EXECUTION
# ==========================================================

def main():

    print("=== STARTING BINANCE TESTNET STRESS TEST ===")

    # REST
    safe_test("REST", "ExchangeInfo", rest_exchange_info)
    safe_test("REST", "Balance", rest_balance)
    safe_test("REST", "PlaceMarketOrder", rest_place_market)
    safe_test("REST", "CancelAllOrders", rest_cancel_all)

    # Scanner
    safe_test("REST", "Scanner", scanner_test)

    # WebSocket
    safe_test("WebSocket", "TradeStream", websocket_test)

    # Technical
    safe_test("Technical", "TA_Calculation", technical_test)

    # Loop
    safe_test("Loop", "LoopStability", loop_test)

    print("\n=== CAPABILITY REPORT ===")
    print(json.dumps(report, indent=4))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("CRITICAL ERROR:", str(e))
        traceback.print_exc()
