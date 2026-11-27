import os, requests
from datetime import datetime, timedelta, timezone

TD_KEY   = os.environ["ef6e48af471e43e7a902c87d69ac0110"]
TG_TOKEN = os.environ["9114740011:AAGuWvMn9aFhP8NKuCjmoqQnyc-It4B_TwA"]
TG_CHAT  = os.environ["6203493438"]
SYMBOL, INTERVAL, MINS = "XAU/USD", "5min", 5
PERIOD, MULT = 20, 3.5
STATE = "last_sent.txt"

def tg(text):
    r = requests.post(f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage",
                      json={"chat_id": TG_CHAT, "text": text}, timeout=15)
    print("telegram:", r.status_code)

def ema(vals, n):
    a = 2.0 / (n + 1); out = []; e = None
    for v in vals:
        e = v if e is None else a * v + (1 - a) * e
        out.append(e)
    return out

def signals(close):
    d = [0.0] + [abs(close[i] - close[i-1]) for i in range(1, len(close))]
    rng = [x * MULT for x in ema(ema(d, PERIOD), PERIOD * 2 - 1)]
    filt = close[0]; fdir = 0; cond = 0; sig = [None] * len(close)
    for i in range(1, len(close)):
        src, r, pf = close[i], rng[i], filt
        if src - r > pf: filt = src - r
        if src + r < pf: filt = src + r
        if filt > pf: fdir = 1
        elif filt < pf: fdir = -1
        longC  = src > filt and fdir == 1
        shortC = src < filt and fdir == -1
        prev = cond
        if longC: cond = 1
        elif shortC: cond = -1
        if longC and prev == -1: sig[i] = "BUY"
        if shortC and prev == 1: sig[i] = "SELL"
    return sig

r = requests.get("https://api.twelvedata.com/time_series", params={
    "symbol": SYMBOL, "interval": INTERVAL, "outputsize": 500,
    "order": "asc", "timezone": "UTC", "apikey": TD_KEY}, timeout=20).json()
if "values" not in r:
    raise SystemExit(str(r))

now = datetime.now(timezone.utc).replace(tzinfo=None)
bars = [x for x in r["values"]
        if datetime.strptime(x["datetime"], "%Y-%m-%d %H:%M:%S")
        + timedelta(minutes=MINS) <= now]
close = [float(b["close"]) for b in bars]
sg = signals(close)

last = open(STATE).read().strip() if os.path.exists(STATE) else ""
if not last:
    open(STATE, "w").write(bars[-1]["datetime"])
    tg("✅ Setup OK - Range Filter alerts started")
    raise SystemExit("first run, state saved")

newest = last
for i in range(max(0, len(bars) - 3), len(bars)):
    t = bars[i]["datetime"]
    if sg[i] and t > last:
        icon = "🟢" if sg[i] == "BUY" else "🔴"
        tg(f"{icon} {sg[i]} | {SYMBOL} {INTERVAL} | {close[i]}")
        newest = max(newest, t)
open(STATE, "w").write(max(newest, bars[-1]["datetime"]))
print("done", bars[-1]["datetime"])
