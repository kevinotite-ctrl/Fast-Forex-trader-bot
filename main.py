import csv
import json
import logging
import os
import threading
import time
import warnings
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

import pandas as pd
import pytz
import requests
import telebot
from flask import Flask, request
from telebot import types

warnings.filterwarnings("ignore")
logging.getLogger().setLevel(logging.CRITICAL)
logging.getLogger("iqoptionapi").setLevel(logging.CRITICAL)
logging.disable(logging.ERROR)

BOT_TOKEN = os.getenv("BOT_TOKEN") or os.getenv("TELE_TOKEN")
OWNER_ID = int(os.getenv("OWNER_ID", "8659453018"))
CHANNEL_ID = os.getenv("CHANNEL_ID", "@KEVINTRAILBLAZE")
LAGOS_TZ = pytz.timezone("Africa/Lagos")

USERS_DB_FILE = "allowed_users.json"
ACCOUNTS_DB_FILE = "iq_accounts.json"

WELCOME_PHOTO = "https://images.unsplash.com/photo-1611974789855-9c2a0a7236a3?w=1080&q=80"
INTRO_PHOTO = "https://images.unsplash.com/photo-1621761191319-c6fb62004040?w=1080&q=80"
READY_PHOTO = "https://images.unsplash.com/photo-1611974789855-9c2a0a7236a3?w=1080&q=80"

if not BOT_TOKEN:
    print("ERROR: BOT_TOKEN missing")

bot = telebot.TeleBot(BOT_TOKEN, threaded=False)
app = Flask(__name__)

ENABLE_OTC = True
AUTO_TRADE_ENABLED = False
MAX_DAILY_TRADES = 500
MIN_CONFIDENCE = 88.0

REAL_NGN_BASE = 1400.0
PRACTICE_USD_BASE = 1.0
MARTINGALE_MULTIPLIERS = [1, 2, 4, 8]  # REAL NGN: 1400 -> 2800 -> 5600 -> 11200 then reset

REAL_PAIRS = [
    "EURUSD", "GBPUSD", "EURGBP", "AUDUSD", "USDCAD","EURJPY",
    "USDCHF", "EURAUD", "GBPCHF", "EURCHF", "NZDUSD","AUDJPY",
    "GBPAUD", "EURCAD", "AUDCAD", "GBPCAD", "AUDNZD","USDJPY",
]
OTC_PAIRS = [
    "EURUSD-OTC", "GBPUSD-OTC","EURGBP-OTC","EURJPY-OTC","GBPJPY-OTC"
]
PAIR_EMOJI = {
    "EURUSD": "🇪🇺 EUR/USD REAL", "GBPUSD": "🇬🇧 GBP/USD REAL", "EURGBP": "🇪🇺 EUR/GBP REAL",
    "AUDUSD": "🇦🇺 AUD/USD REAL", "USDCAD": "🇺🇸 USD/CAD REAL", "USDCHF": "🇺🇸 USD/CHF REAL",
    "EURAUD": "🇪🇺 EUR/AUD REAL", "GBPCHF": "🇬🇧 GBP/CHF REAL", "EURCHF": "🇪🇺 EUR/CHF REAL",
    "NZDUSD": "🇳🇿 NZD/USD REAL", "GBPAUD": "🇬🇧 GBP/AUD REAL", "EURCAD": "🇪🇺 EUR/CAD REAL",
    "AUDCAD": "🇦🇺 AUD/CAD REAL", "GBPCAD": "🇬🇧 GBP/CAD REAL", "AUDNZD": "🇦🇺 AUD/NZD REAL",
    "EURUSD-OTC": "🇪🇺 EUR/USD OTC", "GBPUSD-OTC": "🇬🇧 GBP/USD OTC", "EURGBP-OTC": "🇪🇺 EUR/GBP OTC",
    "AUDUSD-OTC": "🇦🇺 AUD/USD OTC", "USDCHF-OTC": "🇺🇸 USD/CHF OTC", "EURAUD-OTC": "🇪🇺 EUR/AUD OTC",
    "GBPAUD": "🇬🇧 GBP/AUD OTC", "NZDUSD-OTC": "🇳🇿 NZD/USD OTC", "GBPCHF-OTC": "🇬🇧 GBP/CHF OTC",
    "EURCHF-OTC": "🇪🇺 EUR/CHF OTC", "USDCAD-OTC": "🇺🇸 USD/CAD OTC", "AUDCAD-OTC": "🇦🇺 AUD/CAD OTC",
    "EURCAD-OTC": "🇪🇺 EUR/CAD OTC",
}

WELCOME_TEXT = (
    "🔥🔥🔥 WELCOME TO TRAILBLAZER SIGNALS 🔥🔥🔥\n"
    "━━━━━━━━━━━━━━━━━━\n"
    "👋 Welcome Trader! You have arrived at the right place.\n\n"
    "🥇 WHAT WE DO HERE\n"
    "📈 Forex Sniper Signals\n"
    "🎯 88%+ Accuracy Only\n"
    "🧠 Smart System That Learns From Every Win and Loss\n"
    "💰 Martingale 1-2-4-8 (₦1,400 -> ₦2,800 -> ₦5,600 -> ₦11,200) To Recover Losses\n\n"
    "📜 CHANNEL RULES\n"
    "✅ 1. Follow The Stake - ₦1,400, ₦2,800, ₦5,600, ₦11,200 ($1, $2, $4, $8) - Do Not Be Greedy\n"
    "✅ 2. Do Not Overtrade - Maximum 30 Signals Per Day\n"
    "✅ 3. Enter Exactly At The Entry Time\n"
    "✅ 4. Press WIN or LOSS After Every Trade\n"
    "❌ 5. No Spam, No Direct Message To Admin For Signals\n"
    "❌ 6. Do Not Borrow Money To Trade\n\n"
    "🚀 NEW HERE? Type /intro For A Full Guide\n"
    "📊 Type /status To See Today's Result\n"
    "📢 Channel: @KEVINTRAILBLAZE\n\n"
    "━━━━━━━━━━━━━━━━━━\n"
    "💪 Good Luck Trader! Let Us Grow Together! 🤑\n"
    "🏆 TRAILBLAZER - WE MOVE! 🔥"
)

INTRO_TEXT = (
    "📚📚 TRAILBLAZER INTRO 📚📚\n"
    "━━━━━━━━━━━━━━━━━━\n"
    "💱 WHAT IS FOREX?\n"
    "Forex Means Foreign Exchange. You Predict If One Currency Will Go UP ⬆️ Or DOWN ⬇️ Against Another.\n"
    "Example: EUR/USD - Euro Against Dollar.\n"
    "If Euro Is Strong, Press BUY / CALL 🟢\n"
    "If Euro Is Weak, Press SELL / PUT 🔴\n\n"
    "📈 HOW DO YOU MAKE MONEY?\n"
    "1️⃣ Enter With A Stake For Example ₦1,400 ($1)\n"
    "2️⃣ If You Are Correct, IQ Option Pays You ~85% Back 🤑\n"
    "3️⃣ If You Are Wrong, We Use Martingale ₦1,400 ➡️ ₦2,800 ➡️ ₦5,600 ➡️ ₦11,200 To Recover\n\n"
    "🚀 HOW TO START ON IQ OPTION\n"
    "━━━━━━━━━━━━━━━━━━\n"
    "1️⃣ CREATE ACCOUNT\n"
    "Go To iqoption.com -> Sign Up -> Email And Password\n\n"
    "2️⃣ VERIFY EMAIL 📧\n"
    "Open Your Email, Click The Verification Link\n\n"
    "3️⃣ PRACTICE WITH DEMO 🎮\n"
    "IQ Option Will Give You $10,000 DEMO. Practice For 2 To 3 Days, No Real Money.\n\n"
    "4️⃣ VERIFY ACCOUNT (KYC) 🪪\n"
    "Profile -> Verification -> Upload ID And Selfie\n\n"
    "5️⃣ DEPOSIT 💳\n"
    "Deposit -> Card / Bank / USDT -> Start With At Least ₦21,000 ($15)\n\n"
    "6️⃣ TRADE WITH US 🔥\n"
    "Open IQ Option App -> EUR/USD -> Wait For Signal -> Enter At ENTRY TIME\n\n"
    "⚠️ RULES:\n"
    "• No Overtrade - Maximum 30 Per Day\n"
    "• Follow Stake - ₦1,400, ₦2,800, ₦5,600, ₦11,200\n"
    "• Trading Has Risk, Only Trade Money You Can Afford To Lose\n\n"
    "📢 Channel: @KEVINTRAILBLAZE\n"
    "👋 Welcome Again! Let Us Go! 🚀"
)

STATS = {"balance": 0.0, "real_balance": 0.0, "wins": 0, "loss": 0, "streak": 0, "daily_trades": 0, "daily_date": ""}
user_states = {}
AUTO_STATE = {}
IQ_LOCK = threading.RLock()
SIGNAL_LOCK = threading.Lock()
SESSION_LOCK = threading.Lock()
COPY_LOCK = threading.RLock()
IQ_CONNECTED = False
iq = None

ACTIVE_CLIENTS = {}
user_accounts = {}
COPY_SUBSCRIBERS = {}  # chat_id (int) -> {"enabled": bool, "stake": float or None, "risk_pct": float}

PAYOUT_CACHE = {}
PAYOUT_TIME = 0.0
OTC_SESSION_RESULTS = []
OTC_MARTI = {
    "loss_streak": 0,
    "base": PRACTICE_USD_BASE,
    "bal": "PRACTICE",
    "currency": "USD",
    "levels": MARTINGALE_MULTIPLIERS,
}
PULLBACK_STATE = {}
ACTIVE_SIGNAL = {
    "active": False, "pair": None, "dir": None, "conf": 0, "rsi": 0, "adx": 0,
    "started": 0, "day": "", "price": 0, "sl": 0, "tp1": 0, "tp2": 0, "expiry": 120
}
POST_SESSION_REST_SEC = 180
SKIP_COOLDOWN = 120
SESSION_STATE = {
    "active": False,
    "in_pullback": False,
    "rest_until": 0.0,
}
LAST_GLOBAL_SIGNAL = {"time": 0.0}
DAILY_SUMMARY_SENT = ""
MARKET_GOOD_SENT = {"date": "", "last_alert": 0.0}
MORNING_GREET_SENT = ""
NEWS_CACHE = {"data": [], "time": 0.0}
PAIR_BRAIN = {}

# Marathon state (no TP/SL, pre-launch target expiration + custom input, standalone auto Quick-Trade)
ACTIVE_MARATHONS = {}
PENDING_MARATHON_CONFIGS = {}
MARATHON_LOG_FILE = "otc_marathon_log.csv"
MARATHON_RISK_PRESETS = {
    "conservative": {
        "label": "🛡 Conservative (1%)",
        "base_pct": 0.01,
        "martingale_mult": 1.95,
    },
    "balanced": {
        "label": "⚖️ Balanced (2%)",
        "base_pct": 0.02,
        "martingale_mult": 2.15,
    },
    "aggressive": {
        "label": "🔥 Aggressive (3%)",
        "base_pct": 0.03,
        "martingale_mult": 2.25,
    },
}
MARATHON_EXPIRY_OPTIONS = [
    (30, "30s"),
    (60, "1m"),
    (120, "2m"),
    (180, "3m"),
    (300, "5m"),
]
MARATHON_DEFAULT_OTC_PAIRS = [
    "EURUSD-OTC",
    "GBPUSD-OTC",
    "EURGBP-OTC",
    "EURJPY-OTC",
    "GBPJPY-OTC"
]


# =========================================================
# PERSISTENT USERS & MULTI-ACCOUNT HELPERS
# =========================================================
def _load_allowed_users() -> set:
    users = {int(OWNER_ID)}
    if os.path.exists(USERS_DB_FILE):
        try:
            with open(USERS_DB_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    for uid in data:
                        users.add(int(uid))
        except Exception as e:
            print(f"Load allowed_users err: {e}")
    return users


def _save_allowed_users(users: set):
    clean = sorted({int(u) for u in users} | {int(OWNER_ID)})
    try:
        with open(USERS_DB_FILE, "w", encoding="utf-8") as f:
            json.dump(clean, f, indent=2)
    except Exception as e:
        print(f"Save allowed_users err: {e}")


ALLOWED_USERS = _load_allowed_users()


def is_owner(uid) -> bool:
    try:
        return int(uid) == int(OWNER_ID)
    except Exception:
        return False


def is_allowed(uid) -> bool:
    try:
        return int(uid) in ALLOWED_USERS
    except Exception:
        return False


def add_allowed_user(uid) -> bool:
    u = int(uid)
    if u in ALLOWED_USERS:
        return False
    ALLOWED_USERS.add(u)
    _save_allowed_users(ALLOWED_USERS)
    return True


def remove_allowed_user(uid) -> bool:
    u = int(uid)
    if u == int(OWNER_ID) or u not in ALLOWED_USERS:
        return False
    ALLOWED_USERS.remove(u)
    _save_allowed_users(ALLOWED_USERS)
    return True


def _load_accounts_db() -> dict:
    if os.path.exists(ACCOUNTS_DB_FILE):
        try:
            with open(ACCOUNTS_DB_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return data
        except Exception as e:
            print(f"Load iq_accounts err: {e}")
    return {}


def _save_accounts_db(db: dict):
    try:
        with open(ACCOUNTS_DB_FILE, "w", encoding="utf-8") as f:
            json.dump(db, f, indent=2)
    except Exception as e:
        print(f"Save iq_accounts err: {e}")


def _close_iq_client_safely(client):
    if not client:
        return
    try:
        if getattr(client, "api", None) and getattr(client.api, "wss", None):
            client.api.wss.close()
    except Exception:
        pass
    try:
        if getattr(client, "api", None) and hasattr(client.api, "close"):
            client.api.close()
    except Exception:
        pass


def get_active_email(cid: int):
    entry = ACTIVE_CLIENTS.get(int(cid))
    if entry and entry.get("email"):
        return entry["email"]
    ud = user_accounts.get(int(cid))
    if not ud or not ud.get("active"):
        return None
    if ud["active"] in ud.get("accounts", {}):
        return ud["active"]
    return None


def get_user_mode(cid: int) -> str:
    target_cid = int(cid)
    ud = user_accounts.get(target_cid)
    if ud and ud.get("active") in ud.get("accounts", {}):
        return str(ud["accounts"][ud["active"]].get("mode") or OTC_MARTI["bal"]).upper()
    entry = ACTIVE_CLIENTS.get(target_cid)
    if entry and entry.get("mode"):
        return str(entry["mode"]).upper()
    return str(OTC_MARTI.get("bal", "PRACTICE")).upper()


def is_real_mode(cid: int = None) -> bool:
    if cid is not None and int(cid) != int(OWNER_ID):
        return get_user_mode(int(cid)) == "REAL"
    return str(OTC_MARTI.get("bal", "PRACTICE")).upper() == "REAL"


def sync_currency_config():
    if is_real_mode(OWNER_ID):
        OTC_MARTI["bal"] = "REAL"
        OTC_MARTI["currency"] = "NGN"
        OTC_MARTI["base"] = REAL_NGN_BASE
    else:
        OTC_MARTI["bal"] = "PRACTICE"
        OTC_MARTI["currency"] = "USD"
        OTC_MARTI["base"] = PRACTICE_USD_BASE


def get_active_currency_symbol(cid: int = None) -> str:
    return "₦" if is_real_mode(cid) else "$"


def format_money(amount: float, cid: int = None) -> str:
    if is_real_mode(cid):
        return f"₦{float(amount):,.0f}"
    return f"${float(amount):,.2f}"


def get_martingale_sequence_str() -> str:
    base = REAL_NGN_BASE if is_real_mode(OWNER_ID) else PRACTICE_USD_BASE
    return " -> ".join(format_money(base * m, OWNER_ID) for m in OTC_MARTI["levels"])


def get_current_stake() -> float:
    sync_currency_config()
    idx = max(0, min(OTC_MARTI["loss_streak"], len(OTC_MARTI["levels"]) - 1))
    return round(OTC_MARTI["base"] * OTC_MARTI["levels"][idx], 2)


def get_lagos_now():
    return datetime.now(LAGOS_TZ)


def get_lagos_day():
    return get_lagos_now().strftime("%Y-%m-%d")


def is_real_hours():
    try:
        now = get_lagos_now()
        if now.weekday() >= 5:
            return False
        return 7 <= now.hour < 20
    except Exception:
        now = datetime.now(timezone.utc) + timedelta(hours=1)
        if now.weekday() >= 5:
            return False
        return 7 <= now.hour < 20


def get_rest_remaining() -> float:
    with SESSION_LOCK:
        return max(0.0, SESSION_STATE["rest_until"] - time.time())


def is_in_post_session_rest() -> bool:
    return get_rest_remaining() > 0.0


def begin_trading_session():
    with SESSION_LOCK:
        SESSION_STATE["active"] = True
        SESSION_STATE["in_pullback"] = False
        SESSION_STATE["rest_until"] = 0.0


def set_pullback_active(active: bool):
    with SESSION_LOCK:
        SESSION_STATE["in_pullback"] = active


def finish_trading_session_and_rest(rest_seconds: int = POST_SESSION_REST_SEC):
    now_ts = time.time()
    with SESSION_LOCK:
        SESSION_STATE["active"] = False
        SESSION_STATE["in_pullback"] = False
        SESSION_STATE["rest_until"] = now_ts + rest_seconds
    LAST_GLOBAL_SIGNAL["time"] = now_ts
    clear_signal()


def get_mode_text(cid: int = OWNER_ID):
    target_cid = int(cid) if cid is not None else int(OWNER_ID)
    sync_currency_config()
    mode = "AUTO-TRADE" if AUTO_TRADE_ENABLED else "MANUAL SIGNAL"
    bal_mode = get_user_mode(target_cid)
    cur = get_user_currency(target_cid)
    bal = f"{bal_mode} ({cur})"
    otc_txt = "OTC: ON" if ENABLE_OTC else "OTC: OFF"
    sess = "REAL SIGNAL (7AM-8PM)" if is_real_hours() else "OUTSIDE REAL HOURS (7AM-8PM)"
    rest_rem = int(get_rest_remaining())
    rest_txt = f" | REST {rest_rem}s" if rest_rem > 0 else ""

    acc_email = get_active_email(target_cid)
    if acc_email:
        acc_txt = f" | ACC: {acc_email}"
    elif target_cid == int(OWNER_ID):
        acc_txt = " | ACC: Not connected"
    else:
        acc_txt = " | ACC: Not logged in (use /connect)"

    return f"{mode} | {otc_txt} | {bal} | {sess}{rest_txt}{acc_txt}"


def check_and_reset_new_day():
    today = get_lagos_day()
    if STATS["daily_date"] != today:
        STATS["daily_date"] = today
        STATS["daily_trades"] = 0
        ACTIVE_SIGNAL.update({
            "active": False, "pair": None, "dir": None, "conf": 0, "rsi": 0, "adx": 0,
            "started": 0, "day": "", "price": 0, "sl": 0, "tp1": 0, "tp2": 0, "expiry": 120
        })
        PULLBACK_STATE.clear()
        OTC_MARTI["loss_streak"] = 0
        with SESSION_LOCK:
            SESSION_STATE["active"] = False
            SESSION_STATE["in_pullback"] = False
            SESSION_STATE["rest_until"] = 0.0
        return True
    if ACTIVE_SIGNAL["active"] and ACTIVE_SIGNAL.get("day") and ACTIVE_SIGNAL["day"] != today:
        ACTIVE_SIGNAL.update({
            "active": False, "pair": None, "dir": None, "conf": 0, "rsi": 0, "adx": 0,
            "started": 0, "day": "", "price": 0, "sl": 0, "tp1": 0, "tp2": 0, "expiry": 120
        })
        PULLBACK_STATE.clear()
        OTC_MARTI["loss_streak"] = 0
        with SESSION_LOCK:
            SESSION_STATE["active"] = False
            SESSION_STATE["in_pullback"] = False
            SESSION_STATE["rest_until"] = 0.0
        return True
    return False


def can_trade_today():
    check_and_reset_new_day()
    return STATS["daily_trades"] < MAX_DAILY_TRADES


def count_trade():
    check_and_reset_new_day()
    STATS["daily_trades"] += 1


def is_signal_active():
    check_and_reset_new_day()
    with SESSION_LOCK:
        if SESSION_STATE["active"] or SESSION_STATE["in_pullback"]:
            return True
    if ACTIVE_SIGNAL["active"] and ACTIVE_SIGNAL.get("started"):
        max_age = max(ACTIVE_SIGNAL.get("expiry", 120) + 900, 1200)
        if time.time() - ACTIVE_SIGNAL["started"] > max_age:
            finish_trading_session_and_rest(POST_SESSION_REST_SEC)
    return ACTIVE_SIGNAL["active"]


def can_start_new_scan_or_signal() -> bool:
    check_and_reset_new_day()
    if ACTIVE_MARATHONS:
        return False
    if not can_trade_today():
        return False
    if is_signal_active():
        return False
    with SESSION_LOCK:
        if SESSION_STATE["active"] or SESSION_STATE["in_pullback"]:
            return False
        if time.time() < SESSION_STATE["rest_until"]:
            return False
    return True


def start_signal(pair, dir_, conf=0, rsi=0, adx=0, price=0, sl=0, tp1=0, tp2=0, expiry=120):
    check_and_reset_new_day()
    ACTIVE_SIGNAL.update({
        "active": True, "pair": pair, "dir": dir_, "conf": conf, "rsi": rsi,
        "adx": adx, "started": time.time(), "day": get_lagos_day(), "price": price,
        "sl": sl, "tp1": tp1, "tp2": tp2, "expiry": expiry
    })
    begin_trading_session()


def clear_signal():
    ACTIVE_SIGNAL.update({
        "active": False, "pair": None, "dir": None, "conf": 0, "rsi": 0, "adx": 0,
        "started": 0, "day": "", "price": 0, "sl": 0, "tp1": 0, "tp2": 0, "expiry": 120
    })


def load_brain():
    global PAIR_BRAIN
    try:
        with open("brain.json", "r") as f:
            PAIR_BRAIN = json.load(f)
    except Exception:
        PAIR_BRAIN = {}


def save_brain():
    try:
        with open("brain.json", "w") as f:
            json.dump(PAIR_BRAIN, f)
    except Exception:
        pass


def get_pair_stats(pair):
    if pair not in PAIR_BRAIN:
        PAIR_BRAIN[pair] = {
            "wins": 0, "loss": 0, "history": [], "blocked_until": 0, "score_boost": 0,
            "hour_stats": {}, "rsi_wins": [], "rsi_loss": [],
            "best_hour": None, "worst_hour": None, "best_rsi_range": None
        }
    s = PAIR_BRAIN[pair]
    s.setdefault("hour_stats", {})
    s.setdefault("rsi_wins", [])
    s.setdefault("rsi_loss", [])
    s.setdefault("history", [])
    s.setdefault("blocked_until", 0)
    s.setdefault("score_boost", 0)
    return s


def get_pair_winrate(pair):
    s = get_pair_stats(pair)
    total = s["wins"] + s["loss"]
    if total < 3:
        return None
    return s["wins"] / total * 100


def is_pair_blocked(pair):
    s = get_pair_stats(pair)
    return time.time() < s.get("blocked_until", 0)


def record_brain(pair, won, conf, rsi, adx):
    s = get_pair_stats(pair)
    hour = str(get_lagos_now().hour)
    if won:
        s["wins"] += 1
        STATS["streak"] = STATS["streak"] + 1 if STATS["streak"] >= 0 else 1
    else:
        s["loss"] += 1
        STATS["streak"] = STATS["streak"] - 1 if STATS["streak"] <= 0 else -1

    s["hour_stats"].setdefault(hour, {"wins": 0, "loss": 0})
    if won:
        s["hour_stats"][hour]["wins"] += 1
        s["rsi_wins"].append(rsi)
    else:
        s["hour_stats"][hour]["loss"] += 1
        s["rsi_loss"].append(rsi)

    s["rsi_wins"] = s["rsi_wins"][-30:]
    s["rsi_loss"] = s["rsi_loss"][-30:]
    s["history"].append({
        "win": won, "conf": conf, "rsi": rsi, "adx": adx,
        "time": time.time(), "hour": hour
    })
    s["history"] = s["history"][-30:]

    best_h = None
    best_wr = 0.0
    worst_h = None
    worst_wr = 100.0
    for h, st in s["hour_stats"].items():
        total = st["wins"] + st["loss"]
        if total >= 3:
            wr = st["wins"] / total * 100
            if wr > best_wr:
                best_wr = wr
                best_h = h
            if wr < worst_wr:
                worst_wr = wr
                worst_h = h
    s["best_hour"] = best_h
    s["worst_hour"] = worst_h

    if len(s["rsi_wins"]) >= 5:
        avg_win_rsi = sum(s["rsi_wins"]) / len(s["rsi_wins"])
        s["best_rsi_range"] = [avg_win_rsi - 7, avg_win_rsi + 7]

    wr = get_pair_winrate(pair)
    total = s["wins"] + s["loss"]
    if wr is not None and total >= 5:
        if wr < 40:
            s["blocked_until"] = time.time() + 7200
            s["score_boost"] = -15
        elif wr < 50:
            s["score_boost"] = -8
        elif wr >= 65:
            s["score_boost"] = 8
            s["blocked_until"] = 0
        elif wr >= 55:
            s["score_boost"] = 3
        else:
            s["score_boost"] = 0
    save_brain()


def get_hour_boost(pair):
    s = get_pair_stats(pair)
    hour = str(get_lagos_now().hour)
    st = s.get("hour_stats", {}).get(hour)
    if not st:
        return 0, ""
    total = st["wins"] + st["loss"]
    if total < 3:
        return 0, ""
    wr = st["wins"] / total * 100
    if wr >= 70:
        return 8, f"🧠 Best Hour {hour}:00 {wr:.0f}%"
    if wr >= 60:
        return 4, f"🧠 Good Hour {hour}:00 {wr:.0f}%"
    if wr < 40:
        return -10, f"🧠 Bad Hour {hour}:00 {wr:.0f}%"
    if wr < 50:
        return -5, f"🧠 Weak Hour {hour}:00 {wr:.0f}%"
    return 0, ""


def get_pair_rsi_boost(pair, current_rsi):
    s = get_pair_stats(pair)
    rng = s.get("best_rsi_range")
    if not rng or len(s.get("rsi_wins", [])) < 5:
        return 0, ""
    low, high = rng
    if low <= current_rsi <= high:
        return 6, f"🧠 RSI Sweet Spot {current_rsi:.0f}"
    dist = min(abs(current_rsi - low), abs(current_rsi - high))
    if dist > 15:
        return -6, f"🧠 RSI Off {current_rsi:.0f}"
    return 0, ""


load_brain()


def send_to_channel_sync(text):
    try:
        bot.send_message(CHANNEL_ID, text, parse_mode="Markdown")
    except Exception as e:
        print(f"channel send err {e}")


def send_photo_to_channel_sync(photo_url, caption):
    try:
        bot.send_photo(CHANNEL_ID, photo_url, caption=caption, parse_mode="Markdown")
    except Exception as e:
        print(f"photo channel err {e}")
        try:
            bot.send_message(CHANNEL_ID, caption, parse_mode="Markdown")
        except Exception:
            pass


def format_channel_signal(pair, dir_, conf, price, entry_time_txt, expiry=120):
    if dir_ == "CALL":
        action = "🟢 BUY / CALL ⬆️"
        meaning = "The Price Is Expected To Go UP, So Press The GREEN BUY / CALL Button In IQ Option"
    else:
        action = "🔴 SELL / PUT ⬇️"
        meaning = "The Price Is Expected To Go DOWN, So Press The RED SELL / PUT Button In IQ Option"
    pair_name = PAIR_EMOJI.get(pair, pair)
    price_txt = f"{price:.5f}" if price and price != 0 else "Market Price"
    expiry_min = max(1, int(expiry // 60)) if expiry else 2
    return f"""🔥🔥🔥 TRAILBLAZER SIGNAL 🔥🔥🔥

💱 Pair: {pair_name}
📊 Signal: {action}
🎯 Confidence: {conf:.0f}%

💡 What It Means:
{meaning}

━━━━━━━━━━━━━━━━━━
⏰ ENTRY TIME: {entry_time_txt}
💰 ENTRY PRICE: {price_txt}
💵 STAKE: ₦1,400 / $1 (Next: ₦2,800 / $2 -> ₦5,600 / $4 -> ₦11,200 / $8)
⏱️ EXPIRY: {expiry_min} Minutes - Use The Same Expiry As Shown Here
━━━━━━━━━━━━━━━━━━

👣 HOW TO TRADE THIS SIGNAL (STEP BY STEP):
1️⃣ Open The IQ Option App
2️⃣ Search For {pair}
3️⃣ Wait Until The Time Reaches {entry_time_txt}
4️⃣ Set Expiry To {expiry_min} Minutes
5️⃣ Press {action}
6️⃣ Enter With ₦1,400 ($1) And Wait For {expiry_min} Minutes

⚠️ RULES:
✅ Enter Exactly At The Entry Time, Do Not Enter Late
✅ Do Not Be Greedy - Follow ₦1,400, ₦2,800, ₦5,600, ₦11,200 ($1, $2, $4, $8) Only
✅ If You Win, Go Back To ₦1,400 ($1)
❌ Do Not Overtrade

📢 Channel: @KEVINTRAILBLAZE
Good Luck! 💪🤑
"""


def format_channel_pullback_signal(pair, dir_, entry_time_txt, level_idx=1, amount=2800.0, expiry=120):
    action = "🟢 BUY / CALL ⬆️" if dir_ == "CALL" else "🔴 SELL / PUT ⬇️"
    pair_name = PAIR_EMOJI.get(pair, pair)
    level_names = ["", "Martingale 1", "Martingale 2", "Martingale 3"]
    level_name = level_names[level_idx] if 1 <= level_idx <= 3 else f"Martingale {level_idx}"
    expiry_min = max(1, int(expiry // 60)) if expiry else 2
    mult = OTC_MARTI["levels"][level_idx] if 0 <= level_idx < len(OTC_MARTI["levels"]) else 2
    ngn_amt = REAL_NGN_BASE * mult
    usd_amt = PRACTICE_USD_BASE * mult
    return f"""🔁 {level_name.upper()} - {pair_name}

- 📊 {action}
- ⏰ Entry: {entry_time_txt}
- 💵 Stake: ₦{ngn_amt:,.0f} (${usd_amt:.0f})
- ⏱️ Expiry: {expiry_min} Min

- 👉 Open IQ Option -> Search {pair} -> Press {action} At Entry Time.

- 📢 @KEVINTRAILBLAZE
"""


def get_greeting():
    hour = get_lagos_now().hour
    if 5 <= hour < 12:
        return "🌅 GOOD MORNING TRAILBLAZER ☀️"
    if 12 <= hour < 17:
        return "☀️ GOOD AFTERNOON TRAILBLAZER 🔥"
    if 17 <= hour < 21:
        return "🌇 GOOD EVENING TRAILBLAZER 🌙"
    return "🌙 GOOD NIGHT TRAILBLAZER 💤"


def get_greeting_msg():
    hour = get_lagos_now().hour
    if 5 <= hour < 12:
        return "🌅 Rise And Shine! A New Day, New Money To Earn 💰\n☕ Grab Your Coffee, The Market Is Waking Up!"
    if 12 <= hour < 17:
        return "☀️ Afternoon Session! The Market Is Active 🔥\n💪 Stay Focused, Trailblazer!"
    if 17 <= hour < 21:
        return "🌇 Evening Session! Last Chance To Earn Before The Market Closes 🌙\n🎯 Let Us Finish Strong!"
    return "🌙 The Market Is Resting. Rest Your Mind, Trailblazer 💤\n💰 Tomorrow We Earn Again!"


def get_session_boost(pair):
    now = get_lagos_now()
    hour = now.hour + now.minute / 60.0
    if "-OTC" in pair:
        return 4, "⚡ OTC ACTIVE"
    if 8 <= hour < 11:
        if pair[:3] in ["EUR", "GBP", "CHF"] or pair[3:6] in ["EUR", "GBP", "CHF"]:
            return 8, "🇬🇧 LONDON OPEN"
        return 6, "🇬🇧 LONDON OPEN"
    if 14.5 <= hour < 17:
        return 10, "🇬🇧🇺🇸 LONDON + NY OVERLAP 🔥"
    if 14 <= hour < 14.5:
        return 4, "🇺🇸 NY PRE-OPEN"
    if 12 <= hour < 13.5:
        return -10, "😴 LUNCH DEAD ZONE"
    if 18 <= hour < 20:
        return -5, "🌙 EVENING SLOW"
    if 11 <= hour < 12:
        return 3, "🇬🇧 LONDON MORNING"
    if 17 <= hour < 18:
        return 2, "🇺🇸 NY AFTERNOON"
    return 0, "🌍 NORMAL"


def get_upcoming_news():
    try:
        if time.time() - NEWS_CACHE["time"] < 300:
            return NEWS_CACHE["data"]
        url = "https://nfs.faireconomy.media/ff_calendar_thisweek.xml"
        r = requests.get(url, timeout=10)
        if r.status_code != 200:
            return NEWS_CACHE["data"]
        root = ET.fromstring(r.content)
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        upcoming = []
        for event in root.findall("event"):
            try:
                title = (event.find("title").text or "").strip()
                country = (event.find("country").text or "").strip()
                impact = (event.find("impact").text or "").strip()
                date_str = (event.find("date").text or "").strip()
                time_str = (event.find("time").text or "").strip()
                if impact != "High":
                    continue
                if country not in ["USD", "EUR", "GBP", "AUD", "CAD", "NZD", "CHF"]:
                    continue
                dt = datetime.strptime(f"{date_str} {time_str}", "%m-%d-%Y %I:%M%p")
                dt_utc = dt + timedelta(hours=5)
                diff_min = (dt_utc - now).total_seconds() / 60.0
                if -15 <= diff_min <= 120:
                    upcoming.append({
                        "title": title, "country": country, "time_utc": dt_utc,
                        "in_min": int(diff_min), "impact": impact
                    })
            except Exception:
                continue
        NEWS_CACHE["data"] = upcoming
        NEWS_CACHE["time"] = time.time()
        return upcoming
    except Exception:
        return NEWS_CACHE["data"]


def is_news_blocking_pair(pair, minutes=30):
    if "-OTC" in pair:
        return None
    news = get_upcoming_news()
    if not news:
        return None
    base, quote = pair[:3], pair[3:6] if len(pair) >= 6 else ""
    for n in news:
        if n["country"] in [base, quote] and -15 <= n["in_min"] <= minutes:
            return n
    return None


def get_ready_text():
    now = get_lagos_now()
    _, sn = get_session_boost("EURUSD")
    news = get_upcoming_news()
    news_txt = (
        "✅ No High Impact News In Next 2 Hours - Clean Market"
        if not news
        else f"⚠️ {len(news)} High Impact News In Next 2 Hours - Bot Will Avoid Those Pairs"
    )
    return f"""🚀🚀🚀 GET READY TRAILBLAZERS 🚀🚀🚀

{get_greeting()}

⏰ Time: {now.strftime('%A, %d %b %Y - %H:%M WAT')}
⏰ Session: {sn}
📊 Mode: {get_mode_text(OWNER_ID)}
📰 News: {news_txt}
📅 Today: {STATS['daily_trades']}/{MAX_DAILY_TRADES} Trades Used

━━━━━━━━━━━━━━━━━━
✅ CHECKLIST - DO THIS NOW BEFORE SIGNALS START:
━━━━━━━━━━━━━━━━━━

1️⃣ OPEN IQ OPTION APP 📱
Open Your IQ Option App Now. Do Not Wait For The Signal To Open It.

2️⃣ CHECK YOUR BALANCE 💰
Make Sure You Have At Least ₦21,000 ($15 To $20) In Your Account.
If You Are On DEMO, Make Sure You Have $1,000+ Demo Balance.

3️⃣ CHECK YOUR INTERNET 🌐
Use Strong WiFi Or Mobile Data. A Slow Connection Can Make You Enter Late.

4️⃣ CHARGE YOUR PHONE 🔋
Charge Your Phone To At Least 50%. Do Not Miss A Signal Because Your Phone Died.

5️⃣ SET YOUR STAKE TO ₦1,400 ($1) 💵
Go To IQ Option -> Amount -> Set It To ₦1,400 ($1).
We Will Use Martingale: ₦1,400 -> ₦2,800 -> ₦5,600 -> ₦11,200 ($1 -> $2 -> $4 -> $8) If We Lose.

6️⃣ SET YOUR CHART TO 1 MINUTE 📊
For Forex Signals, Use 1 Minute Candles.

7️⃣ CLEAR YOUR MIND 🧠
No Distractions. Focus Only On The Signals.
Do Not Trade Other Pairs That We Did Not Call.

━━━━━━━━━━━━━━━━━━
📋 HOW TODAY WILL WORK:
━━━━━━━━━━━━━━━━━━
🎯 Only 88%+ Sniper Signals
💱 15 Forex Pairs + OTC Pairs
⏱️ Expiry Will Be Shown On Each Signal - Use The Exact Expiry
⏰ Enter Exactly At The Entry Time Shown
✅ If You WIN - Go Back To ₦1,400 ($1)
❌ If You LOSE - Wait For Martingale Signal (₦2,800, ₦5,600, ₦11,200)
⏭️ If You Miss A Signal - Skip It, Do Not Chase It

━━━━━━━━━━━━━━━━━━
⚠️ RULES FOR TODAY:
━━━━━━━━━━━━━━━━━━
✅ Follow The Stake - ₦1,400, ₦2,800, ₦5,600, ₦11,200 Only
✅ Maximum 30 Trades Today
✅ Enter At Entry Time Only
❌ Do Not Be Greedy - Do Not Increase Stake On Your Own
❌ Do Not Trade If You Are Angry Or Tired
❌ Do Not Borrow Money To Trade

━━━━━━━━━━━━━━━━━━
🔥 SIGNALS ARE COMING SOON - STAY READY! 🔥
📢 Channel: @KEVINTRAILBLAZE
Drop 🔥 In The Comments If You Are Ready!
"""


def _configure_proxy(api_client):
    proxy = os.getenv("PROXY_URL")
    if not proxy:
        return
    try:
        pc = proxy.replace("http://", "").replace("https://", "")
        if "@" in pc:
            up, hp = pc.split("@", 1)
            pu, pp = up.split(":", 1)
            ph, pt = hp.split(":", 1)
            api_client.set_proxy(proxy_type="http", host=ph, port=int(pt), user=pu, password=pp)
    except Exception:
        pass


def _connect_iq_client(email: str, password: str, mode: str = "PRACTICE"):
    from iqoptionapi.stable_api import IQ_Option
    client = IQ_Option(email, password)
    _configure_proxy(client)
    ok, reason = client.connect()
    connected = bool(ok) or bool(client.check_connect())
    if connected:
        try:
            client.change_balance(mode)
        except Exception:
            pass
        return True, client, "Connected"
    return False, None, str(reason or "Connection failed")


def get_active_client(cid: int = OWNER_ID):
    global iq, IQ_CONNECTED
    target_cid = int(cid) if cid is not None else int(OWNER_ID)
    ud = user_accounts.get(target_cid)
    active_email = ud.get("active") if ud else None

    if ud and active_email and active_email in ud.get("accounts", {}):
        acc = ud["accounts"][active_email]
        client = acc.get("api")
        mode = str(acc.get("mode") or OTC_MARTI["bal"]).upper()
        if client is not None:
            try:
                if client.check_connect():
                    try:
                        client.change_balance(mode)
                    except Exception:
                        pass
                    if target_cid == int(OWNER_ID):
                        iq = client
                        IQ_CONNECTED = True
                    return client
            except Exception:
                pass
            pwd = acc.get("password")
            if pwd:
                ok, new_client, _ = _connect_iq_client(active_email, pwd, mode)
                if ok and new_client:
                    _close_iq_client_safely(client)
                    acc["api"] = new_client
                    ACTIVE_CLIENTS[target_cid] = {"client": new_client, "email": active_email, "mode": mode}
                    if target_cid == int(OWNER_ID):
                        iq = new_client
                        IQ_CONNECTED = True
                    return new_client

    entry = ACTIVE_CLIENTS.get(target_cid)
    if entry and entry.get("client"):
        client = entry["client"]
        mode = str(entry.get("mode") or OTC_MARTI["bal"]).upper()
        try:
            if client.check_connect():
                try:
                    client.change_balance(mode)
                except Exception:
                    pass
                return client
        except Exception:
            pass

    if target_cid != int(OWNER_ID):
        return None

    if iq is not None:
        try:
            if iq.check_connect():
                IQ_CONNECTED = True
                return iq
        except Exception:
            pass

    if iq_reconnect():
        return iq
    return None


def save_user_account(cid: int, email: str, password: str, client, mode: str = None):
    global iq, IQ_CONNECTED
    target_cid = int(cid)
    sync_currency_config()
    chosen_mode = str(mode or OTC_MARTI["bal"]).upper()
    email_norm = (email or "").strip().lower()
    if target_cid not in user_accounts:
        user_accounts[target_cid] = {"active": email_norm, "accounts": {}}
    prev_acc = user_accounts[target_cid]["accounts"].get(email_norm)
    if prev_acc and prev_acc.get("api") and prev_acc.get("api") is not client:
        _close_iq_client_safely(prev_acc["api"])
    user_accounts[target_cid]["accounts"][email_norm] = {
        "api": client,
        "mode": chosen_mode,
        "password": password,
    }
    user_accounts[target_cid]["active"] = email_norm
    ACTIVE_CLIENTS[target_cid] = {"client": client, "email": email_norm, "mode": chosen_mode}
    if target_cid == int(OWNER_ID):
        iq = client
        IQ_CONNECTED = True
    try:
        client.change_balance(chosen_mode)
        time.sleep(0.3)
        bal = float(client.get_balance() or 0.0)
        if target_cid == int(OWNER_ID):
            STATS["real_balance"] = bal
            STATS["balance"] = bal
    except Exception:
        pass

    db = _load_accounts_db()
    rec = db.get(str(target_cid), {"active_email": email_norm, "accounts": {}})
    rec["active_email"] = email_norm
    rec["accounts"][email_norm] = {"email": email_norm, "password": password, "mode": chosen_mode}
    db[str(target_cid)] = rec
    _save_accounts_db(db)


def restore_saved_accounts():
    db = _load_accounts_db()
    if not isinstance(db, dict):
        return
    for cid_str, rec in db.items():
        try:
            cid = int(cid_str)
        except ValueError:
            continue
        accs = rec.get("accounts") or {}
        if not isinstance(accs, dict) or not accs:
            continue
        active_email = (rec.get("active_email") or "").strip().lower()
        for em, info in accs.items():
            em_norm = (em or info.get("email") or "").strip().lower()
            pwd = info.get("password")
            mode = str(info.get("mode") or OTC_MARTI["bal"]).upper()
            if not em_norm or not pwd:
                continue
            user_accounts.setdefault(cid, {"active": None, "accounts": {}})
            user_accounts[cid]["accounts"][em_norm] = {
                "api": None,
                "mode": mode,
                "password": pwd,
            }
            if em_norm == active_email or not user_accounts[cid]["active"]:
                user_accounts[cid]["active"] = em_norm


def background_iq():
    global iq, IQ_CONNECTED
    restore_saved_accounts()
    time.sleep(3)
    email = os.getenv("IQ_EMAIL")
    pwd = os.getenv("IQ_PASS")
    if not email or not pwd:
        print("IQ_EMAIL/PASS missing")
        return
    for _ in range(10):
        try:
            with IQ_LOCK:
                logging.disable(logging.CRITICAL)
                sync_currency_config()
                ok, client, _ = _connect_iq_client(email, pwd, OTC_MARTI["bal"])
                if ok and client:
                    save_user_account(OWNER_ID, email, pwd, client, OTC_MARTI["bal"])
                    bal = float(client.get_balance() or 0.0)
                    print(f"[IQ] SUCCESS {format_money(bal, OWNER_ID)} ({OTC_MARTI['bal']}) [{email}]")
                    return
            IQ_CONNECTED = False
            time.sleep(8)
        except Exception as e:
            print(f"[IQ] Fail {e}")
            IQ_CONNECTED = False
            time.sleep(10)


def iq_reconnect():
    global iq, IQ_CONNECTED
    ud = user_accounts.get(OWNER_ID)
    active_email = ud.get("active") if ud else None
    if ud and active_email and active_email in ud.get("accounts", {}):
        acc = ud["accounts"][active_email]
        pwd = acc.get("password")
        mode = acc.get("mode", OTC_MARTI["bal"])
        if pwd:
            try:
                with IQ_LOCK:
                    logging.disable(logging.CRITICAL)
                    ok, client, _ = _connect_iq_client(active_email, pwd, mode)
                    if ok and client:
                        save_user_account(OWNER_ID, active_email, pwd, client, mode)
                        bal = float(client.get_balance() or 0.0)
                        STATS["real_balance"] = bal
                        STATS["balance"] = bal
                        return True
            except Exception:
                pass

    email = os.getenv("IQ_EMAIL")
    pwd = os.getenv("IQ_PASS")
    if not email or not pwd:
        return False
    try:
        with IQ_LOCK:
            logging.disable(logging.CRITICAL)
            sync_currency_config()
            ok, client, _ = _connect_iq_client(email, pwd, OTC_MARTI["bal"])
            if ok and client:
                save_user_account(OWNER_ID, email, pwd, client, OTC_MARTI["bal"])
                bal = float(client.get_balance() or 0.0)
                STATS["real_balance"] = bal
                STATS["balance"] = bal
                return True
        IQ_CONNECTED = False
        return False
    except Exception:
        IQ_CONNECTED = False
        return False


def set_account_balance_mode(bal_type, cid: int = OWNER_ID):
    target_cid = int(cid)
    bal_type = "REAL" if str(bal_type).upper() == "REAL" else "PRACTICE"
    if target_cid == int(OWNER_ID):
        OTC_MARTI["bal"] = bal_type
        OTC_MARTI["loss_streak"] = 0
        sync_currency_config()

    ud = user_accounts.get(target_cid)
    active_email = ud.get("active") if ud else None
    if ud and active_email and active_email in ud.get("accounts", {}):
        ud["accounts"][active_email]["mode"] = bal_type
    if target_cid in ACTIVE_CLIENTS:
        ACTIVE_CLIENTS[target_cid]["mode"] = bal_type

    db = _load_accounts_db()
    if str(target_cid) in db:
        rec = db[str(target_cid)]
        em = active_email or rec.get("active_email")
        if em and em in rec.get("accounts", {}):
            rec["accounts"][em]["mode"] = bal_type
            _save_accounts_db(db)

    client = get_active_client(target_cid)
    if not client:
        return False, 0.0
    try:
        with IQ_LOCK:
            logging.disable(logging.CRITICAL)
            client.change_balance(bal_type)
            time.sleep(0.4)
            bal = float(client.get_balance() or 0.0)
            if target_cid == int(OWNER_ID):
                STATS["real_balance"] = bal
                STATS["balance"] = bal
            return True, bal
    except Exception:
        return False, 0.0


def get_real_balance(bal_type=None, cid: int = OWNER_ID):
    target_cid = int(cid) if cid is not None else int(OWNER_ID)
    target_mode = str(bal_type or get_user_mode(target_cid)).upper()
    client = get_active_client(target_cid)
    if not client:
        return STATS.get("real_balance", 0.0) if target_cid == int(OWNER_ID) else 0.0
    try:
        with IQ_LOCK:
            logging.disable(logging.CRITICAL)
            client.change_balance(target_mode)
            bal = float(client.get_balance() or 0.0)
            if target_cid == int(OWNER_ID):
                STATS["real_balance"] = bal
                STATS["balance"] = bal
            return bal
    except Exception:
        return STATS.get("real_balance", 0.0) if target_cid == int(OWNER_ID) else 0.0


def get_user_currency(cid: int) -> str:
    client = get_active_client(int(cid))
    if client:
        try:
            cur = client.get_currency()
            if cur:
                return str(cur).upper()
        except Exception:
            pass
    return "NGN" if is_real_mode(int(cid)) else "USD"


def format_user_money(cid: int, amount: float) -> str:
    cur = get_user_currency(int(cid))
    val = float(amount or 0.0)
    if cur == "NGN":
        return f"₦{val:,.0f}"
    return f"${val:,.2f}"


def get_payout(pair):
    global PAYOUT_CACHE, PAYOUT_TIME
    if time.time() - PAYOUT_TIME < 60 and pair in PAYOUT_CACHE:
        return PAYOUT_CACHE[pair]
    client = get_active_client(OWNER_ID)
    if not client:
        return PAYOUT_CACHE.get(pair, 0.85)
    try:
        with IQ_LOCK:
            logging.disable(logging.CRITICAL)
            all_p = client.get_all_profit()
        if isinstance(all_p, dict) and pair in all_p:
            for k in ["turbo", "blitz", "binary"]:
                if k in all_p[pair]:
                    val = float(all_p[pair][k])
                    if val > 1.0:
                        val = val / 100.0
                    PAYOUT_CACHE[pair] = val
                    PAYOUT_TIME = time.time()
                    return val
        return PAYOUT_CACHE.get(pair, 0.85)
    except Exception:
        return PAYOUT_CACHE.get(pair, 0.85)


def get_candles(pair, size=60, count=100):
    client = get_active_client(OWNER_ID)
    if not client:
        return None
    if pair not in REAL_PAIRS and pair not in OTC_PAIRS:
        return None
    for _ in range(3):
        try:
            with IQ_LOCK:
                logging.disable(logging.CRITICAL)
                c = client.get_candles(pair, size, count, time.time())
            if c and len(c) > 30:
                return pd.DataFrame(sorted(c, key=lambda x: x["from"]))
            time.sleep(0.4)
        except Exception:
            time.sleep(0.4)
    return None


def calc_rsi(closes, period=7):
    delta = closes.diff()
    gain = delta.where(delta > 0, 0.0)
    loss = -delta.where(delta < 0, 0.0)
    avg_gain = gain.ewm(alpha=1.0 / period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1.0 / period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, 1e-10)
    return 100.0 - (100.0 / (1.0 + rs))


def calc_atr(df, period=14):
    try:
        high = df["max"]
        low = df["min"]
        close = df["close"]
        tr1 = high - low
        tr2 = (high - close.shift()).abs()
        tr3 = (low - close.shift()).abs()
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        val = tr.rolling(period).mean().iloc[-1]
        return float(val) if pd.notna(val) else 0.0005
    except Exception:
        return 0.0005


def calc_adx_v12(df, period=14):
    try:
        high = df["max"]
        low = df["min"]
        close = df["close"]
        tr1 = high - low
        tr2 = (high - close.shift()).abs()
        tr3 = (low - close.shift()).abs()
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        atr = tr.rolling(period).mean()
        up = high - high.shift()
        down = low.shift() - low
        plus_dm = ((up > down) & (up > 0)) * up
        minus_dm = ((down > up) & (down > 0)) * down
        plus_di = 100.0 * (plus_dm.rolling(period).mean() / atr.replace(0, 1e-10))
        minus_di = 100.0 * (minus_dm.rolling(period).mean() / atr.replace(0, 1e-10))
        dx = 100.0 * ((plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, 1e-10))
        adx = dx.rolling(period).mean().iloc[-1]
        return (
            float(adx) if pd.notna(adx) else 0.0,
            float(plus_di.iloc[-1]) if pd.notna(plus_di.iloc[-1]) else 0.0,
            float(minus_di.iloc[-1]) if pd.notna(minus_di.iloc[-1]) else 0.0,
        )
    except Exception:
        return 0.0, 0.0, 0.0


def get_trend_and_expiry(df, df5, close, r7, r14, adx, macd_val, sig_val, mom1, mom3, stoch_val, c_now, upper, lower, is_green):
    trends = []
    trend_score = 0
    e9 = float(close.ewm(9).mean().iloc[-1])
    e21 = float(close.ewm(21).mean().iloc[-1])
    e50 = float(close.ewm(50).mean().iloc[-1])

    if e9 > e21 > e50:
        trends.append("📈 EMA Strong Uptrend")
        trend_score += 2
    elif e9 < e21 < e50:
        trends.append("📉 EMA Strong Downtrend")
        trend_score += 2
    elif e9 > e21:
        trends.append("↗️ EMA Weak Uptrend")
        trend_score += 1
    elif e9 < e21:
        trends.append("↘️ EMA Weak Downtrend")
        trend_score += 1
    else:
        trends.append("➡️ EMA Flat / Ranging")

    if df5 is not None and len(df5) >= 22:
        c5 = df5["close"]
        e9_5 = float(c5.ewm(9).mean().iloc[-1])
        e21_5 = float(c5.ewm(21).mean().iloc[-1])
        if e9_5 > e21_5:
            trends.append("📈 5M Uptrend")
        else:
            trends.append("📉 5M Downtrend")
        if (is_green and e9_5 > e21_5) or (not is_green and e9_5 < e21_5):
            trends.append("✅ 1M + 5M AGREE")
            trend_score += 3
        else:
            trends.append("⚠️ 1M vs 5M CONFLICT")
            trend_score -= 2

    if adx >= 35:
        trends.append(f"💪 ADX Very Strong {adx:.0f}")
        trend_score += 3
    elif adx >= 28:
        trends.append(f"🔥 ADX Strong {adx:.0f}")
        trend_score += 2
    elif adx >= 25:
        trends.append(f"👍 ADX OK {adx:.0f}")
        trend_score += 1
    else:
        trends.append(f"😴 ADX Weak {adx:.0f}")

    if macd_val > sig_val:
        trends.append("📈 MACD Bullish")
        trend_score += 1
    else:
        trends.append("📉 MACD Bearish")
        trend_score += 1

    if mom1 > 0.05:
        trends.append(f"🚀 Momentum +{mom1:.3f}%")
    elif mom1 < -0.05:
        trends.append(f"📉 Momentum {mom1:.3f}%")
    else:
        trends.append(f"🐢 Momentum Slow {mom1:.3f}%")

    if r7 > 70:
        trends.append(f"🔥 RSI Overbought {r7:.0f}")
    elif r7 < 30:
        trends.append(f"❄️ RSI Oversold {r7:.0f}")
    else:
        trends.append(f"✅ RSI Safe {r7:.0f}")

    if c_now > upper:
        trends.append("💥 BB Breakout Up")
    elif c_now < lower:
        trends.append("💥 BB Breakout Down")
    elif upper > lower and (upper - lower) / max(c_now, 1e-10) < 0.0005:
        trends.append("😴 BB Squeeze")
    else:
        trends.append("➡️ BB Inside")

    if trend_score >= 7:
        expiry, expiry_txt, trend_type = 300, "5 Min - STRONG TREND", "🔥 STRONG TREND"
    elif trend_score >= 5:
        expiry, expiry_txt, trend_type = 180, "3 Min - GOOD TREND", "📈 GOOD TREND"
    elif trend_score >= 3:
        expiry, expiry_txt, trend_type = 120, "2 Min - NORMAL TREND", "➡️ NORMAL TREND"
    elif trend_score >= 1:
        expiry, expiry_txt, trend_type = 60, "1 Min - WEAK / RANGING", "😴 WEAK / RANGING"
    else:
        expiry, expiry_txt, trend_type = 60, "1 Min - CONFLICT", "⚠️ CONFLICT TREND"

    return {
        "trends": trends,
        "trend_score": trend_score,
        "expiry": expiry,
        "expiry_txt": expiry_txt,
        "trend_type": trend_type,
    }


def analyze_sniper_v12(pair, sniper_mode=False):
    df = get_candles(pair, size=60, count=100)
    if df is None or len(df) < 55:
        return None
    try:
        df5 = get_candles(pair, size=300, count=50)
        close = df["close"]
        open_ = df["open"]
        high = df["max"]
        low = df["min"]

        ema9 = close.ewm(9).mean()
        ema21 = close.ewm(21).mean()
        ema50 = close.ewm(50).mean()
        rsi7 = calc_rsi(close, 7)
        rsi14 = calc_rsi(close, 14)
        atr = calc_atr(df, 14)
        adx, pdi, mdi = calc_adx_v12(df)

        ema12 = close.ewm(12).mean()
        ema26 = close.ewm(26).mean()
        macd = ema12 - ema26
        signal_line = macd.ewm(9).mean()
        macd_val = float(macd.iloc[-1])
        sig_val = float(signal_line.iloc[-1])

        sma20 = close.rolling(20).mean()
        std20 = close.rolling(20).std().fillna(0.0)
        upper = float((sma20 + 2 * std20).iloc[-1])
        lower = float((sma20 - 2 * std20).iloc[-1])

        low14 = low.rolling(14).min()
        high14 = high.rolling(14).max()
        rng14 = (high14 - low14).replace(0, 1e-10)
        stoch = 100.0 * (close - low14) / rng14
        stoch_val = float(stoch.iloc[-1]) if pd.notna(stoch.iloc[-1]) else 50.0

        c_now = float(close.iloc[-1])
        o_now = float(open_.iloc[-1])
        r7 = float(rsi7.iloc[-1])
        r14 = float(rsi14.iloc[-1])
        mom1 = (float(close.iloc[-1]) - float(close.iloc[-2])) / max(float(close.iloc[-2]), 1e-10) * 100.0
        mom3 = (float(close.iloc[-1]) - float(close.iloc[-4])) / max(float(close.iloc[-4]), 1e-10) * 100.0
        is_green = c_now >= o_now
        payout = get_payout(pair)

        score = 50.0
        reasons = []

        if is_pair_blocked(pair):
            return {
                "pair": pair, "dir": "CALL" if is_green else "PUT", "conf": 0.0,
                "rsi": r7, "adx": adx, "atr": atr, "price": c_now, "payout": payout,
                "expiry": 120, "reason": "Blocked by AI Brain", "trend_info": {}
            }

        bull_pts = 0
        bear_pts = 0
        if float(ema9.iloc[-1]) > float(ema21.iloc[-1]) > float(ema50.iloc[-1]):
            bull_pts += 2
        elif float(ema9.iloc[-1]) < float(ema21.iloc[-1]) < float(ema50.iloc[-1]):
            bear_pts += 2
        if macd_val > sig_val:
            bull_pts += 1
        else:
            bear_pts += 1
        if pdi > mdi:
            bull_pts += 1
        else:
            bear_pts += 1
        if is_green:
            bull_pts += 1
        else:
            bear_pts += 1

        sig = "CALL" if bull_pts >= bear_pts else "PUT"
        aligned_pts = bull_pts if sig == "CALL" else bear_pts
        score += aligned_pts * 5.0
        reasons.append(f"{sig} alignment ({aligned_pts}/5)")

        if adx >= 25:
            score += 8.0
            reasons.append(f"ADX {adx:.0f}")
        else:
            score -= 8.0
            reasons.append(f"Low ADX {adx:.0f}")

        if df5 is not None and len(df5) >= 22:
            c5 = df5["close"]
            up5 = float(c5.ewm(9).mean().iloc[-1]) > float(c5.ewm(21).mean().iloc[-1])
            if (sig == "CALL" and up5) or (sig == "PUT" and not up5):
                score += 8.0
                reasons.append("5M aligned")
            else:
                score -= 10.0
                reasons.append("5M conflict")

        if sig == "CALL" and 45 <= r7 <= 72 and 45 <= r14 <= 70:
            score += 5.0
        elif sig == "PUT" and 28 <= r7 <= 55 and 30 <= r14 <= 55:
            score += 5.0
        elif (sig == "CALL" and r7 > 80) or (sig == "PUT" and r7 < 20):
            score -= 6.0

        if sig == "CALL" and stoch_val < 85:
            score += 3.0
        elif sig == "PUT" and stoch_val > 15:
            score += 3.0

        if payout >= 0.80:
            score += 3.0
        else:
            score -= 10.0
            reasons.append(f"Payout {int(payout * 100)}%")

        s_boost, s_name = get_session_boost(pair)
        score += s_boost
        if s_name:
            reasons.append(s_name)

        pair_s = get_pair_stats(pair)
        score += pair_s.get("score_boost", 0)

        h_boost, h_txt = get_hour_boost(pair)
        score += h_boost
        if h_txt:
            reasons.append(h_txt)

        rsi_boost, rsi_txt = get_pair_rsi_boost(pair, r7)
        score += rsi_boost
        if rsi_txt:
            reasons.append(rsi_txt)

        if sniper_mode:
            score += 2.0

        conf = max(0.0, min(99.0, score))
        trend_info = get_trend_and_expiry(
            df, df5, close, r7, r14, adx, macd_val, sig_val, mom1, mom3, stoch_val, c_now, upper, lower, is_green
        )

        return {
            "pair": pair,
            "dir": sig,
            "conf": conf,
            "rsi": r7,
            "adx": adx,
            "atr": atr,
            "price": c_now,
            "payout": payout,
            "expiry": trend_info["expiry"],
            "reason": " | ".join(reasons[:4]),
            "trend_info": trend_info,
        }
    except Exception:
        return None


def legit_live_scan(cid, mid, pair):
    steps = [
        (0, "🚀 V18 Trailblazer Init...", 0.15),
        (20, f"🔌 Checking {pair}...", 0.2),
        (40, "📊 ADX + ATR + Brain + News + Session...", 0.25),
        (60, "📈 EMA + MACD + 5M Trend...", 0.2),
        (80, "💹 RSI + Stochastic + BB + Multi-Trend...", 0.2),
        (100, "🔒 SNIPER LOCKED!", 0.25),
    ]
    for pct, text, delay in steps:
        filled = int(pct // 5)
        bar = "█" * filled + "░" * (20 - filled)
        color = "🟥" if pct < 40 else "🟨" if pct < 80 else "🟩" if pct < 100 else "💎"
        txt = (
            f"{color} **Z-BOT V18 TRAILBLAZER** {color}\n\n"
            f"💱 {PAIR_EMOJI.get(pair, pair)}\n"
            f"💎 IQ: {'✅' if IQ_CONNECTED else '❌'} ({OTC_MARTI['bal']} {OTC_MARTI['currency']})\n\n"
            f"{bar} {pct}%\n\n🔍 {text}\n⏳ V18"
        )
        try:
            bot.edit_message_text(txt, cid, mid, parse_mode="Markdown")
        except Exception:
            pass
        time.sleep(delay)


def execute_iq_trade(pair, direction, amount, expiry_sec=120, cid: int = OWNER_ID):
    target_cid = int(cid)
    client = get_active_client(target_cid)
    if not client:
        return False, None, "IQ Option not connected"
    bal_mode = get_user_mode(target_cid)
    expiry_min = max(1, int(round(expiry_sec / 60.0)))
    iq_dir = "call" if str(direction).upper() == "CALL" else "put"
    try:
        with IQ_LOCK:
            logging.disable(logging.CRITICAL)
            client.change_balance(bal_mode)
            ok, trade_id = client.buy(float(amount), pair, iq_dir, expiry_min)
            if ok and trade_id and target_cid == int(OWNER_ID):
                STATS["daily_trades"] += 1
        if ok and trade_id:
            acc_lbl = get_active_email(target_cid) or bal_mode
            return True, trade_id, f"Placed {iq_dir.upper()} {format_money(amount, target_cid)} ({expiry_min}m) on {acc_lbl}"
        return False, None, f"Order rejected by IQ Option ({trade_id})"
    except Exception as e:
        return False, None, f"Trade error: {e}"


def _parse_win_response(res, stake: float, payout_rate: float):
    if res is None:
        return None, 0.0

    if isinstance(res, tuple):
        st_str = str(res[0] or "").strip().lower()
        profit = float(res[1] or 0.0)
        if st_str in ("win", "won") or profit > 0:
            pnl = profit if profit > 0 else round(float(stake) * float(payout_rate), 2)
            return "WIN", round(pnl, 2)
        if st_str in ("loose", "loss", "lost") or profit < 0:
            return "LOSS", -abs(float(stake))
        if st_str in ("equal", "draw", "refund"):
            return "WIN", 0.0
        return None, 0.0

    if isinstance(res, (int, float)):
        val = float(res)
        if val > 0:
            return "WIN", round(val, 2)
        if val < 0:
            return "LOSS", -abs(float(stake))
        return None, 0.0

    return None, 0.0


def wait_for_iq_result(trade_id, expiry_sec=120, cid: int = OWNER_ID):
    if not trade_id:
        return None
    time.sleep(min(expiry_sec + 5, 310))
    deadline = time.time() + 90
    while time.time() < deadline:
        client = get_active_client(cid)
        if not client:
            time.sleep(2)
            continue
        try:
            with IQ_LOCK:
                logging.disable(logging.CRITICAL)
                if hasattr(client, "check_win_v4"):
                    res = client.check_win_v4(trade_id)
                    status, _ = _parse_win_response(res, 1.0, 0.85)
                    if status == "WIN":
                        return True
                    if status == "LOSS":
                        return False
                if hasattr(client, "check_win_v3"):
                    profit = client.check_win_v3(trade_id)
                    if profit is not None and float(profit) != 0.0:
                        return float(profit) > 0
        except Exception:
            pass
        time.sleep(2)
    return None


def check_pullback_ready(pair, orig_dir):
    df = get_candles(pair, size=60, count=60)
    if df is None or len(df) < 25:
        return False, "No candles"
    close = df["close"]
    ema21 = close.ewm(21).mean()
    rsi7 = calc_rsi(close, 7)
    rsi14 = calc_rsi(close, 14)

    c_now = float(close.iloc[-1])
    e21_now = float(ema21.iloc[-1])
    r7_now = float(rsi7.iloc[-1])
    r7_prev = float(rsi7.iloc[-2])
    r14_now = float(rsi14.iloc[-1])
    dist_pct = abs(c_now - e21_now) / max(e21_now, 1e-10) * 100.0

    if orig_dir == "CALL":
        near_ema = dist_pct <= 0.12 and c_now >= e21_now * 0.9992
        rsi_ok = 35 <= r7_now <= 75 and 38 <= r14_now <= 72
        turning = r7_now >= r7_prev - 1.5
        if near_ema and rsi_ok and turning:
            return True, f"Pullback to 21 EMA ({dist_pct:.3f}%), RSI7 {r7_now:.1f}"
    else:
        near_ema = dist_pct <= 0.12 and c_now <= e21_now * 1.0008
        rsi_ok = 25 <= r7_now <= 65 and 28 <= r14_now <= 62
        turning = r7_now <= r7_prev + 1.5
        if near_ema and rsi_ok and turning:
            return True, f"Pullback to 21 EMA ({dist_pct:.3f}%), RSI7 {r7_now:.1f}"

    return False, f"Waiting pullback (dist {dist_pct:.3f}%, RSI7 {r7_now:.1f})"


def pullback_scanner_loop(cid, pair, orig_dir, expiry_sec=120, auto_execute=False):
    sync_currency_config()
    with SESSION_LOCK:
        if SESSION_STATE["in_pullback"] and PULLBACK_STATE.get(cid, {}).get("active"):
            return
        SESSION_STATE["active"] = True
        SESSION_STATE["in_pullback"] = True

    PULLBACK_STATE[cid] = {"active": True, "pair": pair, "dir": orig_dir}
    names = ["", "Martingale 1", "Martingale 2", "Martingale 3"]
    max_wait_sec = 300
    session_completed = False

    try:
        while PULLBACK_STATE.get(cid, {}).get("active"):
            sync_currency_config()
            idx = OTC_MARTI["loss_streak"]
            if idx <= 0 or idx >= len(OTC_MARTI["levels"]):
                OTC_MARTI["loss_streak"] = 0
                session_completed = True
                break

            stake = get_current_stake()
            lvl_name = names[idx] if idx < len(names) else f"Martingale {idx}"

            if is_news_blocking_pair(pair, minutes=15):
                bot.send_message(cid, f"📰 News near {pair} — pausing pullback scan for 30s.")
                time.sleep(30)
                continue

            ready, info = check_pullback_ready(pair, orig_dir)
            if not ready:
                started_wait = PULLBACK_STATE[cid].get("wait_started") or time.time()
                PULLBACK_STATE[cid]["wait_started"] = started_wait
                if time.time() - started_wait >= max_wait_sec:
                    ready = True
                    info = "Max pullback wait reached — executing level entry"
                else:
                    time.sleep(10)
                    continue

            PULLBACK_STATE[cid]["wait_started"] = None
            entry_dt = get_lagos_now() + timedelta(seconds=10 if auto_execute else 30)
            entry_txt = entry_dt.strftime("%H:%M:%S WAT")

            if CHANNEL_ID:
                send_to_channel_sync(
                    format_channel_pullback_signal(pair, orig_dir, entry_txt, level_idx=idx, amount=stake, expiry=expiry_sec)
                )

            if auto_execute and can_trade_today():
                bot.send_message(
                    cid,
                    f"🔁 **{lvl_name} Pullback Triggered ({pair})**\n📍 {info}\n💵 Placing auto stake **{format_money(stake)}** ({orig_dir})...",
                    parse_mode="Markdown"
                )
                ok, trade_id, msg = execute_iq_trade(pair, orig_dir, stake, expiry_sec=expiry_sec, cid=cid)
                if not ok:
                    bot.send_message(cid, f"⚠️ Auto-trade failed on {lvl_name}: {msg}")
                    time.sleep(15)
                    continue

                won = wait_for_iq_result(trade_id, expiry_sec=expiry_sec, cid=cid)
                if won is True:
                    record_brain(pair, True, ACTIVE_SIGNAL.get("conf", 88), ACTIVE_SIGNAL.get("rsi", 50), ACTIVE_SIGNAL.get("adx", 30))
                    STATS["wins"] += 1
                    OTC_MARTI["loss_streak"] = 0
                    PULLBACK_STATE[cid]["active"] = False
                    session_completed = True
                    bot.send_message(
                        cid,
                        f"✅ **{lvl_name} WON ({format_money(stake)}) on {pair}!**\n♻️ Martingale reset to **{format_money(OTC_MARTI['base'])}**.\n⏳ Resting **3 minutes** before next scan.",
                        parse_mode="Markdown"
                    )
                    return
                else:
                    record_brain(pair, False, ACTIVE_SIGNAL.get("conf", 88), ACTIVE_SIGNAL.get("rsi", 50), ACTIVE_SIGNAL.get("adx", 30))
                    STATS["loss"] += 1
                    OTC_MARTI["loss_streak"] += 1
                    if OTC_MARTI["loss_streak"] >= len(OTC_MARTI["levels"]):
                        OTC_MARTI["loss_streak"] = 0
                        PULLBACK_STATE[cid]["active"] = False
                        session_completed = True
                        max_level_amt = format_money(OTC_MARTI["base"] * OTC_MARTI["levels"][-1])
                        bot.send_message(
                            cid,
                            f"⛔ **Martingale Chain Finished on {pair}**\n❌ Lost up to Level 4 ({max_level_amt}).\n♻️ Reset to **{format_money(OTC_MARTI['base'])}**.\n⏳ Resting **3 minutes** before next scan.",
                            parse_mode="Markdown"
                        )
                        return
                    next_amt = get_current_stake()
                    bot.send_message(
                        cid,
                        f"❌ **{lvl_name} Lost ({format_money(stake)})** — scanning pullback for next stake **{format_money(next_amt)}**...",
                        parse_mode="Markdown"
                    )
                    time.sleep(5)
            else:
                mk = types.InlineKeyboardMarkup(row_width=2)
                mk.add(
                    types.InlineKeyboardButton("✅ WIN - Reset", callback_data=f"manual_win_{pair}"),
                    types.InlineKeyboardButton("❌ LOSS - Next Marti", callback_data=f"manual_loss_{pair}_{orig_dir}"),
                )
                mk.add(types.InlineKeyboardButton("⏭️ SKIP", callback_data=f"skip_{pair}"))
                bot.send_message(
                    cid,
                    f"🔁 **{lvl_name} Pullback Ready - {PAIR_EMOJI.get(pair, pair)}**\n"
                    f"📊 {orig_dir} | 💵 Stake: **{format_money(stake)}**\n"
                    f"⏰ Entry: {entry_txt}\n📍 {info}",
                    parse_mode="Markdown",
                    reply_markup=mk
                )
                PULLBACK_STATE[cid]["active"] = False
                set_pullback_active(False)
                return
    finally:
        PULLBACK_STATE[cid] = {"active": False}
        if session_completed:
            finish_trading_session_and_rest(POST_SESSION_REST_SEC)
        else:
            set_pullback_active(False)


def run_auto_otc_trade(cid, pair, dir_, expiry=120, conf=88.0, rsi=50.0, adx=30.0):
    sync_currency_config()
    with SESSION_LOCK:
        if SESSION_STATE["in_pullback"]:
            return
        SESSION_STATE["active"] = True
        SESSION_STATE["rest_until"] = 0.0

    stake = get_current_stake()
    bot.send_message(
        cid,
        f"🤖 **AUTO-TRADE STARTED ({OTC_MARTI['bal']} {OTC_MARTI['currency']})**\n"
        f"💱 {PAIR_EMOJI.get(pair, pair)} | **{dir_}** | 🎯 {conf:.0f}%\n"
        f"💵 Stake: **{format_money(stake)}** | ⏱️ Expiry: {max(1, expiry // 60)}m",
        parse_mode="Markdown"
    )
    ok, trade_id, msg = execute_iq_trade(pair, dir_, stake, expiry_sec=expiry, cid=cid)
    if not ok:
        finish_trading_session_and_rest(POST_SESSION_REST_SEC)
        bot.send_message(cid, f"⚠️ Auto-trade aborted on {pair}: {msg}\n⏳ Resting **3 minutes** before next scan.")
        return
    bot.send_message(cid, f"🚀 {msg} (ID: `{trade_id}`)", parse_mode="Markdown")
    won = wait_for_iq_result(trade_id, expiry_sec=expiry, cid=cid)
    if won is True:
        record_brain(pair, True, conf, rsi, adx)
        STATS["wins"] += 1
        OTC_MARTI["loss_streak"] = 0
        finish_trading_session_and_rest(POST_SESSION_REST_SEC)
        bot.send_message(
            cid,
            f"✅ **AUTO-TRADE WON on {PAIR_EMOJI.get(pair, pair)}!**\n"
            f"💵 Stake: {format_money(stake)} | 🏆 Wins: {STATS['wins']} | ❌ Loss: {STATS['loss']}\n"
            f"♻️ Stake reset to **{format_money(OTC_MARTI['base'])}**.\n"
            f"⏳ Resting **3 minutes** before next scan.",
            parse_mode="Markdown"
        )
    else:
        record_brain(pair, False, conf, rsi, adx)
        STATS["loss"] += 1
        OTC_MARTI["loss_streak"] += 1
        if OTC_MARTI["loss_streak"] >= len(OTC_MARTI["levels"]):
            OTC_MARTI["loss_streak"] = 0
            finish_trading_session_and_rest(POST_SESSION_REST_SEC)
            bot.send_message(
                cid,
                f"⛔ **Auto-Trade Martingale Chain Finished on {pair}**\n♻️ Reset stake to **{format_money(OTC_MARTI['base'])}**.\n⏳ Resting **3 minutes** before next scan.",
                parse_mode="Markdown"
            )
            return
        next_amt = get_current_stake()
        bot.send_message(
            cid,
            f"❌ **Auto-Trade Loss on {pair}** — scanning pullback for Martingale **{format_money(next_amt)}**...",
            parse_mode="Markdown"
        )
        pullback_scanner_loop(cid, pair, dir_, expiry_sec=expiry, auto_execute=True)


def handle_new_signal(cid, d, send_channel=True):
    sync_currency_config()
    with SIGNAL_LOCK:
        if not can_start_new_scan_or_signal():
            return False
        pair = d["pair"]
        dir_ = d["dir"]
        conf = d["conf"]
        price = d["price"]
        expiry = d.get("expiry", 120)
        entry_dt = get_lagos_now() + timedelta(seconds=15 if AUTO_TRADE_ENABLED else 45)
        entry_txt = entry_dt.strftime("%H:%M:%S WAT")

        start_signal(
            pair, dir_, conf=conf, rsi=d.get("rsi", 50), adx=d.get("adx", 30),
            price=price, sl=d.get("sl", 0), tp1=d.get("tp1", 0), tp2=d.get("tp2", 0), expiry=expiry
        )

    if send_channel and CHANNEL_ID:
        send_to_channel_sync(format_channel_signal(pair, dir_, conf, price, entry_txt, expiry=expiry))

    stake = get_current_stake()

    if AUTO_TRADE_ENABLED:
        bot.send_message(
            cid,
            f"🤖 **AUTO-TRADE SIGNAL ({OTC_MARTI['bal']} {OTC_MARTI['currency']})**\n"
            f"💱 {PAIR_EMOJI.get(pair, pair)} | **{dir_}** | 🎯 {conf:.0f}%\n"
            f"💵 Stake: **{format_money(stake)}** | ⏱️ Expiry: {max(1, expiry // 60)}m\n"
            f"⏰ Entry: {entry_txt}",
            parse_mode="Markdown"
        )

        def _auto_worker():
            time.sleep(5)
            run_auto_otc_trade(
                cid, pair, dir_, expiry=expiry,
                conf=conf, rsi=d.get("rsi", 50), adx=d.get("adx", 30)
            )

        threading.Thread(target=_auto_worker, daemon=True).start()
        return True

    mk = types.InlineKeyboardMarkup(row_width=2)
    mk.add(
        types.InlineKeyboardButton("✅ WIN - Reset", callback_data=f"manual_win_{pair}"),
        types.InlineKeyboardButton("❌ LOSS - Pullback Scan", callback_data=f"manual_loss_{pair}_{dir_}"),
    )
    if ENABLE_OTC:
        mk.add(
            types.InlineKeyboardButton("🤖 Auto Trade", callback_data=f"auto_otc_{pair}_{dir_}_{expiry}"),
            types.InlineKeyboardButton("⏭️ SKIP THIS TRADE", callback_data=f"skip_{pair}"),
        )
    else:
        mk.add(types.InlineKeyboardButton("⏭️ SKIP THIS TRADE", callback_data=f"skip_{pair}"))

    exp_min = max(1, expiry // 60)
    txt = (
        f"📡 **SIGNAL V18 TRAILBLAZER - MANUAL ({OTC_MARTI['bal']} {OTC_MARTI['currency']})** 📡\n\n"
        f"💱 {PAIR_EMOJI.get(pair, pair)}\n"
        f"📊 {'🟢 CALL ⬆️' if dir_ == 'CALL' else '🔴 PUT ⬇️'} | 🎯 {conf:.0f}% SNIPER\n"
        f"📈 {d['reason']} | RSI {d['rsi']:.1f}\n"
        f"💸 {int(d['payout'] * 100)}% | 💰 {price:.5f} | ⏱️ {exp_min} Min\n"
        f"⏰ Entry: {entry_txt}\n"
        f"💵 Stake: {format_money(stake)} (Martingale: {get_martingale_sequence_str()})"
    )
    bot.send_message(cid, txt, parse_mode="Markdown", reply_markup=mk)
    return True


def real_signal_scanner():
    while True:
        try:
            check_and_reset_new_day()
            if is_real_hours() and can_start_new_scan_or_signal():
                best_d = None
                for pair in REAL_PAIRS:
                    if not can_start_new_scan_or_signal():
                        best_d = None
                        break
                    if is_pair_blocked(pair) or is_news_blocking_pair(pair, minutes=30):
                        continue
                    d = analyze_sniper_v12(pair, sniper_mode=True)
                    if d and d["conf"] >= MIN_CONFIDENCE:
                        if not best_d or d["conf"] > best_d["conf"]:
                            best_d = d
                if best_d and can_start_new_scan_or_signal():
                    handle_new_signal(OWNER_ID, best_d, send_channel=True)
        except Exception as e:
            print(f"real_signal_scanner err: {e}")
        time.sleep(25)


def otc_signal_scanner():
    while True:
        try:
            check_and_reset_new_day()
            if ENABLE_OTC and can_start_new_scan_or_signal():
                best_d = None
                for pair in OTC_PAIRS:
                    if not can_start_new_scan_or_signal():
                        best_d = None
                        break
                    if is_pair_blocked(pair):
                        continue
                    d = analyze_sniper_v12(pair, sniper_mode=True)
                    if d and d["conf"] >= MIN_CONFIDENCE:
                        if not best_d or d["conf"] > best_d["conf"]:
                            best_d = d
                if best_d and can_start_new_scan_or_signal():
                    handle_new_signal(OWNER_ID, best_d, send_channel=True)
        except Exception as e:
            print(f"otc_signal_scanner err: {e}")
        time.sleep(30)


def trailblazer_market_scanner():
    global MARKET_GOOD_SENT
    while True:
        try:
            today = get_lagos_day()
            if is_real_hours() and time.time() - MARKET_GOOD_SENT["last_alert"] > 3600:
                good_pairs = []
                for pair in REAL_PAIRS[:8]:
                    if not is_pair_blocked(pair) and not is_news_blocking_pair(pair, minutes=30):
                        d = analyze_sniper_v12(pair, sniper_mode=False)
                        if d and d["conf"] >= 80:
                            good_pairs.append(f"{PAIR_EMOJI.get(pair, pair)} ({d['conf']:.0f}%)")
                if len(good_pairs) >= 3 and CHANNEL_ID:
                    MARKET_GOOD_SENT = {"date": today, "last_alert": time.time()}
                    send_to_channel_sync(
                        "🌊 **MARKET MOMENTUM ALERT** 🌊\n\n"
                        "Strong setups active on:\n• " + "\n• ".join(good_pairs[:5]) + "\n\n📢 @KEVINTRAILBLAZE"
                    )
        except Exception:
            pass
        time.sleep(120)


def morning_greet_loop():
    global MORNING_GREET_SENT
    while True:
        try:
            now = get_lagos_now()
            today = now.strftime("%Y-%m-%d")
            if now.hour == 7 and now.minute < 5 and MORNING_GREET_SENT != today:
                MORNING_GREET_SENT = today
                if CHANNEL_ID:
                    send_to_channel_sync(f"{get_greeting()}\n\n{get_greeting_msg()}\n\n📢 @KEVINTRAILBLAZE")
        except Exception:
            pass
        time.sleep(30)


def daily_summary_loop():
    global DAILY_SUMMARY_SENT
    while True:
        try:
            now = get_lagos_now()
            today = now.strftime("%Y-%m-%d")
            if now.hour == 20 and now.minute < 5 and DAILY_SUMMARY_SENT != today:
                DAILY_SUMMARY_SENT = today
                total = STATS["wins"] + STATS["loss"]
                wr = (STATS["wins"] / total * 100.0) if total else 0.0
                if CHANNEL_ID:
                    send_to_channel_sync(
                        f"📊 **DAILY SESSION SUMMARY ({today})** 📊\n\n"
                        f"🏅 Wins: {STATS['wins']} | ❌ Loss: {STATS['loss']}\n"
                        f"📈 Winrate: {wr:.1f}%\n"
                        f"🔢 Trades: {STATS['daily_trades']}/{MAX_DAILY_TRADES}\n\n"
                        f"📢 @KEVINTRAILBLAZE"
                    )
        except Exception:
            pass
        time.sleep(30)


# =========================================================
# QUICK TRADE MODULE (REVERSAL + MOMENTUM + RECOVERY + UI)
# =========================================================
from concurrent.futures import ThreadPoolExecutor, as_completed

QT_STATE = {}
QT_LAST_OUTCOME = {}
QT_RECOVERY = {}
QT_SESSION_STATS = {}
PENDING_QT_CONFIGS = {}
ACTIVE_QT_SESSIONS = set()

QT_PRESETS_NGN = [1400, 2800, 5600, 11200]
QT_PRESETS_USD = [1, 2, 5, 10]
QT_RECOVERY_MULT = 2.1
QT_MAX_RECOVERY_NGN = 25000.0
QT_MAX_RECOVERY_USD = 25.0

QT_EXPIRY_OPTIONS = (
    (30, "30s"),
    (60, "1m"),
    (120, "2m"),
    (180, "3m"),
    (300, "5m"),
)


def _safe_edit_message(chat_id: int, message_id: int, text: str, reply_markup=None) -> bool:
    try:
        bot.edit_message_text(
            chat_id=int(chat_id),
            message_id=int(message_id),
            text=text,
            parse_mode="Markdown",
            reply_markup=reply_markup,
        )
        return True
    except Exception as e:
        err_low = str(e).lower()
        if "message is not modified" in err_low:
            return True
        if "can't parse entities" in err_low:
            try:
                plain_text = text.replace("**", "").replace("`", "")
                bot.edit_message_text(
                    chat_id=int(chat_id),
                    message_id=int(message_id),
                    text=plain_text,
                    reply_markup=reply_markup,
                )
                return True
            except Exception:
                return False
        return False


def qt_is_otc(pair: str) -> bool:
    return isinstance(pair, str) and pair.strip().upper().endswith("-OTC")


def qt_get_otc_pool():
    pool = [p.strip().upper() for p in OTC_PAIRS if qt_is_otc(p)]
    return pool if pool else ["EURUSD-OTC", "GBPUSD-OTC"]


def qt_get_presets(cid: int = None):
    return QT_PRESETS_NGN if is_real_mode(cid) else QT_PRESETS_USD


def qt_max_cap(cid: int = None):
    return QT_MAX_RECOVERY_NGN if is_real_mode(cid) else QT_MAX_RECOVERY_USD


def qt_compute_recovery(lost_stake: float, cid: int = None) -> float:
    raw = float(lost_stake) * QT_RECOVERY_MULT
    capped = min(raw, qt_max_cap(cid))
    return round(capped, 0) if is_real_mode(cid) else round(capped, 2)


def qt_stats_key(cid: int):
    target_cid = int(cid)
    return (target_cid, get_user_mode(target_cid))


def qt_get_stats(cid: int) -> dict:
    return QT_SESSION_STATS.setdefault(qt_stats_key(cid), {"wins": 0, "losses": 0, "net": 0.0})


def qt_record_stat(cid: int, status: str, pnl: float):
    st = qt_get_stats(cid)
    if status == "WIN":
        st["wins"] += 1
        st["net"] = round(st["net"] + abs(pnl), 2)
    elif status == "LOSS":
        st["losses"] += 1
        st["net"] = round(st["net"] - abs(pnl), 2)


def qt_format_stats_bar(cid: int) -> str:
    target_cid = int(cid)
    st = qt_get_stats(target_cid)
    w, l = st["wins"], st["losses"]
    tot = w + l
    wr = int(round((w / tot) * 100)) if tot > 0 else 0
    net = st["net"]
    if net > 0:
        net_txt = f"+{format_money(net, target_cid)}"
    elif net < 0:
        net_txt = f"-{format_money(abs(net), target_cid)}"
    else:
        net_txt = format_money(0, target_cid)
    return f"📈 **QT Session ({get_user_mode(target_cid)}):** `{w}W / {l}L` (`{wr}%`) • **Net:** `{net_txt}`"


def qt_build_bar(score: int) -> str:
    clamped = max(0, min(100, int(score)))
    filled = round((clamped / 100) * 8)
    return ("🟩" * filled) + ("⬜" * (8 - filled))


def _qt_calc_rsi7(close: pd.Series) -> float:
    if len(close) < 8:
        return 50.0
    try:
        val = float(calc_rsi(close, 7).iloc[-1])
        return val if pd.notna(val) else 50.0
    except Exception:
        return 50.0


def _qt_calc_adx14(df: pd.DataFrame) -> float:
    if len(df) < 16:
        return 20.0
    highs = df["max"].astype(float).tolist() if "max" in df.columns else df["close"].astype(float).tolist()
    lows = df["min"].astype(float).tolist() if "min" in df.columns else df["close"].astype(float).tolist()
    closes = df["close"].astype(float).tolist()
    period = 14
    plus_dm, minus_dm, tr_list = [], [], []
    for i in range(1, len(closes)):
        up_move = highs[i] - highs[i - 1]
        down_move = lows[i - 1] - lows[i]
        plus_dm.append(up_move if (up_move > down_move and up_move > 0) else 0.0)
        minus_dm.append(down_move if (down_move > up_move and down_move > 0) else 0.0)
        tr = max(
            highs[i] - lows[i],
            abs(highs[i] - closes[i - 1]),
            abs(lows[i] - closes[i - 1]),
        )
        tr_list.append(tr)
    tr_sum = sum(tr_list[-period:])
    if tr_sum <= 0:
        return 20.0
    plus_di = 100.0 * (sum(plus_dm[-period:]) / tr_sum)
    minus_di = 100.0 * (sum(minus_dm[-period:]) / tr_sum)
    if (plus_di + minus_di) <= 0:
        return 20.0
    return 100.0 * abs(plus_di - minus_di) / (plus_di + minus_di)


def qt_scan_otc_pair(pair: str, duration_sec: int = 60, cid: int = OWNER_ID) -> dict:
    """
    Evaluates a pair using:
    1. BB(20, 2.0) + RSI(7) + Wick Rejection reversal (with ADX(14) < 35 guard).
    2. Safe EMA(9/21) + ADX(14) >= 24 + Safe RSI(7) momentum continuation.
    Returns signal=None when no valid setup or insufficient candle data exists.
    """
    pair = pair.strip().upper()
    payout_pct = int(round((float(get_payout(pair) or 0.0)) * 100))
    candle_size = 30 if int(duration_sec or 60) <= 30 else 60

    df = None
    client = get_active_client(cid) or get_active_client(OWNER_ID)
    if client:
        try:
            with IQ_LOCK:
                logging.disable(logging.CRITICAL)
                raw = client.get_candles(pair, candle_size, 40, time.time())
            if raw and len(raw) >= 22:
                ordered = sorted(raw, key=lambda x: x["from"])
                df = pd.DataFrame(ordered[:-1])
        except Exception:
            df = None

    if df is None or len(df) < 21:
        return {
            "pair": pair,
            "signal": None,
            "rsi": 50.0,
            "mom_pct": 0.0,
            "mom_badge": "🐢 Flat",
            "zone_emoji": "⚪",
            "zone_label": "No Data",
            "score": 0,
            "payout": payout_pct,
            "tag": "",
        }

    close = df["close"].astype(float)
    open_ = df["open"].astype(float)
    high = df["max"].astype(float) if "max" in df.columns else close
    low = df["min"].astype(float) if "min" in df.columns else close

    r7 = _qt_calc_rsi7(close)
    adx14 = _qt_calc_adx14(df)

    c_now = float(close.iloc[-1])
    o_now = float(open_.iloc[-1])
    h_now = float(high.iloc[-1])
    l_now = float(low.iloc[-1])
    c_prev = float(close.iloc[-2])
    c_3bar = float(close.iloc[-4]) if len(close) >= 4 else c_prev

    mom_pct = ((c_now - c_3bar) / max(abs(c_3bar), 1e-10)) * 100.0
    if mom_pct >= 0.03:
        mom_badge = f"🚀 +{mom_pct:.2f}%"
    elif mom_pct <= -0.03:
        mom_badge = f"📉 {mom_pct:.2f}%"
    else:
        mom_badge = f"🐢 {mom_pct:+.2f}%"

    c_range = max(h_now - l_now, 1e-10)
    body_ratio = abs(c_now - o_now) / c_range
    lower_wick = (min(o_now, c_now) - l_now) / c_range
    upper_wick = (h_now - max(o_now, c_now)) / c_range

    # --- 1. BB(20, 2.0) + RSI(7) + Wick Rejection Reversal ---
    bb_win = close.iloc[-20:]
    bb_mid = float(bb_win.mean())
    bb_std = float(bb_win.std(ddof=0))
    bb_upper = bb_mid + (2.0 * bb_std)
    bb_lower = bb_mid - (2.0 * bb_std)

    rev_signal = None
    rev_score = 0
    if adx14 < 35.0:
        if l_now <= bb_lower and c_now > l_now and lower_wick >= 0.22 and r7 <= 30.0 and c_now <= bb_mid:
            rev_signal = "CALL"
            rev_score = int(min(99, round(70 + min(14.0, lower_wick * 25.0) + min(14.0, (30.0 - r7) * 1.3))))
        elif h_now >= bb_upper and c_now < h_now and upper_wick >= 0.22 and r7 >= 70.0 and c_now >= bb_mid:
            rev_signal = "PUT"
            rev_score = int(min(99, round(70 + min(14.0, upper_wick * 25.0) + min(14.0, (r7 - 70.0) * 1.3))))

    # --- 2. Safe Momentum Continuation (EMA 9/21 + ADX >= 24 + Safe RSI) ---
    ema9 = float(close.ewm(9, adjust=False).mean().iloc[-1])
    ema21 = float(close.ewm(21, adjust=False).mean().iloc[-1])

    mom_signal = None
    mom_score = 0
    if adx14 >= 24.0 and 0.48 <= body_ratio <= 0.88:
        if ema9 > ema21 and c_now > ema9 and c_now > o_now and c_now > c_prev and 48.0 <= r7 <= 68.0:
            mom_signal = "CALL"
            mom_score = int(min(96, round(72 + min(10.0, (adx14 - 24.0) * 0.6) + min(12.0, body_ratio * 15.0))))
        elif ema9 < ema21 and c_now < ema9 and c_now < o_now and c_now < c_prev and 32.0 <= r7 <= 52.0:
            mom_signal = "PUT"
            mom_score = int(min(96, round(72 + min(10.0, (adx14 - 24.0) * 0.6) + min(12.0, body_ratio * 15.0))))

    candidates = []
    if rev_signal:
        candidates.append((rev_signal, rev_score, "BB+RSI REV"))
    if mom_signal:
        candidates.append((mom_signal, mom_score, "MOMENTUM"))

    if not candidates:
        return {
            "pair": pair,
            "signal": None,
            "rsi": round(r7, 1),
            "mom_pct": round(mom_pct, 3),
            "mom_badge": mom_badge,
            "zone_emoji": "⚪",
            "zone_label": "No Setup",
            "score": 0,
            "payout": payout_pct,
            "tag": "",
        }

    candidates.sort(key=lambda x: x[1], reverse=True)
    signal, score, tag = candidates[0]

    return {
        "pair": pair,
        "signal": signal,
        "rsi": round(r7, 1),
        "mom_pct": round(mom_pct, 3),
        "mom_badge": mom_badge,
        "zone_emoji": "🟢" if signal == "CALL" else "🔴",
        "zone_label": tag,
        "score": score,
        "payout": payout_pct,
        "tag": tag,
    }


def qt_scan_all_otc(duration_sec: int = 60, cid: int = OWNER_ID):
    """Silently scans all OTC pairs in parallel and returns ready setups sorted by score."""
    pool = [p for p in qt_get_otc_pool() if not is_pair_blocked(p)]
    if not pool:
        return []

    ready = []
    workers = min(8, len(pool))
    with ThreadPoolExecutor(max_workers=workers) as pool_exec:
        futures = {
            pool_exec.submit(qt_scan_otc_pair, p, duration_sec, cid): p
            for p in pool
        }
        for fut in as_completed(futures):
            try:
                res = fut.result()
                if res and res.get("signal") in ("CALL", "PUT"):
                    ready.append(res)
            except Exception:
                continue

    ready.sort(key=lambda x: (x["score"], x["payout"]), reverse=True)
    return ready


def qt_render_scanner_board(cid: int, scans, is_recovery: bool = False) -> str:
    mode_lbl = get_user_mode(cid)
    header = (
        f"🛡️ **PRO LIVE SCANNER • SMART RECOVERY ({mode_lbl})**\n"
        if is_recovery
        else f"📡 **PRO LIVE SCANNER • REVERSAL & MOMENTUM ({mode_lbl})**\n"
    )
    lines = [header, qt_format_stats_bar(cid), "━━━━━━━━━━━━━━━━━━━━━━"]
    for s in scans:
        bar = qt_build_bar(s["score"])
        badge = "🟢 CALL" if s["signal"] == "CALL" else "🔴 PUT"
        name = PAIR_EMOJI.get(s["pair"], s["pair"])
        tag_lbl = f" • `{s['tag']}`" if s.get("tag") else ""
        lines.append(
            f"{s['zone_emoji']} **{name}** • {badge}{tag_lbl} • `{s['payout']}%`\n"
            f"{bar} **`{s['score']}%`** | {s['mom_badge']} | RSI(7): `{s['rsi']}`"
        )
    lines.append("━━━━━━━━━━━━━━━━━━━━━━")
    return "\n".join(lines)


def qt_new_opportunity_markup():
    mk = types.InlineKeyboardMarkup(row_width=1)
    mk.add(
        types.InlineKeyboardButton("🔄 New Opportunity", callback_data="qt_scan"),
        types.InlineKeyboardButton("🧹 Reset QT Stats", callback_data="qt_reset_stats"),
        types.InlineKeyboardButton("🏠 Main Menu", callback_data="qt_home"),
    )
    return mk


def qt_execute_otc_scalp(pair: str, direction: str, amount: float, duration_sec: int, cid: int = OWNER_ID):
    target_cid = int(cid)
    pair = pair.strip().upper()
    if not qt_is_otc(pair):
        return False, None, False, "Only -OTC pairs allowed in Quick Trade"
    client = get_active_client(target_cid)
    if not client:
        return False, None, False, "IQ Option not connected"

    bal_mode = get_user_mode(target_cid)
    iq_dir = "call" if str(direction).upper() == "CALL" else "put"

    if duration_sec == 30 and hasattr(client, "buy_digital_spot"):
        try:
            with IQ_LOCK:
                logging.disable(logging.CRITICAL)
                client.change_balance(bal_mode)
                order_id = client.buy_digital_spot(pair, float(amount), iq_dir, 1)
            if order_id and str(order_id).lower() != "error":
                if target_cid == int(OWNER_ID):
                    STATS["daily_trades"] += 1
                acc_lbl = get_active_email(target_cid) or bal_mode
                return True, order_id, True, f"Placed {iq_dir.upper()} {format_money(amount, target_cid)} (30s) on {acc_lbl}"
        except Exception:
            pass

    exp_min = max(1, int(round(int(duration_sec or 60) / 60.0)))
    ok, trade_id, msg = execute_iq_trade(pair, direction, amount, expiry_sec=exp_min * 60, cid=target_cid)
    return ok, trade_id, False, msg


def qt_wait_scalp_result(trade_id, duration_sec: int, stake: float, payout_rate: float, is_digital: bool, cid: int = OWNER_ID, max_wait_sec: int = 240):
    if not trade_id:
        return "LOSS", -abs(float(stake))

    time.sleep(max(5, int(duration_sec)) + 2)
    start_ts = time.time()
    poll_interval = 2.0

    while (time.time() - start_ts) < max_wait_sec:
        client = get_active_client(cid)
        if not client:
            time.sleep(2.0)
            continue

        try:
            with IQ_LOCK:
                logging.disable(logging.CRITICAL)

                if is_digital and hasattr(client, "check_win_digital_v2"):
                    done, pnl = client.check_win_digital_v2(trade_id)
                    if done:
                        pnl_val = float(pnl or 0.0)
                        if pnl_val > 0:
                            return "WIN", round(pnl_val, 2)
                        return "LOSS", -abs(float(stake))

                if hasattr(client, "check_win_v4"):
                    res = client.check_win_v4(trade_id)
                    status, pnl = _parse_win_response(res, stake, payout_rate)
                    if status in ("WIN", "LOSS"):
                        return status, pnl

                if hasattr(client, "check_win_v3"):
                    profit = client.check_win_v3(trade_id)
                    if profit is not None:
                        p_val = float(profit)
                        if p_val > 0:
                            return "WIN", round(p_val, 2)
                        if p_val < 0:
                            return "LOSS", -abs(float(stake))

        except Exception:
            pass

        time.sleep(poll_interval)
        if time.time() - start_ts > 45:
            poll_interval = 3.0

    try:
        curr_bal = get_real_balance(cid=cid)
        prev_bal = STATS.get("real_balance", curr_bal) if int(cid) == int(OWNER_ID) else curr_bal
        if curr_bal > prev_bal + 0.01:
            return "WIN", round(curr_bal - prev_bal, 2)
    except Exception:
        pass

    return "LOSS", -abs(float(stake))


# =========================================================
# QUICK TRADE MODULE (HIGH-CONFIDENCE REVERSAL + MOMENTUM)
# =========================================================
from concurrent.futures import ThreadPoolExecutor, as_completed

QT_STATE = {}
QT_LAST_OUTCOME = {}
QT_RECOVERY = {}
QT_SESSION_STATS = {}
PENDING_QT_CONFIGS = {}
ACTIVE_QT_SESSIONS = set()

_QT_CANDLE_CACHE = {}
_QT_CACHE_TTL_SEC = 2.0
QT_MIN_PAYOUT_PCT = 78
QT_MIN_READY_SCORE = 76

QT_PRESETS_NGN = [1400, 2800, 5600, 11200]
QT_PRESETS_USD = [1, 2, 5, 10]
QT_RECOVERY_MULT = 2.1
QT_MAX_RECOVERY_NGN = 25000.0
QT_MAX_RECOVERY_USD = 25.0

QT_EXPIRY_OPTIONS = (
    (30, "30s"),
    (60, "1m"),
    (120, "2m"),
    (180, "3m"),
    (300, "5m"),
)


def _safe_edit_message(chat_id: int, message_id: int, text: str, reply_markup=None) -> bool:
    try:
        bot.edit_message_text(
            chat_id=int(chat_id),
            message_id=int(message_id),
            text=text,
            parse_mode="Markdown",
            reply_markup=reply_markup,
        )
        return True
    except Exception as e:
        err_low = str(e).lower()
        if "message is not modified" in err_low:
            return True
        if "can't parse entities" in err_low:
            try:
                plain_text = text.replace("**", "").replace("`", "")
                bot.edit_message_text(
                    chat_id=int(chat_id),
                    message_id=int(message_id),
                    text=plain_text,
                    reply_markup=reply_markup,
                )
                return True
            except Exception:
                return False
        return False


def qt_is_otc(pair: str) -> bool:
    return isinstance(pair, str) and pair.strip().upper().endswith("-OTC")


def qt_get_otc_pool():
    pool = [p.strip().upper() for p in OTC_PAIRS if qt_is_otc(p)]
    return pool if pool else ["EURUSD-OTC", "GBPUSD-OTC"]


def qt_get_presets(cid: int = None):
    return QT_PRESETS_NGN if is_real_mode(cid) else QT_PRESETS_USD


def qt_max_cap(cid: int = None):
    return QT_MAX_RECOVERY_NGN if is_real_mode(cid) else QT_MAX_RECOVERY_USD


def qt_compute_recovery(lost_stake: float, cid: int = None) -> float:
    raw = float(lost_stake) * QT_RECOVERY_MULT
    capped = min(raw, qt_max_cap(cid))
    return round(capped, 0) if is_real_mode(cid) else round(capped, 2)


def qt_stats_key(cid: int):
    target_cid = int(cid)
    return (target_cid, get_user_mode(target_cid))


def qt_get_stats(cid: int) -> dict:
    return QT_SESSION_STATS.setdefault(qt_stats_key(cid), {"wins": 0, "losses": 0, "net": 0.0})


def qt_record_stat(cid: int, status: str, pnl: float):
    st = qt_get_stats(cid)
    if status == "WIN":
        st["wins"] += 1
        st["net"] = round(st["net"] + abs(pnl), 2)
    elif status == "LOSS":
        st["losses"] += 1
        st["net"] = round(st["net"] - abs(pnl), 2)


def qt_format_stats_bar(cid: int) -> str:
    target_cid = int(cid)
    st = qt_get_stats(target_cid)
    w, l = st["wins"], st["losses"]
    tot = w + l
    wr = int(round((w / tot) * 100)) if tot > 0 else 0
    net = st["net"]
    if net > 0:
        net_txt = f"+{format_money(net, target_cid)}"
    elif net < 0:
        net_txt = f"-{format_money(abs(net), target_cid)}"
    else:
        net_txt = format_money(0, target_cid)
    return f"📈 **QT Session ({get_user_mode(target_cid)}):** `{w}W / {l}L` (`{wr}%`) • **Net:** `{net_txt}`"


def qt_build_bar(score: int) -> str:
    clamped = max(0, min(100, int(score)))
    filled = round((clamped / 100) * 8)
    return ("🟩" * filled) + ("⬜" * (8 - filled))


def _qt_get_cached_candles(client, pair: str, candle_size: int, count: int = 40):
    now = time.time()
    key = (pair, int(candle_size), int(count))
    cached = _QT_CANDLE_CACHE.get(key)
    if cached and (now - cached[0]) < _QT_CACHE_TTL_SEC:
        return cached[1]

    raw = None
    try:
        with IQ_LOCK:
            logging.disable(logging.CRITICAL)
            raw = client.get_candles(pair, int(candle_size), int(count), now)
    except Exception:
        raw = None

    if raw:
        _QT_CANDLE_CACHE[key] = (now, raw)
    return raw


def _qt_calc_rsi7(close: pd.Series) -> float:
    if len(close) < 8:
        return 50.0
    try:
        val = float(calc_rsi(close, 7).iloc[-1])
        return val if pd.notna(val) else 50.0
    except Exception:
        return 50.0


def _qt_calc_adx14(df: pd.DataFrame) -> float:
    if len(df) < 16:
        return 20.0
    highs = df["max"].astype(float).tolist() if "max" in df.columns else df["close"].astype(float).tolist()
    lows = df["min"].astype(float).tolist() if "min" in df.columns else df["close"].astype(float).tolist()
    closes = df["close"].astype(float).tolist()
    period = 14
    plus_dm, minus_dm, tr_list = [], [], []
    for i in range(1, len(closes)):
        up_move = highs[i] - highs[i - 1]
        down_move = lows[i - 1] - lows[i]
        plus_dm.append(up_move if (up_move > down_move and up_move > 0) else 0.0)
        minus_dm.append(down_move if (down_move > up_move and down_move > 0) else 0.0)
        tr = max(
            highs[i] - lows[i],
            abs(highs[i] - closes[i - 1]),
            abs(lows[i] - closes[i - 1]),
        )
        tr_list.append(tr)
    tr_sum = sum(tr_list[-period:])
    if tr_sum <= 0:
        return 20.0
    plus_di = 100.0 * (sum(plus_dm[-period:]) / tr_sum)
    minus_di = 100.0 * (sum(minus_dm[-period:]) / tr_sum)
    if (plus_di + minus_di) <= 0:
        return 20.0
    return 100.0 * abs(plus_di - minus_di) / (plus_di + minus_di)


def qt_scan_otc_pair(pair: str, duration_sec: int = 60, cid: int = OWNER_ID) -> dict:
    """
    High-confidence dual scanner:
    1. Reversal (BB 20, 2.0 + RSI 7 <=28 / >=72 + Wick >=0.25 + ADX < 32).
    2. Momentum (EMA 9/21 aligned + ADX >= 25 + Clean Body 0.50..0.85 + Safe RSI).
    Requires score >= QT_MIN_READY_SCORE for a valid signal.
    """
    pair = pair.strip().upper()
    payout_pct = int(round((float(get_payout(pair) or 0.0)) * 100))
    candle_size = 30 if int(duration_sec or 60) <= 30 else 60

    empty = {
        "pair": pair,
        "signal": None,
        "rsi": 50.0,
        "mom_pct": 0.0,
        "mom_badge": "🐢 Flat",
        "zone_emoji": "⚪",
        "zone_label": "No Setup",
        "score": 0,
        "payout": payout_pct,
        "tag": "",
    }

    if payout_pct < QT_MIN_PAYOUT_PCT:
        return empty

    client = get_active_client(cid) or get_active_client(OWNER_ID)
    if not client:
        return empty

    raw = _qt_get_cached_candles(client, pair, candle_size, count=40)
    if not raw or len(raw) < 22:
        return empty

    ordered = sorted(raw, key=lambda x: x["from"])
    df = pd.DataFrame(ordered[:-1])
    if len(df) < 21:
        return empty

    close = df["close"].astype(float)
    open_ = df["open"].astype(float)
    high = df["max"].astype(float) if "max" in df.columns else close
    low = df["min"].astype(float) if "min" in df.columns else close

    r7 = _qt_calc_rsi7(close)
    adx14 = _qt_calc_adx14(df)

    c_now = float(close.iloc[-1])
    o_now = float(open_.iloc[-1])
    h_now = float(high.iloc[-1])
    l_now = float(low.iloc[-1])
    c_prev = float(close.iloc[-2])
    c_3bar = float(close.iloc[-4]) if len(close) >= 4 else c_prev

    mom_pct = ((c_now - c_3bar) / max(abs(c_3bar), 1e-10)) * 100.0
    if mom_pct >= 0.03:
        mom_badge = f"🚀 +{mom_pct:.2f}%"
    elif mom_pct <= -0.03:
        mom_badge = f"📉 {mom_pct:.2f}%"
    else:
        mom_badge = f"🐢 {mom_pct:+.2f}%"

    c_range = max(h_now - l_now, 1e-10)
    body_ratio = abs(c_now - o_now) / c_range
    lower_wick = (min(o_now, c_now) - l_now) / c_range
    upper_wick = (h_now - max(o_now, c_now)) / c_range

    # --- 1. High-Confidence BB(20, 2.0) + RSI(7) + Wick Rejection Reversal ---
    bb_win = close.iloc[-20:]
    bb_mid = float(bb_win.mean())
    bb_std = float(bb_win.std(ddof=0))
    bb_upper = bb_mid + (2.0 * bb_std)
    bb_lower = bb_mid - (2.0 * bb_std)

    rev_signal = None
    rev_score = 0
    if adx14 < 32.0:
        if l_now <= bb_lower and c_now > l_now and lower_wick >= 0.25 and r7 <= 28.0 and c_now <= bb_mid:
            rev_signal = "CALL"
            rev_score = int(min(99, round(74 + min(13.0, lower_wick * 24.0) + min(12.0, (28.0 - r7) * 1.4))))
        elif h_now >= bb_upper and c_now < h_now and upper_wick >= 0.25 and r7 >= 72.0 and c_now >= bb_mid:
            rev_signal = "PUT"
            rev_score = int(min(99, round(74 + min(13.0, upper_wick * 24.0) + min(12.0, (r7 - 72.0) * 1.4))))

    # --- 2. High-Confidence Trend Momentum (EMA 9/21 + ADX >= 25 + Clean Body + Safe RSI) ---
    ema9 = float(close.ewm(9, adjust=False).mean().iloc[-1])
    ema21 = float(close.ewm(21, adjust=False).mean().iloc[-1])

    mom_signal = None
    mom_score = 0
    if adx14 >= 25.0 and 0.50 <= body_ratio <= 0.85:
        if ema9 > ema21 and c_now > ema9 and c_now > o_now and c_now > c_prev and 50.0 <= r7 <= 66.0:
            mom_signal = "CALL"
            mom_score = int(min(96, round(74 + min(10.0, (adx14 - 25.0) * 0.6) + min(12.0, body_ratio * 14.0))))
        elif ema9 < ema21 and c_now < ema9 and c_now < o_now and c_now < c_prev and 34.0 <= r7 <= 50.0:
            mom_signal = "PUT"
            mom_score = int(min(96, round(74 + min(10.0, (adx14 - 25.0) * 0.6) + min(12.0, body_ratio * 14.0))))

    candidates = []
    if rev_signal and rev_score >= QT_MIN_READY_SCORE:
        candidates.append((rev_signal, rev_score, "BB+RSI REV"))
    if mom_signal and mom_score >= QT_MIN_READY_SCORE:
        candidates.append((mom_signal, mom_score, "MOMENTUM"))

    if not candidates:
        empty["rsi"] = round(r7, 1)
        empty["mom_pct"] = round(mom_pct, 3)
        empty["mom_badge"] = mom_badge
        return empty

    candidates.sort(key=lambda x: x[1], reverse=True)
    signal, score, tag = candidates[0]

    return {
        "pair": pair,
        "signal": signal,
        "rsi": round(r7, 1),
        "mom_pct": round(mom_pct, 3),
        "mom_badge": mom_badge,
        "zone_emoji": "🟢" if signal == "CALL" else "🔴",
        "zone_label": tag,
        "score": score,
        "payout": payout_pct,
        "tag": tag,
    }


def qt_scan_all_otc(duration_sec: int = 60, cid: int = OWNER_ID):
    """Silently scans all OTC pairs in parallel and returns high-confidence ready setups."""
    pool = [p for p in qt_get_otc_pool() if not is_pair_blocked(p)]
    if not pool:
        return []

    ready = []
    workers = min(8, len(pool))
    with ThreadPoolExecutor(max_workers=workers) as pool_exec:
        futures = {
            pool_exec.submit(qt_scan_otc_pair, p, duration_sec, cid): p
            for p in pool
        }
        for fut in as_completed(futures):
            try:
                res = fut.result()
                if res and res.get("signal") in ("CALL", "PUT") and res.get("score", 0) >= QT_MIN_READY_SCORE:
                    ready.append(res)
            except Exception:
                continue

    ready.sort(key=lambda x: (x["score"], x["payout"]), reverse=True)
    return ready


def qt_render_scanner_board(cid: int, scans, is_recovery: bool = False) -> str:
    mode_lbl = get_user_mode(cid)
    header = (
        f"🛡️ **PRO LIVE SCANNER • SMART RECOVERY ({mode_lbl})**\n"
        if is_recovery
        else f"📡 **PRO LIVE SCANNER • HIGH CONFIDENCE ({mode_lbl})**\n"
    )
    lines = [header, qt_format_stats_bar(cid), "━━━━━━━━━━━━━━━━━━━━━━"]
    for s in scans:
        bar = qt_build_bar(s["score"])
        badge = "🟢 CALL" if s["signal"] == "CALL" else "🔴 PUT"
        name = PAIR_EMOJI.get(s["pair"], s["pair"])
        tag_lbl = f" • `{s['tag']}`" if s.get("tag") else ""
        lines.append(
            f"{s['zone_emoji']} **{name}** • {badge}{tag_lbl} • `{s['payout']}%`\n"
            f"{bar} **`{s['score']}%`** | {s['mom_badge']} | RSI(7): `{s['rsi']}`"
        )
    lines.append("━━━━━━━━━━━━━━━━━━━━━━")
    return "\n".join(lines)


def qt_new_opportunity_markup():
    mk = types.InlineKeyboardMarkup(row_width=1)
    mk.add(
        types.InlineKeyboardButton("🔄 New Opportunity", callback_data="qt_scan"),
        types.InlineKeyboardButton("🧹 Reset QT Stats", callback_data="qt_reset_stats"),
        types.InlineKeyboardButton("🏠 Main Menu", callback_data="qt_home"),
    )
    return mk


def qt_execute_otc_scalp(pair: str, direction: str, amount: float, duration_sec: int, cid: int = OWNER_ID):
    target_cid = int(cid)
    pair = pair.strip().upper()
    if not qt_is_otc(pair):
        return False, None, False, "Only -OTC pairs allowed in Quick Trade"
    client = get_active_client(target_cid)
    if not client:
        return False, None, False, "IQ Option not connected"

    bal_mode = get_user_mode(target_cid)
    iq_dir = "call" if str(direction).upper() == "CALL" else "put"

    if duration_sec == 30 and hasattr(client, "buy_digital_spot"):
        try:
            with IQ_LOCK:
                logging.disable(logging.CRITICAL)
                client.change_balance(bal_mode)
                order_id = client.buy_digital_spot(pair, float(amount), iq_dir, 1)
            if order_id and str(order_id).lower() != "error":
                if target_cid == int(OWNER_ID):
                    STATS["daily_trades"] += 1
                acc_lbl = get_active_email(target_cid) or bal_mode
                return True, order_id, True, f"Placed {iq_dir.upper()} {format_money(amount, target_cid)} (30s) on {acc_lbl}"
        except Exception:
            pass

    exp_min = max(1, int(round(int(duration_sec or 60) / 60.0)))
    ok, trade_id, msg = execute_iq_trade(pair, direction, amount, expiry_sec=exp_min * 60, cid=target_cid)
    return ok, trade_id, False, msg


def qt_wait_scalp_result(trade_id, duration_sec: int, stake: float, payout_rate: float, is_digital: bool, cid: int = OWNER_ID, max_wait_sec: int = 240):
    if not trade_id:
        return "LOSS", -abs(float(stake))

    time.sleep(max(5, int(duration_sec)) + 2)
    start_ts = time.time()
    poll_interval = 2.0

    while (time.time() - start_ts) < max_wait_sec:
        client = get_active_client(cid)
        if not client:
            time.sleep(2.0)
            continue

        try:
            with IQ_LOCK:
                logging.disable(logging.CRITICAL)

                if is_digital and hasattr(client, "check_win_digital_v2"):
                    done, pnl = client.check_win_digital_v2(trade_id)
                    if done:
                        pnl_val = float(pnl or 0.0)
                        if pnl_val > 0:
                            return "WIN", round(pnl_val, 2)
                        return "LOSS", -abs(float(stake))

                if hasattr(client, "check_win_v4"):
                    res = client.check_win_v4(trade_id)
                    status, pnl = _parse_win_response(res, stake, payout_rate)
                    if status in ("WIN", "LOSS"):
                        return status, pnl

                if hasattr(client, "check_win_v3"):
                    profit = client.check_win_v3(trade_id)
                    if profit is not None:
                        p_val = float(profit)
                        if p_val > 0:
                            return "WIN", round(p_val, 2)
                        if p_val < 0:
                            return "LOSS", -abs(float(stake))

        except Exception:
            pass

        time.sleep(poll_interval)
        if time.time() - start_ts > 45:
            poll_interval = 3.0

    try:
        curr_bal = get_real_balance(cid=cid)
        prev_bal = STATS.get("real_balance", curr_bal) if int(cid) == int(OWNER_ID) else curr_bal
        if curr_bal > prev_bal + 0.01:
            return "WIN", round(curr_bal - prev_bal, 2)
    except Exception:
        pass

    return "LOSS", -abs(float(stake))


# =========================================================
# GUIDED FLOW: SCAN -> CHOOSE PAIR -> CHOOSE STAKE -> CHOOSE EXPIRY -> FIRE
# =========================================================
def qt_render_pair_picker(cid: int, message_id: int):
    """Step 1: Silently scan and present high-confidence ready pairs."""
    target_cid = int(cid)
    if target_cid in ACTIVE_QT_SESSIONS:
        bot.send_message(target_cid, "⚡ A Quick Trade is already active. Please wait for it to finish.")
        return

    _safe_edit_message(
        target_cid,
        message_id,
        "🔍 **Swift-scanning OTC pairs for high-confidence setups...**",
    )

    ready = qt_scan_all_otc(duration_sec=60, cid=target_cid)
    mode_lbl = get_user_mode(target_cid)
    bal = float(get_real_balance(cid=target_cid) or 0.0)
    kb = types.InlineKeyboardMarkup()

    if ready:
        lines = [
            f"⚡ **QUICK TRADE TERMINAL** • `{mode_lbl}`",
            f"📌 **STEP 1/3: CHOOSE PAIR**",
            f"━━━━━━━━━━━━━━━━━━━━━━",
            f"💰 **Balance:** `{format_money(bal, target_cid)}`",
            qt_format_stats_bar(target_cid),
            "━━━━━━━━━━━━━━━━━━━━━━",
            "✅ **High-Confidence Ready Setups (Tap a pair):**\n",
        ]
        for item in ready[:8]:
            pair = item["pair"]
            disp = PAIR_EMOJI.get(pair, pair)
            sig = item["signal"]
            arrow = "🟢 CALL" if sig == "CALL" else "🔴 PUT"
            tag = item.get("tag") or "SETUP"
            lines.append(
                f"• **{disp}** — {arrow} (`{tag}` • `{item['payout']}%` • `{item['score']}%`)"
            )
            kb.row(
                types.InlineKeyboardButton(
                    f"{'🟢' if sig == 'CALL' else '🔴'} {pair} ({item['payout']}% • {item['score']}% {sig})",
                    callback_data=f"qt_pair:{pair}",
                )
            )
        text = "\n".join(lines)
    else:
        pool = [p for p in qt_get_otc_pool() if not is_pair_blocked(p)][:6]
        text = (
            f"⚡ **QUICK TRADE TERMINAL** • `{mode_lbl}`\n"
            f"📌 **STEP 1/3: CHOOSE PAIR**\n"
            f"━━━━━━━━━━━━━━━━━━━━━━\n"
            f"💰 **Balance:** `{format_money(bal, target_cid)}`\n"
            f"{qt_format_stats_bar(target_cid)}\n"
            f"━━━━━━━━━━━━━━━━━━━━━━\n"
            f"⏳ **No pair is at `{QT_MIN_READY_SCORE}%+` confidence right now.**\n"
            "Tap **🔄 Refresh Scan** for fresh setups, or pick a pair below to wait up to 90s for a valid trigger:"
        )
        for pair in pool:
            pay_pct = int(round((float(get_payout(pair) or 0.85)) * 100))
            kb.row(types.InlineKeyboardButton(f"📊 {pair} ({pay_pct}%)", callback_data=f"qt_pair:{pair}"))

    kb.row(
        types.InlineKeyboardButton("🔄 Refresh Scan", callback_data="qt_scan"),
        types.InlineKeyboardButton("🏠 Main Menu", callback_data="qt_home"),
    )

    if not _safe_edit_message(target_cid, message_id, text, reply_markup=kb):
        bot.send_message(target_cid, text, parse_mode="Markdown", reply_markup=kb)


def qt_render_stake_picker(cid: int, message_id: int):
    """Step 2: Choose stake for the selected pair."""
    target_cid = int(cid)
    cfg = PENDING_QT_CONFIGS.get(target_cid)
    if not cfg or not cfg.get("pair"):
        qt_render_pair_picker(target_cid, message_id)
        return

    pair = cfg["pair"]
    disp = PAIR_EMOJI.get(pair, pair)
    mode_lbl = get_user_mode(target_cid)
    bal = float(get_real_balance(cid=target_cid) or 0.0)
    presets = qt_get_presets(target_cid)

    text = (
        f"⚡ **QUICK TRADE TERMINAL** • `{mode_lbl}`\n"
        f"📌 **STEP 2/3: CHOOSE STAKE**\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"🎯 **Selected Pair:** **{disp}**\n"
        f"💰 **Balance:** `{format_money(bal, target_cid)}`\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        "💵 **Select your stake amount:**"
    )

    kb = types.InlineKeyboardMarkup()
    btns = [
        types.InlineKeyboardButton(f"💵 {format_money(amt, target_cid)}", callback_data=f"qt_stake:{amt}")
        for amt in presets
    ]
    kb.row(*btns[:2])
    if len(btns) > 2:
        kb.row(*btns[2:])
    kb.row(types.InlineKeyboardButton("✏️ Custom Stake", callback_data="qt_custom_stake"))
    kb.row(
        types.InlineKeyboardButton("⬅️ Change Pair", callback_data="qt_scan"),
        types.InlineKeyboardButton("🏠 Main Menu", callback_data="qt_home"),
    )

    if not _safe_edit_message(target_cid, message_id, text, reply_markup=kb):
        bot.send_message(target_cid, text, parse_mode="Markdown", reply_markup=kb)


def qt_render_expiry_picker(cid: int, message_id: int):
    """Step 3: Choose expiry time; selecting one scans & executes automatically."""
    target_cid = int(cid)
    cfg = PENDING_QT_CONFIGS.get(target_cid)
    if not cfg or not cfg.get("pair") or not cfg.get("stake"):
        qt_render_pair_picker(target_cid, message_id)
        return

    pair = cfg["pair"]
    disp = PAIR_EMOJI.get(pair, pair)
    stake = float(cfg["stake"])
    mode_lbl = get_user_mode(target_cid)

    text = (
        f"⚡ **QUICK TRADE TERMINAL** • `{mode_lbl}`\n"
        f"📌 **STEP 3/3: CHOOSE EXPIRY**\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"🎯 **Selected Pair:** **{disp}**\n"
        f"💵 **Stake:** `{format_money(stake, target_cid)}`\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        "⏱ **Choose expiry — the bot will scan & execute immediately:**"
    )

    kb = types.InlineKeyboardMarkup()
    exp_btns = [
        types.InlineKeyboardButton(f"⏱ {lbl}", callback_data=f"qt_exp:{sec}")
        for sec, lbl in QT_EXPIRY_OPTIONS
    ]
    kb.row(*exp_btns[:3])
    kb.row(*exp_btns[3:])
    kb.row(types.InlineKeyboardButton("✏️ Custom Expiry", callback_data="qt_custom_exp"))
    kb.row(
        types.InlineKeyboardButton("⬅️ Change Stake", callback_data="qt_back_stake"),
        types.InlineKeyboardButton("🏠 Main Menu", callback_data="qt_home"),
    )

    if not _safe_edit_message(target_cid, message_id, text, reply_markup=kb):
        bot.send_message(target_cid, text, parse_mode="Markdown", reply_markup=kb)


def _qt_run_trade_worker(cid: int, message_id: int, pair: str, stake: float, expiry_sec: int):
    """Step 4: Confirms high-confidence Reversal/Momentum setup on chosen pair, executes, and reports."""
    target_cid = int(cid)
    ACTIVE_QT_SESSIONS.add(target_cid)
    mode_lbl = get_user_mode(target_cid)
    disp = PAIR_EMOJI.get(pair, pair)

    try:
        hit = None
        deadline = time.time() + 90
        tick = 0
        while time.time() < deadline:
            tick += 1
            res = qt_scan_otc_pair(pair, duration_sec=expiry_sec, cid=target_cid)
            if res and res.get("signal") in ("CALL", "PUT") and res.get("score", 0) >= QT_MIN_READY_SCORE:
                hit = res
                break
            if tick == 1 or tick % 10 == 0:
                _safe_edit_message(
                    target_cid,
                    message_id,
                    (
                        f"⚡ **QUICK TRADE TERMINAL** • `{mode_lbl}`\n"
                        f"🔍 **SCANNING SETUP**  |  ⏱ `{expiry_sec}s`\n"
                        f"━━━━━━━━━━━━━━━━━━━━━━\n"
                        f"📌 **Pair:** **{disp}**\n"
                        f"💵 **Stake:** `{format_money(stake, target_cid)}`\n"
                        f"━━━━━━━━━━━━━━━━━━━━━━\n"
                        f"📡 Waiting for `{QT_MIN_READY_SCORE}%+` Reversal or Momentum confirmation..."
                    ),
                )
            time.sleep(0.5)

        if not hit:
            kb = types.InlineKeyboardMarkup()
            kb.row(
                types.InlineKeyboardButton("🔄 Scan Ready Pairs", callback_data="qt_scan"),
                types.InlineKeyboardButton("🏠 Main Menu", callback_data="qt_home"),
            )
            _safe_edit_message(
                target_cid,
                message_id,
                (
                    f"⚡ **QUICK TRADE TERMINAL** • `{mode_lbl}`\n"
                    f"⏳ **NO TRIGGER**  |  ⏱ `{expiry_sec}s`\n"
                    f"━━━━━━━━━━━━━━━━━━━━━━\n"
                    f"📌 **Pair:** **{disp}**\n"
                    f"💵 **Stake:** `{format_money(stake, target_cid)}` *(Untouched)*\n"
                    f"━━━━━━━━━━━━━━━━━━━━━━\n"
                    f"📡 No `{QT_MIN_READY_SCORE}%+` setup confirmed within 90s. Capital protected."
                ),
                reply_markup=kb,
            )
            return

        direction = hit["signal"]
        payout_pct = int(hit.get("payout") or 85)
        payout_rate = payout_pct / 100.0
        arrow = "🟢 CALL" if direction == "CALL" else "🔴 PUT"
        tag = hit.get("tag") or "SETUP"
        score = hit.get("score", QT_MIN_READY_SCORE)
        rsi_val = hit.get("rsi", 50.0)

        _safe_edit_message(
            target_cid,
            message_id,
            (
                f"⚡ **QUICK TRADE TERMINAL** • `{mode_lbl}`\n"
                f"🚀 **FIRING ORDER**  |  ⏱ `{expiry_sec}s`\n"
                f"━━━━━━━━━━━━━━━━━━━━━━\n"
                f"📌 **Pair:** **{disp}** (`{payout_pct}%`)\n"
                f"🎯 **Signal:** {arrow} • `{tag}`\n"
                f"📊 **Confidence:** `{score}%`  |  `RSI(7): {rsi_val}`\n"
                f"💵 **Stake:** `{format_money(stake, target_cid)}`\n"
                f"━━━━━━━━━━━━━━━━━━━━━━\n"
                f"📡 Submitting execution request..."
            ),
        )

        ok, order_id, is_digital, msg = qt_execute_otc_scalp(pair, direction, stake, expiry_sec, cid=target_cid)
        if not ok or not order_id:
            kb = types.InlineKeyboardMarkup()
            kb.row(
                types.InlineKeyboardButton("🔁 Retry Pair", callback_data="qt_repeat"),
                types.InlineKeyboardButton("🔄 Scan Ready Pairs", callback_data="qt_scan"),
            )
            _safe_edit_message(
                target_cid,
                message_id,
                (
                    f"⚡ **QUICK TRADE TERMINAL** • `{mode_lbl}`\n"
                    f"⚠️ **ORDER REJECTED**  |  ⏱ `{expiry_sec}s`\n"
                    f"━━━━━━━━━━━━━━━━━━━━━━\n"
                    f"📌 **Pair:** **{disp}** • {arrow}\n"
                    f"💵 **Stake:** `{format_money(stake, target_cid)}`\n"
                    f"━━━━━━━━━━━━━━━━━━━━━━\n"
                    f"📡 Reason: `{msg}`"
                ),
                reply_markup=kb,
            )
            return

        _safe_edit_message(
            target_cid,
            message_id,
            (
                f"⚡ **QUICK TRADE TERMINAL** • `{mode_lbl}`\n"
                f"🔥 **POSITION LIVE**  |  ⏱ `{expiry_sec}s`\n"
                f"━━━━━━━━━━━━━━━━━━━━━━\n"
                f"📌 **Pair:** **{disp}** (`{payout_pct}%`)\n"
                f"🎯 **Direction:** {arrow} • `{tag}`\n"
                f"💵 **Stake:** `{format_money(stake, target_cid)}`\n"
                f"━━━━━━━━━━━━━━━━━━━━━━\n"
                f"📡 Trade active in market — awaiting expiry settlement..."
            ),
        )

        status, pnl = qt_wait_scalp_result(
            order_id,
            expiry_sec,
            stake,
            payout_rate,
            is_digital,
            cid=target_cid,
        )
        qt_record_stat(target_cid, status, pnl)
        new_bal = float(get_real_balance(cid=target_cid) or 0.0)

        if status == "WIN":
            QT_RECOVERY.pop(target_cid, None)
            if target_cid == int(OWNER_ID):
                STATS["wins"] += 1
            state_badge = "🟢 TRADE WON"
            pnl_txt = f"+{format_money(abs(pnl), target_cid)}"
            kb = types.InlineKeyboardMarkup()
            kb.row(
                types.InlineKeyboardButton("🔁 Trade Again", callback_data="qt_repeat"),
                types.InlineKeyboardButton("🔄 Scan Ready Pairs", callback_data="qt_scan"),
            )
            kb.row(types.InlineKeyboardButton("🏠 Main Menu", callback_data="qt_home"))
        else:
            rec_stake = qt_compute_recovery(stake, cid=target_cid)
            QT_RECOVERY[target_cid] = rec_stake
            if target_cid == int(OWNER_ID):
                STATS["loss"] += 1
            state_badge = "🔴 TRADE LOST"
            pnl_txt = f"-{format_money(abs(pnl), target_cid)}"
            kb = types.InlineKeyboardMarkup()
            kb.row(
                types.InlineKeyboardButton(
                    f"🛡️ Smart Recovery ({format_money(rec_stake, target_cid)})",
                    callback_data="qt_recover",
                )
            )
            kb.row(
                types.InlineKeyboardButton("🔁 Base Stake Again", callback_data="qt_repeat"),
                types.InlineKeyboardButton("🔄 Scan Ready Pairs", callback_data="qt_scan"),
            )
            kb.row(types.InlineKeyboardButton("🏠 Main Menu", callback_data="qt_home"))

        result_text = (
            f"⚡ **QUICK TRADE TERMINAL** • `{mode_lbl}`\n"
            f"{state_badge}  |  ⏱ `{expiry_sec}s`  |  `{tag}`\n"
            f"━━━━━━━━━━━━━━━━━━━━━━\n"
            f"📌 **Pair:** **{disp}** • {arrow}\n"
            f"💵 **Stake:** `{format_money(stake, target_cid)}`\n"
            f"📊 **Trade P&L:** `{pnl_txt}`\n"
            f"💰 **Balance:** `{format_money(new_bal, target_cid)}`\n"
            f"━━━━━━━━━━━━━━━━━━━━━━\n"
            f"{qt_format_stats_bar(target_cid)}"
        )

        _safe_edit_message(target_cid, message_id, result_text, reply_markup=kb)
    finally:
        ACTIVE_QT_SESSIONS.discard(target_cid)


def _qt_custom_stake_handler(message, card_msg_id: int):
    if not is_allowed(message.from_user.id):
        return
    cid = int(message.chat.id)
    raw = (message.text or "").replace("₦", "").replace("$", "").replace(",", "").strip()
    try:
        amt = float(raw)
        if amt <= 0:
            raise ValueError
    except ValueError:
        bot.send_message(cid, "⚠️ Invalid amount. Tap **✏️ Custom Stake** again.", parse_mode="Markdown")
        return

    cfg = PENDING_QT_CONFIGS.setdefault(cid, {})
    cfg["stake"] = round(amt, 0) if is_real_mode(cid) else round(amt, 2)
    qt_render_expiry_picker(cid, card_msg_id)


def _qt_custom_exp_handler(message, card_msg_id: int):
    if not is_allowed(message.from_user.id):
        return
    cid = int(message.chat.id)
    txt = (message.text or "").strip().lower().replace(" ", "")
    try:
        if txt.endswith("m"):
            sec = int(round(float(txt[:-1]) * 60))
        elif txt.endswith("s"):
            sec = int(round(float(txt[:-1])))
        else:
            sec = int(round(float(txt)))
        if sec < 15 or sec > 3600:
            raise ValueError
    except ValueError:
        bot.send_message(cid, "⚠️ Invalid expiry. Enter e.g. `30s`, `60s`, `2m`, or `5m`.", parse_mode="Markdown")
        return

    cfg = PENDING_QT_CONFIGS.get(cid) or {}
    pair = cfg.get("pair")
    stake = float(cfg.get("stake") or 0.0)
    if not pair or stake <= 0:
        qt_render_pair_picker(cid, card_msg_id)
        return

    cfg["expiry_sec"] = sec
    threading.Thread(
        target=_qt_run_trade_worker,
        args=(cid, card_msg_id, pair, stake, sec),
        daemon=True,
    ).start()


def handle_quick_trade_callback(call) -> bool:
    data = call.data or ""
    if not (
        data in (
            "qt_scan",
            "qt_start",
            "qt_custom_stake",
            "qt_custom_exp",
            "qt_back_stake",
            "qt_repeat",
            "qt_recover",
            "qt_reset_stats",
        )
        or data.startswith("qt_pair:")
        or data.startswith("qt_stake:")
        or data.startswith("qt_exp:")
    ):
        return False

    cid = int(call.message.chat.id)
    mid = call.message.message_id

    if data in ("qt_scan", "qt_start"):
        if cid in ACTIVE_QT_SESSIONS:
            bot.answer_callback_query(call.id, "Quick Trade already running!", show_alert=True)
            return True
        bot.answer_callback_query(call.id, "Scanning ready pairs...")
        qt_render_pair_picker(cid, mid)
        return True

    if data == "qt_reset_stats":
        QT_SESSION_STATS.pop(qt_stats_key(cid), None)
        QT_RECOVERY.pop(cid, None)
        bot.answer_callback_query(call.id, "QT stats reset.")
        qt_render_pair_picker(cid, mid)
        return True

    if data.startswith("qt_pair:"):
        pair = data.split(":", 1)[1].strip().upper()
        PENDING_QT_CONFIGS[cid] = {"pair": pair}
        bot.answer_callback_query(call.id, f"Selected {pair}")
        qt_render_stake_picker(cid, mid)
        return True

    if data == "qt_back_stake":
        bot.answer_callback_query(call.id)
        qt_render_stake_picker(cid, mid)
        return True

    if data.startswith("qt_stake:"):
        amt = float(data.split(":", 1)[1])
        cfg = PENDING_QT_CONFIGS.setdefault(cid, {})
        cfg["stake"] = round(amt, 0) if is_real_mode(cid) else round(amt, 2)
        bot.answer_callback_query(call.id, f"Stake: {format_money(cfg['stake'], cid)}")
        qt_render_expiry_picker(cid, mid)
        return True

    if data == "qt_custom_stake":
        bot.answer_callback_query(call.id)
        prompt = bot.send_message(cid, "💵 Enter **Stake** amount (e.g. `1400` or `2`):", parse_mode="Markdown")
        bot.register_next_step_handler(prompt, lambda m: _qt_custom_stake_handler(m, mid))
        return True

    if data.startswith("qt_exp:"):
        if cid in ACTIVE_QT_SESSIONS:
            bot.answer_callback_query(call.id, "Trade already in progress!", show_alert=True)
            return True
        exp_sec = int(data.split(":", 1)[1])
        cfg = PENDING_QT_CONFIGS.get(cid) or {}
        pair = cfg.get("pair")
        stake = float(cfg.get("stake") or 0.0)
        if not pair or stake <= 0:
            bot.answer_callback_query(call.id, "Select pair & stake first.")
            qt_render_pair_picker(cid, mid)
            return True
        cfg["expiry_sec"] = exp_sec
        bot.answer_callback_query(call.id, f"Scanning & executing on {pair}...")
        threading.Thread(
            target=_qt_run_trade_worker,
            args=(cid, mid, pair, stake, exp_sec),
            daemon=True,
        ).start()
        return True

    if data == "qt_custom_exp":
        bot.answer_callback_query(call.id)
        prompt = bot.send_message(cid, "⏱ Enter **Expiry** (e.g. `30s`, `60s`, `2m`, `5m`):", parse_mode="Markdown")
        bot.register_next_step_handler(prompt, lambda m: _qt_custom_exp_handler(m, mid))
        return True

    if data == "qt_repeat":
        if cid in ACTIVE_QT_SESSIONS:
            bot.answer_callback_query(call.id, "Trade already in progress!", show_alert=True)
            return True
        cfg = PENDING_QT_CONFIGS.get(cid) or {}
        pair = cfg.get("pair")
        stake = float(cfg.get("stake") or 0.0)
        exp_sec = int(cfg.get("expiry_sec") or 60)
        if not pair or stake <= 0:
            bot.answer_callback_query(call.id, "Pick a pair first.")
            qt_render_pair_picker(cid, mid)
            return True
        bot.answer_callback_query(call.id, f"Re-scanning {pair}...")
        threading.Thread(
            target=_qt_run_trade_worker,
            args=(cid, mid, pair, stake, exp_sec),
            daemon=True,
        ).start()
        return True

    if data == "qt_recover":
        if cid in ACTIVE_QT_SESSIONS:
            bot.answer_callback_query(call.id, "Trade already in progress!", show_alert=True)
            return True
        cfg = PENDING_QT_CONFIGS.get(cid) or {}
        pair = cfg.get("pair")
        exp_sec = int(cfg.get("expiry_sec") or 60)
        rec_stake = float(QT_RECOVERY.get(cid) or 0.0)
        if not pair:
            bot.answer_callback_query(call.id, "Pick a pair first.")
            qt_render_pair_picker(cid, mid)
            return True
        if rec_stake <= 0:
            base_stake = float(cfg.get("stake") or qt_get_presets(cid)[0])
            rec_stake = qt_compute_recovery(base_stake, cid=cid)
        bot.answer_callback_query(
            call.id,
            f"Firing Smart Recovery ({format_money(rec_stake, cid)}) on {pair}...",
        )
        threading.Thread(
            target=_qt_run_trade_worker,
            args=(cid, mid, pair, rec_stake, exp_sec),
            daemon=True,
        ).start()
        return True

    return False


# =========================================================
# COPY TRADING FOR QUICK TRADE
# =========================================================
def is_copy_trading_enabled(cid: int) -> bool:
    with COPY_LOCK:
        cfg = COPY_SUBSCRIBERS.get(int(cid))
        return bool(cfg and cfg.get("enabled"))


def toggle_copy_trading(cid: int) -> bool:
    target_cid = int(cid)
    with COPY_LOCK:
        cfg = COPY_SUBSCRIBERS.setdefault(target_cid, {"enabled": False, "stake": None, "risk_pct": 0.02})
        cfg["enabled"] = not cfg["enabled"]
        return cfg["enabled"]


def set_copy_stake(cid: int, stake: float):
    target_cid = int(cid)
    with COPY_LOCK:
        cfg = COPY_SUBSCRIBERS.setdefault(target_cid, {"enabled": True, "stake": None, "risk_pct": 0.02})
        cfg["stake"] = float(stake)
        cfg["enabled"] = True


def _resolve_copy_stake(cid: int, balance: float) -> float:
    target_cid = int(cid)
    with COPY_LOCK:
        cfg = COPY_SUBSCRIBERS.get(target_cid, {})
        fixed = cfg.get("stake")
        risk_pct = float(cfg.get("risk_pct", 0.02))

    cur = get_user_currency(target_cid)
    min_stake = 500.0 if cur == "NGN" else 1.0
    if fixed is not None and float(fixed) > 0:
        raw = float(fixed)
    else:
        raw = max(min_stake, float(balance) * risk_pct)

    raw = min(raw, float(balance) * 0.25)
    return round(raw, 0) if cur == "NGN" else round(raw, 2)


def _execute_subscriber_copy_trade(sub_cid: int, pair: str, direction: str, duration_sec: int, leader_name: str = "Admin Quick Trade"):
    target_cid = int(sub_cid)
    client = get_active_client(target_cid)
    if not client:
        bot.send_message(
            target_cid,
            "⚠️ **Copy Trade Skipped:** Your IQ Option account is not connected. Use `/connect` or `/login`.",
            parse_mode="Markdown",
        )
        return

    bal = get_real_balance(cid=target_cid)
    stake = _resolve_copy_stake(target_cid, bal)
    if bal < stake or stake <= 0:
        bot.send_message(
            target_cid,
            f"⚠️ **Copy Trade Skipped:** Insufficient balance (`{format_user_money(target_cid, bal)}`).",
            parse_mode="Markdown",
        )
        return

    payout_rate = float(get_payout(pair) or 0.85)
    ok, order_id, is_digital, exec_msg = qt_execute_otc_scalp(pair, direction, stake, duration_sec, cid=target_cid)
    if not ok or not order_id:
        bot.send_message(
            target_cid,
            f"⚠️ **Copy Trade Rejected** on `{pair}`: {exec_msg}",
            parse_mode="Markdown",
        )
        return

    exp_lbl = _marathon_format_expiry(duration_sec)
    live_msg = bot.send_message(
        target_cid,
        f"📡 **COPY TRADE EXECUTED**\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"👤 **Source:** `{leader_name}`\n"
        f"💱 **Pair:** {PAIR_EMOJI.get(pair, pair)} (`{direction}`)\n"
        f"⏱ **Expiry:** `{exp_lbl}`\n"
        f"💵 **Stake:** `{format_user_money(target_cid, stake)}`\n"
        f"🆔 **Order ID:** `{order_id}`\n"
        f"⏳ *Waiting for trade result...*",
        parse_mode="Markdown",
    )

    status, pnl = qt_wait_scalp_result(order_id, duration_sec, stake, payout_rate, is_digital, cid=target_cid)
    new_bal = get_real_balance(cid=target_cid)

    if status == "WIN" and pnl > 0:
        res_txt = f"✅ **WIN** `+{format_user_money(target_cid, pnl)}`"
    elif status == "WIN" and pnl == 0:
        res_txt = "⚖️ **TIE** (Stake returned)"
    else:
        res_txt = f"❌ **LOSS** `-{format_user_money(target_cid, stake)}`"

    try:
        bot.edit_message_text(
            chat_id=target_cid,
            message_id=live_msg.message_id,
            text=(
                f"📡 **COPY TRADE RESULT**\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"💱 **Pair:** {PAIR_EMOJI.get(pair, pair)} (`{direction}` | `{exp_lbl}`)\n"
                f"💵 **Stake:** `{format_user_money(target_cid, stake)}`\n"
                f"🏁 **Outcome:** {res_txt}\n"
                f"💰 **Balance:** `{format_user_money(target_cid, new_bal)}`"
            ),
            parse_mode="Markdown",
        )
    except Exception:
        pass


def broadcast_quick_trade(leader_cid: int, pair: str, direction: str, duration_sec: int):
    if int(leader_cid) != int(OWNER_ID):
        return
    with COPY_LOCK:
        targets = [
            cid for cid, cfg in COPY_SUBSCRIBERS.items()
            if cfg.get("enabled") and int(cid) != int(leader_cid) and is_allowed(cid)
        ]
    for sub_cid in targets:
        threading.Thread(
            target=_execute_subscriber_copy_trade,
            args=(sub_cid, pair, direction, int(duration_sec), "Admin Quick Trade"),
            daemon=True,
        ).start()


def render_copy_trade_menu(cid: int, mid: int):
    target_cid = int(cid)
    enabled = is_copy_trading_enabled(target_cid)
    client = get_active_client(target_cid)
    bal = get_real_balance(cid=target_cid)
    cur = get_user_currency(target_cid)
    mode = get_user_mode(target_cid)

    with COPY_LOCK:
        cfg = COPY_SUBSCRIBERS.get(target_cid, {})
        fixed_stake = cfg.get("stake")

    stake_txt = (
        format_user_money(target_cid, fixed_stake)
        if fixed_stake
        else f"Auto 2% ({format_user_money(target_cid, _resolve_copy_stake(target_cid, bal))})"
    )

    text = (
        "📡 **COPY TRADING — QUICK TRADE MIRROR**\n"
        "━━━━━━━━━━━━━━━━━━\n"
        f"🔌 **Account:** `{'Connected' if client else 'Not Logged In'}` (`{mode} {cur}`)\n"
        f"💰 **Balance:** `{format_user_money(target_cid, bal)}`\n"
        f"🟢 **Copy Status:** `{'ACTIVE (Auto-Copying)' if enabled else 'OFF'}`\n"
        f"💵 **Copy Stake:** `{stake_txt}`\n\n"
        "_When ON, Quick Trades executed by the owner automatically run on your connected account._"
    )

    mk = types.InlineKeyboardMarkup(row_width=1)
    if not client:
        mk.add(types.InlineKeyboardButton("🔐 Login IQ Option", callback_data="acc_add"))
    mk.add(
        types.InlineKeyboardButton(
            "🔴 Turn OFF Copy Trade" if enabled else "🟢 Turn ON Copy Trade",
            callback_data="copy_trade_toggle",
        ),
        types.InlineKeyboardButton("💵 Set Copy Stake", callback_data="copy_trade_set_stake"),
        types.InlineKeyboardButton("🏠 Main Menu", callback_data="qt_home"),
    )

    try:
        bot.edit_message_text(chat_id=target_cid, message_id=mid, text=text, parse_mode="Markdown", reply_markup=mk)
    except Exception:
        bot.send_message(target_cid, text, parse_mode="Markdown", reply_markup=mk)


def _copy_stake_step(message, menu_msg_id: int):
    if not is_allowed(message.from_user.id):
        return
    cid = int(message.chat.id)
    raw = (message.text or "").replace("₦", "").replace("$", "").replace(",", "").strip()
    try:
        amt = float(raw)
        if amt <= 0:
            raise ValueError
    except ValueError:
        bot.send_message(cid, "⚠️ Invalid amount. Tap **💵 Set Copy Stake** again and enter a positive number.", parse_mode="Markdown")
        return

    set_copy_stake(cid, amt)
    render_copy_trade_menu(cid, menu_msg_id)


def handle_copy_trade_callback(call) -> bool:
    data = call.data or ""
    if data not in ("copy_trade_menu", "copy_trade_toggle", "copy_trade_set_stake"):
        return False

    cid = int(call.message.chat.id)
    mid = call.message.message_id

    if data == "copy_trade_menu":
        bot.answer_callback_query(call.id)
        render_copy_trade_menu(cid, mid)
        return True

    if data == "copy_trade_toggle":
        if not get_active_client(cid):
            bot.answer_callback_query(call.id, "Connect your IQ Option account first (/connect)!", show_alert=True)
            return True
        state = toggle_copy_trading(cid)
        bot.answer_callback_query(call.id, "Copy Trading ON!" if state else "Copy Trading OFF.")
        render_copy_trade_menu(cid, mid)
        return True

    if data == "copy_trade_set_stake":
        if not get_active_client(cid):
            bot.answer_callback_query(call.id, "Connect your IQ Option account first (/connect)!", show_alert=True)
            return True
        bot.answer_callback_query(call.id)
        cur = get_user_currency(cid)
        prompt = bot.send_message(
            cid,
            f"💵 Enter your fixed **Copy Trade Stake** in **{cur}** (e.g. `1400` or `2`):",
            parse_mode="Markdown",
        )
        bot.register_next_step_handler(prompt, lambda msg: _copy_stake_step(msg, mid))
        return True

    return False


def qt_open_scanner_screen(cid: int, mid: int, force_normal: bool = False, force_recovery: bool = False):
    target_cid = int(cid)
    scans = qt_scan_all_otc(60, cid=target_cid)
    key = qt_stats_key(target_cid)
    prev = QT_LAST_OUTCOME.get(key)

    use_recovery = force_recovery or (not force_normal and prev and prev.get("status") == "LOSS")

    if use_recovery:
        lost_stake = prev.get("stake", qt_get_presets(target_cid)[0]) if prev else qt_get_presets(target_cid)[0]
        rec_stake = qt_compute_recovery(lost_stake, cid=target_cid)
        duration_sec = prev.get("duration", 30) if prev else 30
        time_lbl = "30 Sec" if duration_sec == 30 else "1 Min"

        QT_RECOVERY[key] = {"active": True, "stake": rec_stake, "duration": duration_sec}
        QT_STATE[target_cid] = {
            "pair": None,
            "duration": duration_sec,
            "amount": rec_stake,
            "is_recovery": True,
        }

        board = qt_render_scanner_board(target_cid, scans, is_recovery=True)
        mk = types.InlineKeyboardMarkup(row_width=2)
        mk.add(
            *[
                types.InlineKeyboardButton(
                    f"🛡️ {s['pair']} ({s['score']}%)",
                    callback_data=f"qt_rec_pair:{s['pair']}",
                )
                for s in scans
            ]
        )
        mk.add(
            types.InlineKeyboardButton("🔄 Rescan Live", callback_data="qt_rescan_rec"),
            types.InlineKeyboardButton("↩️ Normal Mode", callback_data="qt_rescan_norm"),
        )
        mk.add(types.InlineKeyboardButton("🏠 Main Menu", callback_data="qt_home"))

        text = (
            f"{board}\n"
            f"💰 **Recovery Stake:** `{format_money(rec_stake, target_cid)}` | ⏱ **Expiry:** `{time_lbl}`\n"
            f"🎯 *Tap an OTC pair — the bot will analyze & execute automatically!*"
        )
        try:
            bot.edit_message_text(text, target_cid, mid, parse_mode="Markdown", reply_markup=mk)
        except Exception:
            bot.send_message(target_cid, text, parse_mode="Markdown", reply_markup=mk)
        return

    QT_RECOVERY.pop(key, None)
    QT_STATE[target_cid] = {"is_recovery": False}

    board = qt_render_scanner_board(target_cid, scans, is_recovery=False)
    mk = types.InlineKeyboardMarkup(row_width=2)
    mk.add(
        *[
            types.InlineKeyboardButton(
                f"⚡ {s['pair']} ({s['score']}%)",
                callback_data=f"qt_pair:{s['pair']}",
            )
            for s in scans
        ]
    )
    mk.add(
        types.InlineKeyboardButton("🔄 Rescan Live", callback_data="qt_rescan_norm"),
        types.InlineKeyboardButton("🧹 Reset Stats", callback_data="qt_reset_stats"),
    )
    mk.add(types.InlineKeyboardButton("🏠 Main Menu", callback_data="qt_home"))

    text = f"{board}\n👇 **Pick an OTC pair with a good setup:**"
    try:
        bot.edit_message_text(text, target_cid, mid, parse_mode="Markdown", reply_markup=mk)
    except Exception:
        bot.send_message(target_cid, text, parse_mode="Markdown", reply_markup=mk)


def qt_run_analyzing_and_execute(cid: int, mid: int, amount: float, is_recovery: bool = False):
    target_cid = int(cid)
    state = QT_STATE.get(target_cid)
    if not state or "pair" not in state or "duration" not in state:
        bot.send_message(target_cid, "⚠️ Quick Trade session expired. Tap /start.")
        return

    pair = state["pair"]
    duration = state["duration"]
    time_lbl = "30 Sec" if duration == 30 else "1 Min"
    mode_tag = "🛡️ Smart Recovery" if is_recovery else "⚡ OTC Quick Trade"
    snap = qt_scan_otc_pair(pair, duration, cid=target_cid)

    analyzing_txt = (
        f"🔍 **Analyzing {PAIR_EMOJI.get(pair, pair)} ({time_lbl})...**\n"
        f"• **Mode:** `{mode_tag}` (`{get_user_mode(target_cid)}`)\n"
        f"• **Stake:** `{format_money(amount, target_cid)}`\n"
        f"• **Live Pulse:** {qt_build_bar(snap['score'])} `{snap['score']}%` | {snap['mom_badge']} | RSI(7): `{snap['rsi']}`\n"
        f"⏳ *Locking momentum + EMA(5/13) + RSI(7) execution...*"
    )
    try:
        bot.edit_message_text(analyzing_txt, target_cid, mid, parse_mode="Markdown")
    except Exception:
        sent = bot.send_message(target_cid, analyzing_txt, parse_mode="Markdown")
        mid = sent.message_id

    def _worker():
        last_snap = qt_scan_otc_pair(pair, duration, cid=target_cid)
        direction = last_snap["signal"]

        ok, trade_id, is_digital, exec_msg = qt_execute_otc_scalp(pair, direction, amount, duration, cid=target_cid)
        if not ok:
            bot.edit_message_text(
                f"❌ **Trade Not Placed ({pair})**\n"
                f"• **Reason:** `{exec_msg}`\n"
                f"• {qt_format_stats_bar(target_cid)}",
                target_cid,
                mid,
                parse_mode="Markdown",
                reply_markup=qt_new_opportunity_markup(),
            )
            QT_STATE.pop(target_cid, None)
            return

        if target_cid == int(OWNER_ID):
            broadcast_quick_trade(target_cid, pair, direction, duration)

        dir_badge = "🟢 CALL ⬆️" if direction == "CALL" else "🔴 PUT ⬇️"
        bot.edit_message_text(
            f"🚀 **{mode_tag} — Trade Active**\n"
            f"• **Pair:** {PAIR_EMOJI.get(pair, pair)}\n"
            f"• **Direction:** {dir_badge} ({last_snap['mom_badge']})\n"
            f"• **Expiry:** `{time_lbl}`\n"
            f"• **Stake:** `{format_money(amount, target_cid)}`\n"
            f"• **Order ID:** `{trade_id}`\n"
            f"⏳ *Waiting for expiry result...*",
            target_cid,
            mid,
            parse_mode="Markdown",
        )

        payout_rate = get_payout(pair)
        status, pnl = qt_wait_scalp_result(trade_id, duration, amount, payout_rate, is_digital, cid=target_cid)
        key = qt_stats_key(target_cid)

        if status == "WIN":
            qt_record_stat(target_cid, "WIN", pnl)
            QT_LAST_OUTCOME[key] = {"status": "WIN", "stake": amount, "duration": duration}
            QT_RECOVERY.pop(key, None)
            res_line = f"🏆 **Result:** `WIN` (`+{format_money(pnl, target_cid)}`)"
        else:
            qt_record_stat(target_cid, "LOSS", amount)
            QT_LAST_OUTCOME[key] = {"status": "LOSS", "stake": amount, "duration": duration}
            res_line = f"📉 **Result:** `LOSS` (`-{format_money(amount, target_cid)}`)"

        bot.edit_message_text(
            f"📊 **OTC Quick Trade Result**\n"
            f"• **Mode:** `{mode_tag}` (`{get_user_mode(target_cid)}`)\n"
            f"• **Pair:** {PAIR_EMOJI.get(pair, pair)}\n"
            f"• **Direction:** {dir_badge}\n"
            f"• **Expiry:** `{time_lbl}`\n"
            f"• **Stake:** `{format_money(amount, target_cid)}`\n"
            f"• **Order ID:** `{trade_id}`\n"
            f"• {res_line}\n"
            f"• {qt_format_stats_bar(target_cid)}",
            target_cid,
            mid,
            parse_mode="Markdown",
            reply_markup=qt_new_opportunity_markup(),
        )
        QT_STATE.pop(target_cid, None)

    threading.Thread(target=_worker, daemon=True).start()


def qt_custom_amount_step(m):
    if not is_allowed(m.from_user.id):
        return
    cid = int(m.chat.id)
    raw = (m.text or "").strip().replace(",", "").replace("₦", "").replace("$", "")
    try:
        amt = float(raw)
        if amt <= 0:
            raise ValueError
    except ValueError:
        retry = bot.send_message(
            cid,
            f"⚠️ Enter a valid positive amount in **{get_user_currency(cid)}** (e.g. `{int(qt_get_presets(cid)[0])}`):",
            parse_mode="Markdown",
        )
        bot.register_next_step_handler(retry, qt_custom_amount_step)
        return
    msg = bot.send_message(cid, "🔍 Initializing Quick Trade...")
    qt_run_analyzing_and_execute(cid, msg.message_id, amt, is_recovery=False)


# =========================================================
# OTC-ONLY MARATHON AUTO-TRADING MODULE (PURE BB+RSI+ADX ENGINE)
# =========================================================
from concurrent.futures import ThreadPoolExecutor, as_completed

MARATHON_MARTINGALE_OPTIONS = (0, 1, 2, 3)
MARATHON_COOLDOWN_SEC = 300  # 5-minute cooldown after 2 consecutive losses
_MARATHON_CANDLE_CACHE = {}
_MARATHON_CACHE_TTL_SEC = 2.0


def _marathon_format_expiry(expiry_sec: int) -> str:
    sec = int(expiry_sec or 60)
    if sec < 60:
        return f"{sec}s"
    mins = sec // 60
    rem = sec % 60
    return f"{mins}m {rem}s" if rem else f"{mins}m"


def _marathon_parse_expiry(raw: str) -> int:
    text = (raw or "").strip().lower().replace(" ", "")
    if not text:
        raise ValueError("empty")

    if text.endswith("sec"):
        sec = int(round(float(text[:-3])))
    elif text.endswith("s"):
        sec = int(round(float(text[:-1])))
    elif text.endswith("min"):
        sec = int(round(float(text[:-3]) * 60))
    elif text.endswith("m"):
        sec = int(round(float(text[:-1]) * 60))
    else:
        sec = int(round(float(text)))

    if sec < 15 or sec > 3600:
        raise ValueError("out_of_range")
    return sec


def _marathon_round_stake(amount: float, cid: int = None) -> float:
    val = max(0.0, float(amount))
    return round(val, 0) if is_real_mode(cid) else round(val, 2)


def _marathon_default_stake(bal: float, base_pct: float, cid: int = None) -> float:
    raw = float(bal) * float(base_pct)
    if raw <= 0:
        return REAL_NGN_BASE if is_real_mode(cid) else PRACTICE_USD_BASE
    if is_real_mode(cid):
        return max(float(REAL_NGN_BASE), round(raw, 0))
    return max(float(PRACTICE_USD_BASE), round(raw, 2))


def _marathon_default_target(bal: float, base_stake: float, cid: int = None) -> float:
    """Default session profit target: ~15% of balance or 3.5x base stake."""
    raw = max(float(bal) * 0.15, float(base_stake) * 3.5)
    return _marathon_round_stake(raw, cid=cid)


def _marathon_default_stop_loss(bal: float, base_stake: float, cid: int = None) -> float:
    """Default hard session stop-loss: ~20% of balance or 4x base stake."""
    raw = max(float(bal) * 0.20, float(base_stake) * 4.0)
    return _marathon_round_stake(raw, cid=cid)


def _marathon_build_progress_bar(current_val: float, target_val: float, width: int = 10) -> tuple[str, int]:
    if target_val <= 0:
        return "░" * width, 0
    ratio = max(0.0, min(float(current_val) / float(target_val), 1.0))
    filled = round(ratio * width)
    bar = "█" * filled + "░" * (width - filled)
    return bar, int(round(ratio * 100))


def build_marathon_config(
    bal: float,
    preset_key: str = "balanced",
    custom_stake=None,
    expiry_sec: int = 60,
    max_martingale: int = 0,
    target_profit=None,
    stop_loss=None,
    cid: int = None,
) -> dict:
    preset = MARATHON_RISK_PRESETS.get(preset_key, MARATHON_RISK_PRESETS["balanced"])

    if custom_stake is not None:
        base_stake = _marathon_round_stake(custom_stake, cid=cid)
        preset_label = f"✏️ Custom ({format_money(base_stake, cid)})"
    else:
        base_stake = _marathon_default_stake(bal, preset["base_pct"], cid=cid)
        preset_label = preset["label"]

    mg_steps = int(max_martingale)
    if mg_steps not in MARATHON_MARTINGALE_OPTIONS:
        mg_steps = max(0, min(3, mg_steps))

    mult = float(preset.get("martingale_mult") or 2.15)
    full_mg_stake = base_stake * (mult ** mg_steps)

    if target_profit is not None and float(target_profit) > 0:
        goal = _marathon_round_stake(target_profit, cid=cid)
    else:
        goal = _marathon_default_target(bal, base_stake, cid=cid)

    if stop_loss is not None and float(stop_loss) > 0:
        sl_limit = _marathon_round_stake(stop_loss, cid=cid)
    else:
        sl_limit = _marathon_default_stop_loss(bal, base_stake, cid=cid)

    floor_bal = max(float(bal), full_mg_stake * 2.0)
    max_cap = _marathon_round_stake(max(full_mg_stake, floor_bal * 0.25), cid=cid)

    return {
        "preset_key": preset_key,
        "preset_label": preset_label,
        "base_stake": base_stake,
        "max_stake_cap": max_cap,
        "min_payout": 0.80,
        "checkpoint_wins": 3,
        "reinvest_ratio": 0.50,
        "max_martingale": mg_steps,
        "martingale_mult": mult,
        "target_profit": goal,
        "stop_loss": sl_limit,
        "expiry_sec": int(expiry_sec or 60),
        "asset_cooldown_sec": 20,
    }


def _marathon_rsi_list(closes: list, period: int = 7) -> float:
    if len(closes) < period + 1:
        return 50.0
    gains = []
    losses = []
    for i in range(-period, 0):
        diff = float(closes[i]) - float(closes[i - 1])
        gains.append(max(0.0, diff))
        losses.append(max(0.0, -diff))
    avg_gain = sum(gains) / period
    avg_loss = sum(losses) / period
    if avg_loss == 0:
        return 100.0 if avg_gain > 0 else 50.0
    rs = avg_gain / avg_loss
    return 100.0 - (100.0 / (1.0 + rs))


def _marathon_bollinger(closes: list, period: int = 20, mult: float = 2.0):
    if len(closes) < period:
        return None, None, None
    window = [float(x) for x in closes[-period:]]
    mid = sum(window) / period
    variance = sum((x - mid) ** 2 for x in window) / period
    std = variance ** 0.5
    return mid + (mult * std), mid, mid - (mult * std)


def _marathon_adx(highs: list, lows: list, closes: list, period: int = 14) -> float:
    if len(closes) < period + 2:
        return 20.0
    plus_dm, minus_dm, tr_list = [], [], []
    for i in range(1, len(closes)):
        up_move = float(highs[i]) - float(highs[i - 1])
        down_move = float(lows[i - 1]) - float(lows[i])
        plus_dm.append(up_move if (up_move > down_move and up_move > 0) else 0.0)
        minus_dm.append(down_move if (down_move > up_move and down_move > 0) else 0.0)
        tr = max(
            float(highs[i]) - float(lows[i]),
            abs(float(highs[i]) - float(closes[i - 1])),
            abs(float(lows[i]) - float(closes[i - 1])),
        )
        tr_list.append(tr)

    tr_sum = sum(tr_list[-period:])
    if tr_sum <= 0:
        return 20.0
    plus_di = 100.0 * (sum(plus_dm[-period:]) / tr_sum)
    minus_di = 100.0 * (sum(minus_dm[-period:]) / tr_sum)
    di_sum = plus_di + minus_di
    if di_sum <= 0:
        return 20.0
    return 100.0 * abs(plus_di - minus_di) / di_sum


def _marathon_get_cached_candles(client, pair: str, candle_sec: int, count: int = 40):
    now = time.time()
    cache_key = (pair, int(candle_sec), int(count))
    cached = _MARATHON_CANDLE_CACHE.get(cache_key)
    if cached and (now - cached[0]) < _MARATHON_CACHE_TTL_SEC:
        return cached[1]

    try:
        with IQ_LOCK:
            logging.disable(logging.CRITICAL)
            candles = client.get_candles(pair, candle_sec, count, time.time())
    except Exception:
        candles = None

    if candles:
        _MARATHON_CANDLE_CACHE[cache_key] = (now, candles)
    return candles


def _marathon_get_otc_pool(chat_id: int) -> list:
    client = get_active_client(chat_id)
    pairs = []
    if client:
        try:
            with IQ_LOCK:
                all_open = client.get_all_open_time() or {}
            for bucket in ("turbo", "binary", "digital"):
                for asset, info in (all_open.get(bucket) or {}).items():
                    if (
                        isinstance(asset, str)
                        and asset.upper().endswith("-OTC")
                        and "XAU" not in asset.upper()
                        and info.get("open")
                        and asset not in pairs
                    ):
                        pairs.append(asset)
        except Exception:
            pass
    return pairs if pairs else list(MARATHON_DEFAULT_OTC_PAIRS)


def _marathon_scan_otc_pair(chat_id: int, pair: str, expiry_sec: int, min_payout: float = 0.80) -> dict:
    """
    Pure OTC Reversal Scanner (No Unfiltered Fallback):
    - Uses brief 2s candle caching to keep parallel sweeps fast.
    - Evaluates completed candles with Bollinger Bands (20, 2.0), RSI(7), wick rejection, and ADX(14) guard.
    """
    client = get_active_client(chat_id)
    if not client:
        return {"pair": pair, "signal": None, "score": 0, "rsi": 50.0, "payout": 0.0, "tag": ""}

    payout = float(get_payout(pair) or 0.0)
    if payout < float(min_payout):
        return {"pair": pair, "signal": None, "score": 0, "rsi": 50.0, "payout": payout, "tag": ""}

    exp_sec = int(expiry_sec or 60)
    candle_sec = 30 if exp_sec <= 30 else 60
    candles = _marathon_get_cached_candles(client, pair, candle_sec, count=40)

    if not candles or len(candles) < 30:
        return {"pair": pair, "signal": None, "score": 0, "rsi": 50.0, "payout": payout, "tag": ""}

    ordered = sorted(candles, key=lambda x: x["from"])
    closed = ordered[:-1]

    closes = [float(c["close"]) for c in closed]
    opens = [float(c["open"]) for c in closed]
    highs = [float(c["max"]) for c in closed]
    lows = [float(c["min"]) for c in closed]

    c_open, c_close, c_high, c_low = opens[-1], closes[-1], highs[-1], lows[-1]
    c_range = max(c_high - c_low, 1e-9)

    upper_bb, mid_bb, lower_bb = _marathon_bollinger(closes, period=20, mult=2.0)
    if upper_bb is None:
        return {"pair": pair, "signal": None, "score": 0, "rsi": 50.0, "payout": payout, "tag": ""}

    rsi7 = _marathon_rsi_list(closes, period=7)
    adx14 = _marathon_adx(highs, lows, closes, period=14)

    if adx14 >= 35.0:
        return {"pair": pair, "signal": None, "score": 0, "rsi": round(rsi7, 1), "payout": payout, "tag": ""}

    lower_wick_ratio = (min(c_open, c_close) - c_low) / c_range
    upper_wick_ratio = (c_high - max(c_open, c_close)) / c_range

    signal = None
    score = 0
    tag = ""

    if (
        c_low <= lower_bb
        and c_close > c_low
        and lower_wick_ratio >= 0.22
        and rsi7 <= 30.0
        and c_close <= mid_bb
    ):
        signal = "CALL"
        wick_bonus = min(14.0, lower_wick_ratio * 25.0)
        rsi_bonus = min(14.0, (30.0 - rsi7) * 1.3)
        score = int(min(99, round(70 + wick_bonus + rsi_bonus)))
        tag = "BB+RSI CALL"

    elif (
        c_high >= upper_bb
        and c_close < c_high
        and upper_wick_ratio >= 0.22
        and rsi7 >= 70.0
        and c_close >= mid_bb
    ):
        signal = "PUT"
        wick_bonus = min(14.0, upper_wick_ratio * 25.0)
        rsi_bonus = min(14.0, (rsi7 - 70.0) * 1.3)
        score = int(min(99, round(70 + wick_bonus + rsi_bonus)))
        tag = "BB+RSI PUT"

    return {
        "pair": pair,
        "signal": signal,
        "score": score,
        "rsi": round(rsi7, 1),
        "payout": payout,
        "tag": tag,
    }


def _marathon_scan_all_candidates(chat_id: int, candidates: list, expiry_sec: int, min_payout: float) -> list:
    """Scans eligible OTC pairs concurrently across up to 8 workers."""
    if not candidates:
        return []

    hits = []
    workers = min(8, len(candidates))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {
            pool.submit(_marathon_scan_otc_pair, chat_id, pair, expiry_sec, min_payout): (pair, payout)
            for pair, payout in candidates
        }
        for fut in as_completed(futures):
            pair, payout = futures[fut]
            try:
                res = fut.result()
                if res and res.get("signal") in ("CALL", "PUT"):
                    res["payout"] = payout
                    hits.append(res)
            except Exception:
                continue

    hits.sort(key=lambda x: (x["score"], x["payout"]), reverse=True)
    return hits


def _marathon_execute_trade(chat_id: int, pair: str, direction: str, stake: float, expiry_sec: int):
    target_cid = int(chat_id)
    client = get_active_client(target_cid)
    if not client:
        return False, None, False, "Client disconnected"

    bal_mode = get_user_mode(target_cid)
    action = direction.lower()
    exp_sec = int(expiry_sec or 60)

    try:
        with IQ_LOCK:
            logging.disable(logging.CRITICAL)
            client.change_balance(bal_mode)
            if exp_sec == 30 and hasattr(client, "buy_digital_spot"):
                order_id = client.buy_digital_spot(pair, float(stake), action, 1)
                if order_id and str(order_id).lower() != "error":
                    return True, order_id, True, "OK"

            exp_min = max(1, int(round(exp_sec / 60.0)))
            ok, order_id = client.buy(float(stake), pair, action, exp_min)
            if ok and order_id:
                return True, order_id, False, "OK"

            if hasattr(client, "buy_digital_spot"):
                order_id = client.buy_digital_spot(pair, float(stake), action, exp_min)
                if order_id and str(order_id).lower() != "error":
                    return True, order_id, True, "OK"

        return False, None, False, str(order_id or "Order rejected")
    except Exception as e:
        return False, None, False, str(e)


def _marathon_wait_result(chat_id: int, order_id, expiry_sec: int, stake: float, payout_rate: float, is_digital: bool, max_wait_sec: int = 300):
    target_cid = int(chat_id)
    if not order_id:
        return "LOSS", -abs(float(stake))

    deadline = time.time() + max(max_wait_sec, int(expiry_sec) + 120)
    time.sleep(max(3, int(expiry_sec) - 2))

    while time.time() < deadline:
        client = get_active_client(target_cid)
        if not client:
            time.sleep(1)
            continue
        try:
            with IQ_LOCK:
                logging.disable(logging.CRITICAL)
                if is_digital and hasattr(client, "check_win_digital_v2"):
                    done, pnl = client.check_win_digital_v2(order_id)
                    if done:
                        pnl_val = float(pnl or 0.0)
                        if pnl_val > 0:
                            return "WIN", round(pnl_val, 2)
                        if pnl_val == 0:
                            return "WIN", 0.0
                        return "LOSS", -abs(float(stake))
                else:
                    res = client.check_win_v4(order_id) if hasattr(client, "check_win_v4") else client.check_win_v3(order_id)
                    status, pnl = _parse_win_response(res, stake, payout_rate)
                    if status in ("WIN", "LOSS"):
                        return status, pnl
        except Exception:
            pass
        time.sleep(0.5)

    return "LOSS", -abs(float(stake))


def _marathon_ensure_log():
    if not os.path.exists(MARATHON_LOG_FILE):
        with open(MARATHON_LOG_FILE, mode="w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                "timestamp_utc", "chat_id", "mode", "currency", "pair",
                "direction", "expiry_sec", "stake", "pnl", "balance_after", "note"
            ])


def _marathon_append_log(chat_id: int, pair: str, direction: str, expiry_sec: int, stake: float, pnl: float, bal_after: float, note: str):
    try:
        _marathon_ensure_log()
        with open(MARATHON_LOG_FILE, mode="a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                datetime.now(timezone.utc).isoformat(),
                int(chat_id),
                get_user_mode(int(chat_id)),
                get_user_currency(int(chat_id)),
                pair,
                direction,
                int(expiry_sec),
                round(float(stake), 2),
                round(float(pnl), 2),
                round(float(bal_after), 2),
                note,
            ])
    except Exception:
        pass


class OTCMarathonSession:
    def __init__(self, chat_id: int, status_msg_id: int, config: dict):
        self.chat_id = int(chat_id)
        self.status_msg_id = int(status_msg_id)
        self.cfg = dict(config)
        self.stop_requested = False
        self._lock = threading.Lock()
        self._last_edit_ts = 0.0
        self._last_rendered_text = ""

        bal = float(get_real_balance(cid=self.chat_id) or 0.0)
        if bal <= 0:
            bal = max(self.cfg["base_stake"] * 10.0, 100.0)

        self.start_balance = bal
        self.target_profit = float(
            self.cfg.get("target_profit") or _marathon_default_target(bal, self.cfg["base_stake"], cid=self.chat_id)
        )
        self.stop_loss = float(
            self.cfg.get("stop_loss") or _marathon_default_stop_loss(bal, self.cfg["base_stake"], cid=self.chat_id)
        )
        self.current_stake = _marathon_round_stake(
            min(self.cfg["base_stake"], self.cfg["max_stake_cap"]), cid=self.chat_id
        )
        self.in_compounding_streak = False
        self.recovery_pool = 0.0
        self.sprint_wins = 0
        self.martingale_step = 0
        self.consecutive_losses = 0
        self.total_wins = 0
        self.total_losses = 0
        self.total_ties = 0
        self.scan_sweeps = 0
        self.pair_last_traded = {}
        self.last_note = f"⚡ Pure BB(20,2.0)+RSI(7)+ADX Guard armed ({_marathon_format_expiry(self.cfg['expiry_sec'])})..."
        _marathon_ensure_log()

    def _otc_candidates(self):
        now = time.time()
        cd = self.cfg["asset_cooldown_sec"]
        min_p = self.cfg["min_payout"]
        pool = [p for p in _marathon_get_otc_pool(self.chat_id) if qt_is_otc(p)]

        eligible = []
        for pair in pool:
            if now - self.pair_last_traded.get(pair, 0.0) < cd:
                continue
            if is_pair_blocked(pair):
                continue
            payout = float(get_payout(pair) or 0.85)
            if payout >= min_p:
                eligible.append((pair, payout))

        if not eligible:
            eligible = [
                (p, float(get_payout(p) or 0.85))
                for p in pool
                if now - self.pair_last_traded.get(p, 0.0) >= cd and not is_pair_blocked(p)
            ]
        return eligible

    def _update_card(self, running: bool = True, force: bool = False):
        """Edits the live Marathon card with target progress, stop-loss floor, and session stats."""
        now = time.time()
        if not force and (now - self._last_edit_ts) < 0.8:
            return

        mode = get_user_mode(self.chat_id)
        curr_bal = float(get_real_balance(cid=self.chat_id) or self.start_balance)
        net_pl = curr_bal - self.start_balance
        sign = "+" if net_pl >= 0 else "-"
        net_txt = f"{sign}{format_user_money(self.chat_id, abs(net_pl))}"
        target_txt = format_user_money(self.chat_id, self.target_profit)
        sl_txt = format_user_money(self.chat_id, self.stop_loss)
        exp_txt = _marathon_format_expiry(self.cfg["expiry_sec"])
        bar, pct = _marathon_build_progress_bar(net_pl, self.target_profit, width=10)

        total_decided = self.total_wins + self.total_losses
        win_rate = int(round((self.total_wins / total_decided) * 100)) if total_decided > 0 else 100
        header_state = "🔥 SWIFT LIVE" if running else "🏁 SESSION COMPLETE"
        stake_mode = (
            "Compounding"
            if self.in_compounding_streak
            else (f"MG {self.martingale_step}/{self.cfg['max_martingale']}" if self.martingale_step > 0 else "Base")
        )

        text = (
            f"⚡ **OTC MARATHON • {header_state}** (`{mode}`)\n"
            f"🎯 **Goal:** `[{bar}] {pct}%` • `{net_txt}` / `+{target_txt}`\n"
            f"├ 💰 **Balance:** `{format_user_money(self.chat_id, curr_bal)}` *(SL: -{sl_txt})*\n"
            f"├ 🚀 **Next Fire:** `{format_user_money(self.chat_id, self.current_stake)}` (`{stake_mode}` • `{exp_txt}`)\n"
            f"├ 🔥 **Streak:** `{self.sprint_wins}/{self.cfg['checkpoint_wins']}` • `MG Max {self.cfg['max_martingale']}`\n"
            f"└ 📊 **Record:** `{self.total_wins}W - {self.total_losses}L` (`{win_rate}%` WR)\n\n"
            f"**{self.last_note}**"
        )

        if text == self._last_rendered_text and running:
            return

        markup = None
        if running:
            markup = types.InlineKeyboardMarkup()
            markup.add(types.InlineKeyboardButton("🛑 Stop Marathon", callback_data="marathon_stop"))

        try:
            bot.edit_message_text(
                chat_id=self.chat_id,
                message_id=self.status_msg_id,
                text=text,
                parse_mode="Markdown",
                reply_markup=markup,
            )
            self._last_rendered_text = text
            self._last_edit_ts = time.time()
        except Exception as e:
            if "message is not modified" in str(e).lower():
                self._last_rendered_text = text

    def _send_session_summary(self, stop_reason: str):
        """Sends a clean final session summary message when Marathon ends."""
        mode = get_user_mode(self.chat_id)
        end_bal = float(get_real_balance(cid=self.chat_id) or self.start_balance)
        net_pl = end_bal - self.start_balance
        sign = "+" if net_pl >= 0 else "-"
        net_txt = f"{sign}{format_user_money(self.chat_id, abs(net_pl))}"
        outcome_emoji = "🟢" if net_pl > 0 else ("🔴" if net_pl < 0 else "⚪")

        total_decided = self.total_wins + self.total_losses
        total_trades = total_decided + self.total_ties
        win_rate = f"{round((self.total_wins / total_decided) * 100, 1)}%" if total_decided > 0 else "0.0%"
        exp_txt = _marathon_format_expiry(self.cfg["expiry_sec"])

        summary_text = (
            f"🏁 **OTC MARATHON • FINAL SUMMARY** (`{mode}`)\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📌 **Status:** {stop_reason}\n"
            f"⏱ **Expiry:** `{exp_txt}` • **MG Max:** `{self.cfg['max_martingale']}`\n"
            f"📊 **Total Trades:** `{total_trades}` (`{self.total_wins}W - {self.total_losses}L - {self.total_ties}T`)\n"
            f"🎯 **Win Rate:** `{win_rate}`\n"
            f"💼 **Start Balance:** `{format_user_money(self.chat_id, self.start_balance)}`\n"
            f"💰 **Final Balance:** `{format_user_money(self.chat_id, end_bal)}`\n"
            f"{outcome_emoji} **Net P&L:** `{net_txt}`"
        )

        kb = types.InlineKeyboardMarkup()
        kb.row(
            types.InlineKeyboardButton("🔁 New Marathon", callback_data="marathon_preview"),
            types.InlineKeyboardButton("🏠 Main Menu", callback_data="qt_home"),
        )

        try:
            bot.send_message(
                chat_id=self.chat_id,
                text=summary_text,
                parse_mode="Markdown",
                reply_markup=kb,
            )
        except Exception:
            pass

    def run(self):
        session_completed = False
        stop_reason = "🛑 Stopped manually by user"
        exp_sec = int(self.cfg.get("expiry_sec", 60))
        exp_txt = _marathon_format_expiry(exp_sec)

        try:
            while not self.stop_requested:
                check_and_reset_new_day()

                if self.chat_id == int(OWNER_ID) and not can_trade_today():
                    stop_reason = "🛑 Daily trade limit reached"
                    self.last_note = f"{stop_reason} — locking in session!"
                    session_completed = True
                    break

                if not get_active_client(self.chat_id):
                    self.last_note = "🔌 Reconnecting to IQ Option feed..."
                    self._update_card(running=True)
                    time.sleep(2)
                    continue

                curr_bal = float(get_real_balance(cid=self.chat_id) or self.start_balance)
                net_pl = curr_bal - self.start_balance

                if self.target_profit > 0 and net_pl >= self.target_profit:
                    stop_reason = f"🎯 Profit Target hit (+{format_user_money(self.chat_id, net_pl)})"
                    self.last_note = f"{stop_reason}! Session locked."
                    session_completed = True
                    break

                if self.stop_loss > 0 and net_pl <= -abs(self.stop_loss):
                    stop_reason = f"🛑 Stop-Loss limit hit (-{format_user_money(self.chat_id, abs(net_pl))})"
                    self.last_note = f"{stop_reason}. Capital protected."
                    session_completed = True
                    break

                if curr_bal < self.current_stake:
                    stop_reason = "⚠️ Balance below next stake"
                    self.last_note = f"{stop_reason} — stopping safely."
                    session_completed = True
                    break

                if self.consecutive_losses >= 2:
                    self.last_note = "🧊 5m Reset Cooldown active — cooling charts before next strike..."
                    self._update_card(running=True, force=True)
                    for _ in range(MARATHON_COOLDOWN_SEC):
                        if self.stop_requested:
                            break
                        time.sleep(1)
                    self.consecutive_losses = 0
                    self.martingale_step = 0
                    self.recovery_pool = 0.0
                    self.in_compounding_streak = False
                    self.current_stake = _marathon_round_stake(
                        min(self.cfg["base_stake"], self.cfg["max_stake_cap"]), cid=self.chat_id
                    )
                    if self.stop_requested:
                        break

                candidates = self._otc_candidates()
                if not candidates:
                    self.last_note = "⏳ Waiting for >=80% OTC pairs off cooldown..."
                    self._update_card(running=True)
                    time.sleep(0.8)
                    continue

                self.scan_sweeps += 1
                hits = _marathon_scan_all_candidates(
                    self.chat_id,
                    candidates,
                    exp_sec,
                    self.cfg.get("min_payout", 0.80),
                )

                if not hits:
                    self.last_note = f"⚡ Scanning {len(candidates)} OTC pairs for BB+RSI reversals (Sweep #{self.scan_sweeps})..."
                    self._update_card(running=True)
                    time.sleep(0.15)
                    continue

                best = hits[0]
                pair = best["pair"]
                confirmed_dir = best["signal"]
                payout_rate = float(best.get("payout") or 0.85)
                tag = best.get("tag") or "BB+RSI"
                arrow = "🟢 CALL" if confirmed_dir == "CALL" else "🔴 PUT"

                with self._lock:
                    live_bal = float(get_real_balance(cid=self.chat_id) or curr_bal)
                    live_net = live_bal - self.start_balance
                    if self.stop_loss > 0 and live_net <= -abs(self.stop_loss):
                        stop_reason = f"🛑 Stop-Loss limit hit (-{format_user_money(self.chat_id, abs(live_net))})"
                        self.last_note = f"{stop_reason}. Session stopped."
                        session_completed = True
                        break

                    remaining_risk_room = max(0.0, self.stop_loss + live_net) if self.stop_loss > 0 else live_bal
                    stake_ceiling = min(self.cfg["max_stake_cap"], max(0.0, live_bal * 0.8))
                    if self.stop_loss > 0 and remaining_risk_room >= self.cfg["base_stake"]:
                        stake_ceiling = min(stake_ceiling, remaining_risk_room)

                    stake = _marathon_round_stake(min(self.current_stake, stake_ceiling), cid=self.chat_id)
                    if stake <= 0 or live_bal < stake:
                        stop_reason = "⚠️ Stake exceeds remaining Stop-Loss buffer or balance"
                        self.last_note = f"{stop_reason}."
                        session_completed = True
                        break

                    self.last_note = (
                        f"🚀 FIRING {arrow} on {pair} ({int(payout_rate * 100)}%) • "
                        f"{tag} [{best['score']}/99]"
                    )
                    self._update_card(running=True, force=True)

                    ok, order_id, is_digital, msg = _marathon_execute_trade(
                        self.chat_id, pair, confirmed_dir, stake, exp_sec
                    )
                    if not ok or not order_id:
                        self.pair_last_traded[pair] = time.time() - (self.cfg["asset_cooldown_sec"] - 8)
                        self.last_note = f"⚠️ {pair} skipped ({msg}) — next pair..."
                        continue

                    if self.chat_id == int(OWNER_ID):
                        STATS["daily_trades"] += 1

                    self.pair_last_traded[pair] = time.time()
                    self.last_note = (
                        f"⚡ IN MARKET: {pair} {arrow} • "
                        f"{format_user_money(self.chat_id, stake)} ({exp_txt})"
                    )
                    self._update_card(running=True, force=True)

                    status, pnl = _marathon_wait_result(
                        self.chat_id,
                        order_id,
                        exp_sec,
                        stake,
                        payout_rate,
                        is_digital,
                        max_wait_sec=max(240, exp_sec + 180),
                    )
                    new_bal = float(get_real_balance(cid=self.chat_id) or live_bal)
                    rsi_val = float(best.get("rsi", 50.0))

                    if status == "WIN" and pnl > 0:
                        record_brain(pair, True, float(best.get("score", 75)), rsi_val, 25.0)
                        if self.chat_id == int(OWNER_ID):
                            STATS["wins"] += 1
                        self.total_wins += 1
                        self.consecutive_losses = 0

                        if self.martingale_step > 0:
                            self.martingale_step = 0
                            self.recovery_pool = 0.0
                            self.sprint_wins = 0
                            self.in_compounding_streak = False
                            self.current_stake = _marathon_round_stake(
                                min(self.cfg["base_stake"], self.cfg["max_stake_cap"]), cid=self.chat_id
                            )
                            note = f"✅ MG Recovered (+{format_user_money(self.chat_id, pnl)}) on {pair}! Reset to base."
                        else:
                            self.sprint_wins += 1
                            if self.sprint_wins >= self.cfg["checkpoint_wins"]:
                                self.sprint_wins = 0
                                self.in_compounding_streak = False
                                self.current_stake = _marathon_round_stake(
                                    min(self.cfg["base_stake"], self.cfg["max_stake_cap"]), cid=self.chat_id
                                )
                                note = f"🏆 3-WIN CHECKPOINT BANKED (+{format_user_money(self.chat_id, pnl)})! Profits locked."
                            else:
                                self.in_compounding_streak = True
                                comp = self.cfg["base_stake"] + (float(pnl) * self.cfg["reinvest_ratio"])
                                self.current_stake = _marathon_round_stake(
                                    min(comp, self.cfg["max_stake_cap"]), cid=self.chat_id
                                )
                                note = f"🔥 WIN +{format_user_money(self.chat_id, pnl)} on {pair}! Banking 50%, pressing 50%."

                    elif status == "WIN" and pnl == 0:
                        self.total_ties += 1
                        note = f"⚖️ TIE on {pair} — keeping {format_user_money(self.chat_id, self.current_stake)}."

                    else:
                        record_brain(pair, False, float(best.get("score", 75)), rsi_val, 25.0)
                        if self.chat_id == int(OWNER_ID):
                            STATS["loss"] += 1
                        self.total_losses += 1
                        self.consecutive_losses += 1
                        self.sprint_wins = 0

                        if self.in_compounding_streak:
                            self.in_compounding_streak = False
                            self.martingale_step = 0
                            self.recovery_pool = 0.0
                            self.current_stake = _marathon_round_stake(
                                min(self.cfg["base_stake"], self.cfg["max_stake_cap"]), cid=self.chat_id
                            )
                            note = (
                                f"🛡 Streak ended on {pair} — cushion absorbed loss. "
                                f"Back to base {format_user_money(self.chat_id, self.current_stake)}."
                            )
                        elif self.martingale_step < self.cfg["max_martingale"]:
                            self.martingale_step += 1
                            self.recovery_pool += float(stake)
                            payout_recover = (self.recovery_pool + (self.cfg["base_stake"] * 0.25)) / max(payout_rate, 0.75)
                            mult_recover = self.current_stake * float(self.cfg.get("martingale_mult") or 2.15)
                            nxt = max(payout_recover, mult_recover)
                            self.current_stake = _marathon_round_stake(
                                min(nxt, self.cfg["max_stake_cap"]), cid=self.chat_id
                            )
                            note = (
                                f"💥 LOSS on {pair} • MG {self.martingale_step}/{self.cfg['max_martingale']} "
                                f"-> Next: {format_user_money(self.chat_id, self.current_stake)}"
                            )
                        else:
                            self.martingale_step = 0
                            self.recovery_pool = 0.0
                            self.current_stake = _marathon_round_stake(
                                min(self.cfg["base_stake"], self.cfg["max_stake_cap"]), cid=self.chat_id
                            )
                            note = (
                                f"🔄 MG {self.cfg['max_martingale']} cap hit on {pair} — "
                                f"resetting to base {format_user_money(self.chat_id, self.current_stake)}."
                            )

                    self.last_note = note
                    _marathon_append_log(
                        self.chat_id, pair, confirmed_dir, exp_sec,
                        stake, pnl, new_bal, note
                    )

                    post_net = new_bal - self.start_balance
                    if self.target_profit > 0 and post_net >= self.target_profit:
                        stop_reason = f"🎯 Profit Target hit (+{format_user_money(self.chat_id, post_net)})"
                        self.last_note = f"{stop_reason}! Session locked."
                        session_completed = True
                        self.stop_requested = True
                    elif self.stop_loss > 0 and post_net <= -abs(self.stop_loss):
                        stop_reason = f"🛑 Stop-Loss limit hit (-{format_user_money(self.chat_id, abs(post_net))})"
                        self.last_note = f"{stop_reason}. Session halted."
                        session_completed = True
                        self.stop_requested = True

                self._update_card(running=True, force=True)

            if self.stop_requested and not session_completed:
                stop_reason = "🛑 Stopped manually by user"
                self.last_note = f"{stop_reason}."
        finally:
            self._update_card(running=False, force=True)
            self._send_session_summary(stop_reason)
            ACTIVE_MARATHONS.pop(self.chat_id, None)


def render_marathon_preview(chat_id: int, message_id: int):
    target_cid = int(chat_id)
    if target_cid in ACTIVE_MARATHONS:
        bot.send_message(
            target_cid,
            "🏃‍♂️ An OTC Marathon session is already active. Use **🛑 Stop Marathon** on its card.",
            parse_mode="Markdown",
        )
        return

    bal = float(get_real_balance(cid=target_cid) or 0.0)
    effective_bal = bal if bal > 0 else (100000.0 if is_real_mode(target_cid) else 1000.0)
    cfg = PENDING_MARATHON_CONFIGS.get(target_cid) or build_marathon_config(
        effective_bal, "balanced", expiry_sec=60, max_martingale=0, cid=target_cid
    )
    PENDING_MARATHON_CONFIGS[target_cid] = cfg

    exp_sec = int(cfg.get("expiry_sec", 60))
    exp_txt = _marathon_format_expiry(exp_sec)
    mg_steps = int(cfg.get("max_martingale", 0))
    target_val = float(
        cfg.get("target_profit") or _marathon_default_target(effective_bal, cfg["base_stake"], cid=target_cid)
    )
    sl_val = float(
        cfg.get("stop_loss") or _marathon_default_stop_loss(effective_bal, cfg["base_stake"], cid=target_cid)
    )
    mode = get_user_mode(target_cid)
    cur = get_user_currency(target_cid)

    text = (
        "⚡ **OTC MARATHON • PURE BB+RSI PREVIEW**\n"
        "━━━━━━━━━━━━━━━━━━\n"
        f"💼 **Account:** `{mode} ({cur})`\n"
        f"💰 **Balance:** `{format_user_money(target_cid, effective_bal)}`\n"
        "🛡 **Engine:** `BB(20, 2.0) + RSI(7) + Wick + ADX Guard`\n"
        f"🎚 **Preset:** {cfg['preset_label']}\n"
        f"⏱ **Expiry:** `{exp_txt}`\n"
        f"💵 **Base Stake:** `{format_user_money(target_cid, cfg['base_stake'])}` "
        f"*(Cap: `{format_user_money(target_cid, cfg['max_stake_cap'])}`)*\n"
        f"🎯 **Profit Target:** `+{format_user_money(target_cid, target_val)}` *(Auto-Stop)*\n"
        f"🛑 **Stop-Loss:** `-{format_user_money(target_cid, sl_val)}` *(Auto-Stop)*\n"
        f"⚖️ **Money Guard:** `Decoupled MG {mg_steps} Steps` • `20s` Rotation"
    )

    kb = types.InlineKeyboardMarkup()
    kb.row(
        types.InlineKeyboardButton("🛡 1% Safe", callback_data="marathon_preset:conservative"),
        types.InlineKeyboardButton("⚖️ 2% Bal", callback_data="marathon_preset:balanced"),
        types.InlineKeyboardButton("🔥 3% Agg", callback_data="marathon_preset:aggressive"),
    )
    mg_buttons = [
        types.InlineKeyboardButton(
            f"{'✅ ' if step == mg_steps else '🛡 '}MG {step}",
            callback_data=f"marathon_mg:{step}",
        )
        for step in MARATHON_MARTINGALE_OPTIONS
    ]
    kb.row(*mg_buttons)
    exp_buttons = [
        types.InlineKeyboardButton(
            f"{'✅ ' if sec == exp_sec else '⏱ '}{lbl}",
            callback_data=f"marathon_exp:{sec}",
        )
        for sec, lbl in MARATHON_EXPIRY_OPTIONS
    ]
    kb.row(*exp_buttons[:3])
    kb.row(*exp_buttons[3:])
    kb.row(
        types.InlineKeyboardButton("✏️ Custom Stake", callback_data="marathon_custom_stake"),
        types.InlineKeyboardButton("⏱ Custom Expiry", callback_data="marathon_custom_expiry"),
    )
    kb.row(
        types.InlineKeyboardButton("🎯 Set Target", callback_data="marathon_set_target"),
        types.InlineKeyboardButton("🛑 Set Stop-Loss", callback_data="marathon_set_sl"),
    )
    kb.row(
        types.InlineKeyboardButton("🚀 Launch Marathon", callback_data="marathon_launch"),
        types.InlineKeyboardButton("🏠 Main Menu", callback_data="qt_home"),
    )

    try:
        bot.edit_message_text(chat_id=target_cid, message_id=message_id, text=text, parse_mode="Markdown", reply_markup=kb)
    except Exception:
        bot.send_message(chat_id=target_cid, text=text, parse_mode="Markdown", reply_markup=kb)


def _marathon_custom_stake_step(message, preview_msg_id: int):
    if not is_allowed(message.from_user.id):
        return
    cid = int(message.chat.id)
    raw = (message.text or "").replace("₦", "").replace("$", "").replace(",", "").strip()
    try:
        amt = float(raw)
        if amt <= 0:
            raise ValueError
    except ValueError:
        bot.send_message(cid, "⚠️ Invalid amount. Tap **✏️ Custom Stake** again and enter a positive number.", parse_mode="Markdown")
        return

    bal = float(get_real_balance(cid=cid) or 0.0)
    eff_bal = bal if bal > 0 else (100000.0 if is_real_mode(cid) else 1000.0)
    if amt > eff_bal * 0.25:
        bot.send_message(
            cid,
            f"⚠️ Stake `{format_user_money(cid, amt)}` exceeds 25% of `{format_user_money(cid, eff_bal)}` balance.",
            parse_mode="Markdown",
        )
        return

    prev = PENDING_MARATHON_CONFIGS.get(cid) or build_marathon_config(eff_bal, "balanced", expiry_sec=60, cid=cid)
    cfg = build_marathon_config(
        eff_bal,
        preset_key=prev.get("preset_key", "balanced"),
        custom_stake=amt,
        expiry_sec=prev.get("expiry_sec", 60),
        max_martingale=prev.get("max_martingale", 0),
        target_profit=prev.get("target_profit"),
        stop_loss=prev.get("stop_loss"),
        cid=cid,
    )
    PENDING_MARATHON_CONFIGS[cid] = cfg
    render_marathon_preview(cid, preview_msg_id)


def _marathon_custom_target_step(message, preview_msg_id: int):
    if not is_allowed(message.from_user.id):
        return
    cid = int(message.chat.id)
    raw = (message.text or "").replace("₦", "").replace("$", "").replace(",", "").strip()
    try:
        target_amt = float(raw)
        if target_amt <= 0:
            raise ValueError
    except ValueError:
        bot.send_message(cid, "⚠️ Invalid target. Tap **🎯 Set Target** again and enter a positive profit goal.", parse_mode="Markdown")
        return

    bal = float(get_real_balance(cid=cid) or 0.0)
    eff_bal = bal if bal > 0 else (100000.0 if is_real_mode(cid) else 1000.0)
    prev = PENDING_MARATHON_CONFIGS.get(cid) or build_marathon_config(eff_bal, "balanced", expiry_sec=60, cid=cid)
    custom_st = prev.get("base_stake") if str(prev.get("preset_label", "")).startswith("✏️") else None

    cfg = build_marathon_config(
        eff_bal,
        preset_key=prev.get("preset_key", "balanced"),
        custom_stake=custom_st,
        expiry_sec=prev.get("expiry_sec", 60),
        max_martingale=prev.get("max_martingale", 0),
        target_profit=target_amt,
        stop_loss=prev.get("stop_loss"),
        cid=cid,
    )
    PENDING_MARATHON_CONFIGS[cid] = cfg
    render_marathon_preview(cid, preview_msg_id)


def _marathon_custom_sl_step(message, preview_msg_id: int):
    if not is_allowed(message.from_user.id):
        return
    cid = int(message.chat.id)
    raw = (message.text or "").replace("₦", "").replace("$", "").replace(",", "").strip()
    try:
        sl_amt = float(raw)
        if sl_amt <= 0:
            raise ValueError
    except ValueError:
        bot.send_message(cid, "⚠️ Invalid Stop-Loss. Tap **🛑 Set Stop-Loss** again and enter a positive loss limit.", parse_mode="Markdown")
        return

    bal = float(get_real_balance(cid=cid) or 0.0)
    eff_bal = bal if bal > 0 else (100000.0 if is_real_mode(cid) else 1000.0)
    prev = PENDING_MARATHON_CONFIGS.get(cid) or build_marathon_config(eff_bal, "balanced", expiry_sec=60, cid=cid)
    custom_st = prev.get("base_stake") if str(prev.get("preset_label", "")).startswith("✏️") else None

    cfg = build_marathon_config(
        eff_bal,
        preset_key=prev.get("preset_key", "balanced"),
        custom_stake=custom_st,
        expiry_sec=prev.get("expiry_sec", 60),
        max_martingale=prev.get("max_martingale", 0),
        target_profit=prev.get("target_profit"),
        stop_loss=sl_amt,
        cid=cid,
    )
    PENDING_MARATHON_CONFIGS[cid] = cfg
    render_marathon_preview(cid, preview_msg_id)


def _marathon_custom_expiry_step(message, preview_msg_id: int):
    if not is_allowed(message.from_user.id):
        return
    cid = int(message.chat.id)
    try:
        exp_sec = _marathon_parse_expiry(message.text)
    except ValueError:
        bot.send_message(
            cid,
            "⚠️ Invalid duration. Tap **⏱ Custom Expiry** again and enter `15s`–`60m` (e.g. `45s`, `90s`, `4m`, `15m`).",
            parse_mode="Markdown",
        )
        return

    bal = float(get_real_balance(cid=cid) or 0.0)
    eff_bal = bal if bal > 0 else (100000.0 if is_real_mode(cid) else 1000.0)
    prev = PENDING_MARATHON_CONFIGS.get(cid) or build_marathon_config(eff_bal, "balanced", expiry_sec=exp_sec, cid=cid)
    cfg = build_marathon_config(
        eff_bal,
        preset_key=prev.get("preset_key", "balanced"),
        custom_stake=prev.get("base_stake") if str(prev.get("preset_label", "")).startswith("✏️") else None,
        expiry_sec=exp_sec,
        max_martingale=prev.get("max_martingale", 0),
        target_profit=prev.get("target_profit"),
        stop_loss=prev.get("stop_loss"),
        cid=cid,
    )
    PENDING_MARATHON_CONFIGS[cid] = cfg
    render_marathon_preview(cid, preview_msg_id)


def handle_marathon_callback(call) -> bool:
    data = call.data or ""
    if not (
        data in (
            "marathon_preview",
            "marathon_custom_stake",
            "marathon_custom_expiry",
            "marathon_set_target",
            "marathon_set_sl",
            "marathon_launch",
            "marathon_stop",
        )
        or data.startswith("marathon_preset:")
        or data.startswith("marathon_mg:")
        or data.startswith("marathon_exp:")
    ):
        return False

    cid = int(call.message.chat.id)
    mid = call.message.message_id

    if data == "marathon_preview":
        if cid in ACTIVE_MARATHONS:
            bot.answer_callback_query(call.id, "Marathon already running!", show_alert=True)
            return True
        if cid == int(OWNER_ID) and (is_signal_active() or SESSION_STATE["in_pullback"]):
            bot.answer_callback_query(call.id, "Finish active trade/pullback first!", show_alert=True)
            return True
        bot.answer_callback_query(call.id, "Loading OTC Marathon...")
        render_marathon_preview(cid, mid)
        return True

    if data.startswith("marathon_preset:"):
        preset_key = data.split(":", 1)[1]
        bal = float(get_real_balance(cid=cid) or 0.0)
        eff_bal = bal if bal > 0 else (100000.0 if is_real_mode(cid) else 1000.0)
        prev = PENDING_MARATHON_CONFIGS.get(cid) or {}
        cfg = build_marathon_config(
            eff_bal,
            preset_key=preset_key,
            expiry_sec=prev.get("expiry_sec", 60),
            max_martingale=prev.get("max_martingale", 0),
            target_profit=prev.get("target_profit"),
            stop_loss=prev.get("stop_loss"),
            cid=cid,
        )
        PENDING_MARATHON_CONFIGS[cid] = cfg
        bot.answer_callback_query(call.id, f"Selected {cfg['preset_label']}")
        render_marathon_preview(cid, mid)
        return True

    if data.startswith("marathon_mg:"):
        mg_steps = int(data.split(":", 1)[1])
        bal = float(get_real_balance(cid=cid) or 0.0)
        eff_bal = bal if bal > 0 else (100000.0 if is_real_mode(cid) else 1000.0)
        prev = PENDING_MARATHON_CONFIGS.get(cid) or build_marathon_config(eff_bal, "balanced", cid=cid)
        cfg = build_marathon_config(
            eff_bal,
            preset_key=prev.get("preset_key", "balanced"),
            custom_stake=prev.get("base_stake") if str(prev.get("preset_label", "")).startswith("✏️") else None,
            expiry_sec=prev.get("expiry_sec", 60),
            max_martingale=mg_steps,
            target_profit=prev.get("target_profit"),
            stop_loss=prev.get("stop_loss"),
            cid=cid,
        )
        PENDING_MARATHON_CONFIGS[cid] = cfg
        bot.answer_callback_query(call.id, f"Martingale set to {mg_steps} steps")
        render_marathon_preview(cid, mid)
        return True

    if data.startswith("marathon_exp:"):
        exp_sec = int(data.split(":", 1)[1])
        bal = float(get_real_balance(cid=cid) or 0.0)
        eff_bal = bal if bal > 0 else (100000.0 if is_real_mode(cid) else 1000.0)
        prev = PENDING_MARATHON_CONFIGS.get(cid) or build_marathon_config(eff_bal, "balanced", expiry_sec=exp_sec, cid=cid)
        cfg = build_marathon_config(
            eff_bal,
            preset_key=prev.get("preset_key", "balanced"),
            custom_stake=prev.get("base_stake") if str(prev.get("preset_label", "")).startswith("✏️") else None,
            expiry_sec=exp_sec,
            max_martingale=prev.get("max_martingale", 0),
            target_profit=prev.get("target_profit"),
            stop_loss=prev.get("stop_loss"),
            cid=cid,
        )
        PENDING_MARATHON_CONFIGS[cid] = cfg
        bot.answer_callback_query(call.id, f"Target expiry: {_marathon_format_expiry(exp_sec)}")
        render_marathon_preview(cid, mid)
        return True

    if data == "marathon_custom_stake":
        bot.answer_callback_query(call.id)
        cur = get_user_currency(cid)
        prompt = bot.send_message(
            cid,
            f"💵 Enter custom **Base Stake** in **{cur}** (e.g. `2000` or `5`):",
            parse_mode="Markdown",
        )
        bot.register_next_step_handler(prompt, lambda msg: _marathon_custom_stake_step(msg, mid))
        return True

    if data == "marathon_set_target":
        bot.answer_callback_query(call.id)
        cur = get_user_currency(cid)
        prompt = bot.send_message(
            cid,
            f"🎯 Enter session **Profit Target** in **{cur}** (auto-stops once reached, e.g. `15000` or `25`):",
            parse_mode="Markdown",
        )
        bot.register_next_step_handler(prompt, lambda msg: _marathon_custom_target_step(msg, mid))
        return True

    if data == "marathon_set_sl":
        bot.answer_callback_query(call.id)
        cur = get_user_currency(cid)
        prompt = bot.send_message(
            cid,
            f"🛑 Enter session **Stop-Loss** limit in **{cur}** (auto-stops if net loss reaches this amount, e.g. `10000` or `20`):",
            parse_mode="Markdown",
        )
        bot.register_next_step_handler(prompt, lambda msg: _marathon_custom_sl_step(msg, mid))
        return True

    if data == "marathon_custom_expiry":
        bot.answer_callback_query(call.id)
        prompt = bot.send_message(
            cid,
            "⏱ Enter custom **Expiry** (`15s`–`60m`, e.g. `45s`, `90s`, `4m`, `15m`):",
            parse_mode="Markdown",
        )
        bot.register_next_step_handler(prompt, lambda msg: _marathon_custom_expiry_step(msg, mid))
        return True

    if data == "marathon_launch":
        if cid in ACTIVE_MARATHONS:
            bot.answer_callback_query(call.id, "Marathon is already running!", show_alert=True)
            return True
        bot.answer_callback_query(call.id, "Launching Pure BB+RSI OTC Marathon!")
        bal = float(get_real_balance(cid=cid) or 0.0)
        eff_bal = bal if bal > 0 else (100000.0 if is_real_mode(cid) else 1000.0)
        cfg = PENDING_MARATHON_CONFIGS.get(cid) or build_marathon_config(eff_bal, "balanced", cid=cid)
        session = OTCMarathonSession(cid, mid, cfg)
        ACTIVE_MARATHONS[cid] = session
        session._update_card(running=True, force=True)
        threading.Thread(target=session.run, daemon=True).start()
        return True

    if data == "marathon_stop":
        session = ACTIVE_MARATHONS.get(cid)
        if session:
            session.stop_requested = True
            bot.answer_callback_query(call.id, "Stopping OTC Marathon...")
        else:
            bot.answer_callback_query(call.id, "No active marathon found.")
        return True

    return False


# =========================================================
# MULTI-ACCOUNT LOGIN, LOGOUT & SWITCHER COMMANDS
# =========================================================
@bot.message_handler(commands=["connect", "login", "addaccount"])
def cmd_login(m):
    if not is_allowed(m.from_user.id):
        return
    msg = bot.send_message(
        m.chat.id,
        "🔐 **Connect Your IQ Option Account**\n"
        "Enter **your IQ Option email** (or `/cancel` to abort):",
        parse_mode="Markdown",
    )
    bot.register_next_step_handler(msg, _login_email_step)


def _login_email_step(m):
    if not is_allowed(m.from_user.id):
        return
    cid = int(m.chat.id)
    txt = (m.text or "").strip()
    if not txt or txt.lower() == "/cancel":
        bot.send_message(cid, "❌ Login cancelled.")
        return

    msg = bot.send_message(
        cid,
        f"🔑 Enter the **IQ Option password** for `{txt}`:\n"
        f"_(Your password message will be deleted immediately after)_",
        parse_mode="Markdown",
    )
    bot.register_next_step_handler(msg, _login_password_step, txt)


def _login_password_step(m, email: str):
    if not is_allowed(m.from_user.id):
        return
    cid = int(m.chat.id)
    password = (m.text or "").strip()

    try:
        bot.delete_message(cid, m.message_id)
    except Exception:
        pass

    if not password or password.lower() == "/cancel":
        bot.send_message(cid, "❌ Login cancelled.")
        return

    status_msg = bot.send_message(cid, f"⏳ Connecting `{email}` to IQ Option...", parse_mode="Markdown")

    def _connect_worker():
        target_mode = get_user_mode(cid)
        with IQ_LOCK:
            logging.disable(logging.CRITICAL)
            ok, client, reason = _connect_iq_client(email, password, target_mode)

        if ok and client:
            save_user_account(cid, email, password, client, target_mode)
            try:
                bal = float(client.get_balance() or 0.0)
                curr = client.get_currency() or get_user_currency(cid)
            except Exception:
                bal = get_real_balance(cid=cid)
                curr = get_user_currency(cid)

            total_acc = len(user_accounts.get(cid, {}).get("accounts", {}))
            mk = types.InlineKeyboardMarkup(row_width=2)
            mk.add(
                types.InlineKeyboardButton("🧪 Practice", callback_data="acc_mode|PRACTICE"),
                types.InlineKeyboardButton("💵 Real", callback_data="acc_mode|REAL"),
                types.InlineKeyboardButton("🔄 Switch Accounts", callback_data="acc_menu"),
                types.InlineKeyboardButton("➕ Add Another", callback_data="acc_add"),
            )
            try:
                bot.edit_message_text(
                    f"✅ **Logged In & Active!**\n"
                    f"• **Account:** `{email}`\n"
                    f"• **Mode:** `{target_mode}`\n"
                    f"• **Balance:** `{curr} {bal:,.2f}`\n"
                    f"• **Saved Accounts:** `{total_acc}`",
                    cid,
                    status_msg.message_id,
                    parse_mode="Markdown",
                    reply_markup=mk,
                )
            except Exception:
                bot.send_message(
                    cid,
                    f"✅ **Logged In & Active!**\n• **Account:** `{email}`\n• **Mode:** `{target_mode}`",
                    parse_mode="Markdown",
                    reply_markup=mk,
                )
        else:
            try:
                bot.edit_message_text(
                    f"❌ **Login Failed for `{email}`**\nReason: `{reason}`\nSend `/connect` or `/login` to try again.",
                    cid,
                    status_msg.message_id,
                    parse_mode="Markdown",
                )
            except Exception:
                bot.send_message(cid, f"❌ Login failed for `{email}`: `{reason}`", parse_mode="Markdown")

    threading.Thread(target=_connect_worker, daemon=True).start()


@bot.message_handler(commands=["logout"])
def cmd_logout(m):
    global iq, IQ_CONNECTED
    if not is_allowed(m.from_user.id):
        return
    cid = int(m.chat.id)
    if cid in ACTIVE_MARATHONS:
        bot.send_message(cid, "⚠️ Stop active OTC Marathon before logging out.", parse_mode="Markdown")
        return

    with IQ_LOCK:
        entry = ACTIVE_CLIENTS.pop(cid, None)
        if entry and entry.get("client"):
            _close_iq_client_safely(entry["client"])
        ud = user_accounts.get(cid)
        if ud and isinstance(ud.get("accounts"), dict):
            for acc in ud["accounts"].values():
                if acc.get("api"):
                    _close_iq_client_safely(acc["api"])
            ud["active"] = None
        if is_owner(cid):
            if iq:
                _close_iq_client_safely(iq)
            iq = None
            IQ_CONNECTED = False

    db = _load_accounts_db()
    if str(cid) in db:
        db[str(cid)]["active_email"] = ""
        _save_accounts_db(db)

    bot.send_message(cid, "🚪 Logged out of IQ Option. Use `/connect` or `/start` to connect again.", parse_mode="Markdown")


def render_accounts_menu(cid: int, mid: int = None):
    target_cid = int(cid)
    ud = user_accounts.get(target_cid)
    if not ud or not ud.get("accounts"):
        txt = (
            "🔐 **No IQ Option Account Connected**\n\n"
            "Log in with **your own** IQ Option email and password to trade, run OTC Marathon, or use Copy Trade.\n"
            "You can also send `/connect` or `/login` anytime."
        )
        mk = types.InlineKeyboardMarkup(row_width=1)
        mk.add(
            types.InlineKeyboardButton("🔐 Login IQ Option", callback_data="acc_add"),
            types.InlineKeyboardButton("🏠 Main Menu", callback_data="qt_home"),
        )
        if mid:
            try:
                bot.edit_message_text(txt, target_cid, mid, parse_mode="Markdown", reply_markup=mk)
                return
            except Exception:
                pass
        bot.send_message(target_cid, txt, parse_mode="Markdown", reply_markup=mk)
        return

    active_email = ud.get("active")
    if active_email not in ud["accounts"]:
        active_email = next(iter(ud["accounts"]))
        ud["active"] = active_email

    acc = ud["accounts"][active_email]
    mode = acc.get("mode", get_user_mode(target_cid))
    client = get_active_client(target_cid)
    try:
        bal = float(client.get_balance() or 0.0) if client else 0.0
        curr = client.get_currency() if client else get_user_currency(target_cid)
    except Exception:
        bal = 0.0
        curr = get_user_currency(target_cid)

    mk = types.InlineKeyboardMarkup(row_width=1)
    for idx, em in enumerate(ud["accounts"].keys()):
        prefix = "✅ " if em == active_email else "🔄 "
        mk.add(types.InlineKeyboardButton(f"{prefix}{em}", callback_data=f"acc_sw|{idx}"))

    mk.row(
        types.InlineKeyboardButton("🧪 Practice", callback_data="acc_mode|PRACTICE"),
        types.InlineKeyboardButton("💵 Real", callback_data="acc_mode|REAL"),
    )
    mk.row(
        types.InlineKeyboardButton("➕ Login Another", callback_data="acc_add"),
        types.InlineKeyboardButton("🚪 Remove Active", callback_data="acc_rm"),
    )

    txt = (
        f"👤 **Active Account:** `{active_email}`\n"
        f"• **Mode:** `{mode}`\n"
        f"• **Balance:** `{curr} {bal:,.2f}`\n"
        f"• **Martingale:** `{get_martingale_sequence_str()}`\n\n"
        f"Tap an account or mode below to switch:"
    )
    if mid:
        try:
            bot.edit_message_text(txt, target_cid, mid, parse_mode="Markdown", reply_markup=mk)
            return
        except Exception:
            pass
    bot.send_message(target_cid, txt, parse_mode="Markdown", reply_markup=mk)


@bot.message_handler(commands=["accounts"])
def cmd_accounts(m):
    if not is_allowed(m.from_user.id):
        return
    render_accounts_menu(m.chat.id)


# =========================================================
# USER ACCESS MANAGEMENT COMMANDS (/users, /adduser, /removeuser)
# =========================================================
def render_user_manager(chat_id: int, message_id: int = None):
    if not is_owner(chat_id):
        bot.send_message(chat_id, "⛔ Owner only.")
        return

    sorted_users = sorted(ALLOWED_USERS)
    lines = []
    kb = types.InlineKeyboardMarkup()

    for uid in sorted_users:
        if uid == int(OWNER_ID):
            lines.append(f"• `{uid}` 👑 *(Owner)*")
        else:
            lines.append(f"• `{uid}` ✅ *(Authorized)*")
            kb.add(types.InlineKeyboardButton(f"🗑 Remove {uid}", callback_data=f"usr_del:{uid}"))

    kb.row(
        types.InlineKeyboardButton("➕ Add User ID", callback_data="usr_add_prompt"),
        types.InlineKeyboardButton("🔄 Refresh", callback_data="usr_manage"),
    )
    kb.row(types.InlineKeyboardButton("🏠 Main Menu", callback_data="qt_home"))

    text = (
        "👥 **BOT USER ACCESS CONTROL**\n"
        "━━━━━━━━━━━━━━━━━━\n"
        f"**Authorized Users (`{len(sorted_users)}`):**\n"
        + "\n".join(lines)
    )

    if message_id:
        try:
            bot.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, parse_mode="Markdown", reply_markup=kb)
            return
        except Exception:
            pass
    bot.send_message(chat_id, text, parse_mode="Markdown", reply_markup=kb)


def _handle_add_user_input(message, panel_msg_id: int = None):
    if not is_owner(message.from_user.id):
        return
    cid = message.chat.id
    raw = (message.text or "").strip()

    target_uid = None
    if getattr(message, "forward_from", None):
        target_uid = int(message.forward_from.id)
    else:
        try:
            target_uid = int(raw)
        except ValueError:
            target_uid = None

    if not target_uid or target_uid <= 0:
        bot.send_message(cid, "⚠️ Send a valid numeric Telegram User ID or forward a message from that user.")
        return

    if add_allowed_user(target_uid):
        bot.send_message(cid, f"✅ User `{target_uid}` has been **added**.", parse_mode="Markdown")
    else:
        bot.send_message(cid, f"ℹ️ User `{target_uid}` is already authorized.", parse_mode="Markdown")
    render_user_manager(cid, panel_msg_id)


@bot.message_handler(commands=["users"])
def cmd_users(m):
    if not is_owner(m.from_user.id):
        return
    render_user_manager(m.chat.id)


@bot.message_handler(commands=["adduser"])
def cmd_adduser(m):
    if not is_owner(m.from_user.id):
        return
    parts = (m.text or "").split()
    if len(parts) < 2 or not parts[1].isdigit():
        bot.send_message(m.chat.id, "Usage: `/adduser 123456789`", parse_mode="Markdown")
        return
    uid = int(parts[1])
    if add_allowed_user(uid):
        bot.send_message(m.chat.id, f"✅ Added user `{uid}`.", parse_mode="Markdown")
    else:
        bot.send_message(m.chat.id, f"ℹ️ User `{uid}` is already authorized.", parse_mode="Markdown")


@bot.message_handler(commands=["removeuser"])
def cmd_removeuser(m):
    if not is_owner(m.from_user.id):
        return
    parts = (m.text or "").split()
    if len(parts) < 2 or not parts[1].isdigit():
        bot.send_message(m.chat.id, "Usage: `/removeuser 123456789`", parse_mode="Markdown")
        return
    uid = int(parts[1])
    if uid == int(OWNER_ID):
        bot.send_message(m.chat.id, "⛔ Cannot remove owner.")
        return
    if remove_allowed_user(uid):
        bot.send_message(m.chat.id, f"🗑 Removed user `{uid}`.", parse_mode="Markdown")
    else:
        bot.send_message(m.chat.id, f"⚠️ User `{uid}` not found.", parse_mode="Markdown")


# =========================================================
# MAIN MENU & BOT COMMANDS
# =========================================================
def main_menu_keyboard(cid: int = OWNER_ID):
    sync_currency_config()
    target_cid = int(cid)
    mk = types.InlineKeyboardMarkup(row_width=2)
    auto_lbl = "🤖 Auto-Trade: ON" if AUTO_TRADE_ENABLED else "🤖 Auto-Trade: OFF"
    bal_lbl = f"💼 Account: {get_user_mode(target_cid)} ({get_user_currency(target_cid)})"
    otc_lbl = "⚡ OTC: ON" if ENABLE_OTC else "⚡ OTC: OFF"
    copy_lbl = "📡 Copy Trade: ON" if is_copy_trading_enabled(target_cid) else "📡 Copy Trade: OFF"
    mk.add(
        types.InlineKeyboardButton("⚡ Quick Trade (OTC)", callback_data="qt_start"),
        types.InlineKeyboardButton("🏃‍♂️ OTC Marathon", callback_data="marathon_preview"),
    )
    mk.add(
        types.InlineKeyboardButton(copy_lbl, callback_data="copy_trade_menu"),
        types.InlineKeyboardButton(bal_lbl, callback_data="toggle_bal"),
    )
    mk.add(
        types.InlineKeyboardButton(auto_lbl, callback_data="toggle_auto"),
        types.InlineKeyboardButton(otc_lbl, callback_data="toggle_otc"),
    )
    mk.add(
        types.InlineKeyboardButton("⚡ Scan OTC Pairs", callback_data="scan_all_otc"),
        types.InlineKeyboardButton("📈 Trade Real", callback_data="trade_real"),
    )
    mk.add(
        types.InlineKeyboardButton("📊 Scan All Real", callback_data="scan_all_real"),
        types.InlineKeyboardButton("📉 Stats", callback_data="stats"),
    )
    mk.add(
        types.InlineKeyboardButton("🧠 AI Brain", callback_data="brain_btn"),
        types.InlineKeyboardButton("👤 Accounts", callback_data="acc_menu"),
    )
    if not get_active_email(target_cid):
        mk.add(types.InlineKeyboardButton("🔐 Login IQ Option", callback_data="acc_add"))
    mk.add(types.InlineKeyboardButton("⚙️ Settings", callback_data="settings"))
    if is_owner(target_cid):
        mk.add(types.InlineKeyboardButton("👥 Users", callback_data="usr_manage"))
    return mk


@bot.message_handler(commands=["start", "menu"])
def cmd_start(m):
    if not is_allowed(m.from_user.id):
        return
    cid = int(m.chat.id)
    login_hint = "" if get_active_email(cid) else "\n🔐 _No IQ account linked yet — tap **Login IQ Option** or send `/connect` to log in._"
    bot.send_message(
        cid,
        f"🔥 **TRAILBLAZER V18 CONTROL PANEL**\n📍 `{get_mode_text(cid)}`{login_hint}",
        parse_mode="Markdown",
        reply_markup=main_menu_keyboard(cid)
    )


@bot.message_handler(commands=["practice"])
def cmd_practice(m):
    if not is_allowed(m.from_user.id):
        return
    ok, bal = set_account_balance_mode("PRACTICE", cid=m.chat.id)
    bot.send_message(
        m.chat.id,
        f"🎮 **PRACTICE MODE SELECTED (USD)**\nIQ Sync: {'✅' if ok else '⚠️'} | Balance: `{format_money(bal, m.chat.id)}`\n💵 Martingale: `{get_martingale_sequence_str()}`",
        parse_mode="Markdown"
    )


@bot.message_handler(commands=["real"])
def cmd_real(m):
    if not is_allowed(m.from_user.id):
        return
    ok, bal = set_account_balance_mode("REAL", cid=m.chat.id)
    bot.send_message(
        m.chat.id,
        f"💰 **REAL MODE SELECTED (NGN)**\nIQ Sync: {'✅' if ok else '⚠️'} | Balance: `{format_money(bal, m.chat.id)}`\n💵 Martingale: `{get_martingale_sequence_str()}`",
        parse_mode="Markdown"
    )


@bot.message_handler(commands=["autotrade"])
def cmd_autotrade(m):
    global AUTO_TRADE_ENABLED
    if not is_allowed(m.from_user.id):
        return
    sync_currency_config()
    AUTO_TRADE_ENABLED = True
    bot.send_message(
        m.chat.id,
        f"🤖 **AUTO-TRADE ENABLED**\nAccount: **{OTC_MARTI['bal']} ({OTC_MARTI['currency']})**\nMartingale: `{get_martingale_sequence_str()}`\nTrades & Martingale pullback entries will execute automatically on IQ Option.",
        parse_mode="Markdown"
    )


@bot.message_handler(commands=["manual"])
def cmd_manual(m):
    global AUTO_TRADE_ENABLED
    if not is_allowed(m.from_user.id):
        return
    AUTO_TRADE_ENABLED = False
    bot.send_message(
        m.chat.id,
        "✋ **MANUAL SIGNAL MODE ENABLED**\nBot will send signals without auto-placing IQ Option orders.",
        parse_mode="Markdown"
    )


@bot.message_handler(commands=["status"])
def cmd_status(m):
    if not is_allowed(m.from_user.id):
        return
    cid = int(m.chat.id)
    sync_currency_config()
    total = STATS["wins"] + STATS["loss"]
    wr = (STATS["wins"] / total * 100.0) if total else 0.0
    rest_rem = int(get_rest_remaining())
    rest_line = f"\n⏳ Post-Session Rest Remaining: `{rest_rem}s`" if rest_rem > 0 else ""
    bot.send_message(
        cid,
        f"📊 **STATUS**\n📍 `{get_mode_text(cid)}`\n🏅 Wins: {STATS['wins']} | ❌ Loss: {STATS['loss']} ({wr:.1f}%)\n"
        f"🔢 Daily Trades: {STATS['daily_trades']}/{MAX_DAILY_TRADES}\n"
        f"💵 Current Stake: `{format_money(get_current_stake())}` (`{get_martingale_sequence_str()}`)\n"
        f"📉 Martingale Streak: {OTC_MARTI['loss_streak']}/4{rest_line}",
        parse_mode="Markdown"
    )


@bot.message_handler(commands=["brain"])
def cmd_brain(m):
    if not is_allowed(m.from_user.id):
        return
    txt = "🧠 **AI BRAIN V18**\n\n"
    for pair, s in PAIR_BRAIN.items():
        tot = s.get("wins", 0) + s.get("loss", 0)
        if tot > 0:
            wr = s["wins"] / tot * 100.0
            txt += f"• {pair}: W{s['wins']} / L{s['loss']} ({wr:.0f}%)\n"
    if txt == "🧠 **AI BRAIN V18**\n\n":
        txt += "No recorded trades yet."
    bot.send_message(m.chat.id, txt, parse_mode="Markdown")


@bot.message_handler(commands=["welcome"])
def cmd_welcome(m):
    if not is_allowed(m.from_user.id):
        return
    send_photo_to_channel_sync(WELCOME_PHOTO, WELCOME_TEXT)
    bot.reply_to(m, "✅ Welcome message posted to channel.")


@bot.message_handler(commands=["intro"])
def cmd_intro(m):
    if not is_allowed(m.from_user.id):
        return
    send_photo_to_channel_sync(INTRO_PHOTO, INTRO_TEXT)
    bot.reply_to(m, "✅ Intro guide posted to channel.")


@bot.message_handler(commands=["ready"])
def cmd_ready(m):
    if not is_allowed(m.from_user.id):
        return
    send_photo_to_channel_sync(READY_PHOTO, get_ready_text())
    bot.reply_to(m, "✅ Ready checklist posted to channel.")


@bot.callback_query_handler(func=lambda call: True)
def on_callback(c):
    global AUTO_TRADE_ENABLED, ENABLE_OTC, iq, IQ_CONNECTED
    if not is_allowed(c.from_user.id):
        return
    cid = int(c.message.chat.id)
    data = c.data or ""

    if handle_marathon_callback(c):
        return

    if handle_copy_trade_callback(c):
        return

    if data in ("usr_manage", "usr_add_prompt") or data.startswith("usr_del:"):
        if not is_owner(c.from_user.id):
            bot.answer_callback_query(c.id, "⛔ Owner only", show_alert=True)
            return
        if data == "usr_manage":
            bot.answer_callback_query(c.id)
            render_user_manager(cid, c.message.message_id)
            return
        if data == "usr_add_prompt":
            bot.answer_callback_query(c.id)
            prompt = bot.send_message(
                cid,
                "➕ Send the **Telegram User ID** to add (e.g. `123456789`) or forward a message from that user:",
                parse_mode="Markdown",
            )
            bot.register_next_step_handler(prompt, lambda m: _handle_add_user_input(m, c.message.message_id))
            return
        if data.startswith("usr_del:"):
            uid = int(data.split(":", 1)[1])
            if remove_allowed_user(uid):
                bot.answer_callback_query(c.id, f"Removed {uid}")
            else:
                bot.answer_callback_query(c.id, "Cannot remove user", show_alert=True)
            render_user_manager(cid, c.message.message_id)
            return

    if data == "acc_menu":
        bot.answer_callback_query(c.id)
        render_accounts_menu(cid, c.message.message_id)
        return

    if data == "acc_add":
        bot.answer_callback_query(c.id)
        cmd_login(c.message)
        return

    if data.startswith("acc_sw|"):
        idx = int(data.split("|", 1)[1])
        ud = user_accounts.get(cid)
        emails = list(ud.get("accounts", {}).keys()) if ud else []
        if 0 <= idx < len(emails):
            target_email = emails[idx]
            ud["active"] = target_email
            acc = ud["accounts"][target_email]
            mode = acc.get("mode", get_user_mode(cid))
            ACTIVE_CLIENTS[cid] = {
                "client": acc.get("api"),
                "email": target_email,
                "mode": mode,
            }
            db = _load_accounts_db()
            if str(cid) in db:
                db[str(cid)]["active_email"] = target_email
                _save_accounts_db(db)
            client = get_active_client(cid)
            if client:
                try:
                    client.change_balance(mode)
                    bal = float(client.get_balance() or 0.0)
                    if cid == int(OWNER_ID):
                        STATS["real_balance"] = bal
                        STATS["balance"] = bal
                except Exception:
                    pass
            bot.answer_callback_query(c.id, f"Switched to {target_email}")
        render_accounts_menu(cid, c.message.message_id)
        return

    if data.startswith("acc_mode|"):
        mode = data.split("|", 1)[1]
        ok, bal = set_account_balance_mode(mode, cid=cid)
        bot.answer_callback_query(c.id, f"{mode}: {format_money(bal, cid)}")
        render_accounts_menu(cid, c.message.message_id)
        return

    if data == "acc_rm":
        ud = user_accounts.get(cid)
        if ud and ud.get("active") in ud.get("accounts", {}):
            removed = ud["active"]
            old_api = ud["accounts"][removed].get("api")
            _close_iq_client_safely(old_api)
            del ud["accounts"][removed]
            rem = list(ud["accounts"].keys())
            ud["active"] = rem[0] if rem else None
            db = _load_accounts_db()
            if str(cid) in db:
                db[str(cid)]["accounts"].pop(removed, None)
                db[str(cid)]["active_email"] = ud["active"] or ""
                _save_accounts_db(db)
            if rem and rem[0] in ud["accounts"]:
                next_acc = ud["accounts"][rem[0]]
                ACTIVE_CLIENTS[cid] = {
                    "client": next_acc.get("api"),
                    "email": rem[0],
                    "mode": next_acc.get("mode", get_user_mode(cid)),
                }
                if cid == int(OWNER_ID):
                    iq = next_acc.get("api")
                    IQ_CONNECTED = bool(iq)
            else:
                ACTIVE_CLIENTS.pop(cid, None)
                if cid == int(OWNER_ID):
                    iq = None
                    IQ_CONNECTED = False
            bot.answer_callback_query(c.id, f"Removed {removed}")
        render_accounts_menu(cid, c.message.message_id)
        return

    if data in ("qt_start", "qt_rescan_norm", "qt_rescan_rec"):
        bot.answer_callback_query(c.id, "📡 Scanning OTC feed...")
        qt_open_scanner_screen(
            cid,
            c.message.message_id,
            force_normal=(data == "qt_rescan_norm"),
            force_recovery=(data == "qt_rescan_rec"),
        )
        return

    if data == "qt_reset_stats":
        QT_SESSION_STATS[qt_stats_key(cid)] = {"wins": 0, "losses": 0, "net": 0.0}
        bot.answer_callback_query(c.id, "Session stats reset")
        qt_open_scanner_screen(cid, c.message.message_id)
        return

    if data == "qt_home":
        QT_STATE.pop(cid, None)
        bot.answer_callback_query(c.id, "Main Menu")
        login_hint = "" if get_active_email(cid) else "\n🔐 _No IQ account linked yet — tap **Login IQ Option** or send `/connect` to log in._"
        bot.edit_message_text(
            f"🔥 **TRAILBLAZER V18 CONTROL PANEL**\n📍 `{get_mode_text(cid)}`{login_hint}",
            cid,
            c.message.message_id,
            parse_mode="Markdown",
            reply_markup=main_menu_keyboard(cid),
        )
        return

    if data.startswith("qt_pair:"):
        pair = data.split(":", 1)[1].strip().upper()
        if not qt_is_otc(pair):
            bot.answer_callback_query(c.id, "OTC pairs only")
            return
        QT_STATE[cid] = {"pair": pair, "is_recovery": False}
        bot.answer_callback_query(c.id)
        mk = types.InlineKeyboardMarkup(row_width=2)
        mk.add(
            types.InlineKeyboardButton("⚡ 30 Sec Scalp", callback_data="qt_time:30"),
            types.InlineKeyboardButton("🕒 1 Min Scalp", callback_data="qt_time:60"),
        )
        mk.add(
            types.InlineKeyboardButton("⬅️ Back to Scanner", callback_data="qt_rescan_norm"),
            types.InlineKeyboardButton("🏠 Main Menu", callback_data="qt_home"),
        )
        bot.edit_message_text(
            f"⚡ **OTC Pair:** {PAIR_EMOJI.get(pair, pair)}\n"
            f"{qt_format_stats_bar(cid)}\n\n"
            f"⏱ **Pick your scalping time:**",
            cid,
            c.message.message_id,
            parse_mode="Markdown",
            reply_markup=mk,
        )
        return

    if data.startswith("qt_time:"):
        duration_sec = int(data.split(":", 1)[1])
        st = QT_STATE.get(cid)
        if not st or "pair" not in st:
            bot.answer_callback_query(c.id, "Session expired. Tap /start.")
            return
        st["duration"] = duration_sec
        bot.answer_callback_query(c.id)

        presets = qt_get_presets(cid)
        prev = QT_LAST_OUTCOME.get(qt_stats_key(cid))
        ref = float(prev["stake"]) if prev and prev.get("stake") else float(presets[0])
        turbo_15 = round(min(ref * 1.5, qt_max_cap(cid)), 0 if is_real_mode(cid) else 2)
        double_20 = round(min(ref * 2.0, qt_max_cap(cid)), 0 if is_real_mode(cid) else 2)

        time_lbl = "30 Sec" if duration_sec == 30 else "1 Min"
        mk = types.InlineKeyboardMarkup(row_width=2)
        mk.add(*[types.InlineKeyboardButton(format_money(a, cid), callback_data=f"qt_amt:{a}") for a in presets])
        mk.add(
            types.InlineKeyboardButton(f"🚀 Turbo 1.5x ({format_money(turbo_15, cid)})", callback_data=f"qt_amt:{turbo_15}"),
            types.InlineKeyboardButton(f"⚡ Double 2x ({format_money(double_20, cid)})", callback_data=f"qt_amt:{double_20}"),
        )
        mk.add(
            types.InlineKeyboardButton("✏️ Custom Amount", callback_data="qt_custom"),
            types.InlineKeyboardButton("🏠 Main Menu", callback_data="qt_home"),
        )
        bot.edit_message_text(
            f"💰 **Stake Selector ({get_user_mode(cid)} {get_user_currency(cid)})**\n"
            f"• **Pair:** {PAIR_EMOJI.get(st['pair'], st['pair'])} | **Time:** `{time_lbl}`\n"
            f"• {qt_format_stats_bar(cid)}\n\n"
            f"Choose a preset, **Turbo / Double-Up**, or **Custom Amount**:",
            cid,
            c.message.message_id,
            parse_mode="Markdown",
            reply_markup=mk,
        )
        return

    if data.startswith("qt_amt:"):
        amt = float(data.split(":", 1)[1])
        bot.answer_callback_query(c.id, f"Stake: {format_money(amt, cid)}")
        qt_run_analyzing_and_execute(cid, c.message.message_id, amt, is_recovery=False)
        return

    if data == "qt_custom":
        st = QT_STATE.get(cid)
        if not st or "pair" not in st:
            bot.answer_callback_query(c.id, "Session expired. Tap /start.")
            return
        bot.answer_callback_query(c.id)
        msg = bot.edit_message_text(
            f"✏️ **Custom Stake ({get_user_currency(cid)})**\n"
            f"Pair: {PAIR_EMOJI.get(st['pair'], st['pair'])}\n"
            f"Type your stake amount (e.g. `{int(qt_get_presets(cid)[0])}`):",
            cid,
            c.message.message_id,
            parse_mode="Markdown",
        )
        bot.register_next_step_handler(msg, qt_custom_amount_step)
        return

    if data.startswith("qt_rec_pair:"):
        pair = data.split(":", 1)[1].strip().upper()
        key = qt_stats_key(cid)
        rec = QT_RECOVERY.get(key)
        if not rec or not rec.get("active"):
            bot.answer_callback_query(c.id, "Recovery expired")
            qt_open_scanner_screen(cid, c.message.message_id, force_normal=True)
            return
        duration_sec = rec.get("duration", 30)
        amt = rec.get("stake", qt_get_presets(cid)[0])
        QT_STATE[cid] = {"pair": pair, "duration": duration_sec, "amount": amt, "is_recovery": True}
        bot.answer_callback_query(c.id, f"🛡️ Smart Recovery: {pair}")
        qt_run_analyzing_and_execute(cid, c.message.message_id, amt, is_recovery=True)
        return

    if data == "toggle_auto":
        AUTO_TRADE_ENABLED = not AUTO_TRADE_ENABLED
        bot.answer_callback_query(c.id, f"Auto-Trade: {'ON' if AUTO_TRADE_ENABLED else 'OFF'}")
        bot.edit_message_reply_markup(cid, c.message.message_id, reply_markup=main_menu_keyboard(cid))
        return

    if data == "toggle_otc":
        ENABLE_OTC = not ENABLE_OTC
        bot.answer_callback_query(c.id, f"OTC Mode: {'ON' if ENABLE_OTC else 'OFF'}")
        bot.edit_message_reply_markup(cid, c.message.message_id, reply_markup=main_menu_keyboard(cid))
        return

    if data == "toggle_bal":
        curr_mode = get_user_mode(cid)
        next_bal = "REAL" if curr_mode == "PRACTICE" else "PRACTICE"
        ok, bal = set_account_balance_mode(next_bal, cid=cid)
        bot.answer_callback_query(c.id, f"Account: {next_bal} ({get_user_currency(cid)})")
        bot.send_message(
            cid,
            f"💼 Switched to **{next_bal} ({get_user_currency(cid)})** ({'✅' if ok else '⚠️'} `{format_money(bal, cid)}`)\n"
            f"💵 Martingale: `{get_martingale_sequence_str()}`",
            parse_mode="Markdown"
        )
        bot.edit_message_reply_markup(cid, c.message.message_id, reply_markup=main_menu_keyboard(cid))
        return

    if data.startswith("auto_otc_"):
        with SESSION_LOCK:
            if SESSION_STATE["in_pullback"]:
                bot.answer_callback_query(c.id, "Pullback martingale already running")
                return
        parts = data.replace("auto_otc_", "", 1).split("_")
        pair = parts[0] if len(parts) > 0 else "EURUSD-OTC"
        dir_ = parts[1] if len(parts) > 1 else "CALL"
        expiry = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 120
        AUTO_TRADE_ENABLED = True
        begin_trading_session()
        bot.answer_callback_query(c.id, f"Auto Trading {pair} ({dir_})...")
        threading.Thread(
            target=run_auto_otc_trade,
            args=(cid, pair, dir_, expiry, ACTIVE_SIGNAL.get("conf", 88), ACTIVE_SIGNAL.get("rsi", 50), ACTIVE_SIGNAL.get("adx", 30)),
            daemon=True
        ).start()
        return

    if data == "scan_all_otc":
        if not ENABLE_OTC:
            ENABLE_OTC = True
        if is_signal_active():
            bot.send_message(cid, f"⏳ Signal already active on `{ACTIVE_SIGNAL['pair']}`.", parse_mode="Markdown")
            return
        rest_rem = int(get_rest_remaining())
        if rest_rem > 0:
            bot.send_message(cid, f"⏳ Resting **{rest_rem}s** after previous session before new scans.", parse_mode="Markdown")
            return
        bot.answer_callback_query(c.id, "Scanning OTC pairs...")
        scan_msg = bot.send_message(cid, "⚡ Scanning OTC pairs...")
        results = []
        datas = {}
        for pair in OTC_PAIRS:
            if is_pair_blocked(pair):
                continue
            d = analyze_sniper_v12(pair, sniper_mode=False)
            if d:
                results.append((pair, d["conf"], d["dir"], d["reason"]))
                datas[pair] = d
        results.sort(key=lambda x: x[1], reverse=True)
        lines = [f"⚡ **OTC SCAN ({OTC_MARTI['bal']} {OTC_MARTI['currency']})**\n"]
        for pair, conf, dir_, reason in results[:8]:
            icon = "🟢" if conf >= MIN_CONFIDENCE else "🟡" if conf >= 70 else "🔴"
            lines.append(f"{icon} **{pair}**: {conf:.0f}% {dir_} — {reason}")
        try:
            bot.edit_message_text("\n".join(lines), cid, scan_msg.message_id, parse_mode="Markdown")
        except Exception:
            pass
        if results and results[0][1] >= MIN_CONFIDENCE and can_start_new_scan_or_signal():
            handle_new_signal(cid, datas[results[0][0]], send_channel=False)
        return

    if data.startswith("skip_"):
        pair = data.replace("skip_", "", 1)
        if cid in PULLBACK_STATE:
            PULLBACK_STATE[cid]["active"] = False
        finish_trading_session_and_rest(SKIP_COOLDOWN)
        bot.answer_callback_query(c.id, "Skipped - Next in 2 min")
        bot.send_message(cid, f"⏭️ **SKIPPED** `{pair}` — no WIN/LOSS recorded.", parse_mode="Markdown")
        return

    if data.startswith("manual_win_"):
        sync_currency_config()
        pair = data.replace("manual_win_", "", 1)
        win_conf = ACTIVE_SIGNAL.get("conf", 88)
        win_rsi = ACTIVE_SIGNAL.get("rsi", 50)
        win_adx = ACTIVE_SIGNAL.get("adx", 30)
        record_brain(pair, True, win_conf, win_rsi, win_adx)
        OTC_MARTI["loss_streak"] = 0
        if cid in PULLBACK_STATE:
            PULLBACK_STATE[cid]["active"] = False
        finish_trading_session_and_rest(POST_SESSION_REST_SEC)
        STATS["wins"] += 1
        count_trade()
        bot.answer_callback_query(c.id, "WIN recorded - 3m rest started")
        bot.send_message(
            cid,
            f"✅ **WIN Recorded on {PAIR_EMOJI.get(pair, pair)}**\n🏅 Wins: {STATS['wins']} | ❌ Loss: {STATS['loss']}\n♻️ Stake reset to **{format_money(OTC_MARTI['base'])}**\n⏳ Resting **3 minutes** before next scan.",
            parse_mode="Markdown"
        )
        return

    if data.startswith("manual_loss_"):
        sync_currency_config()
        with SESSION_LOCK:
            if SESSION_STATE["in_pullback"]:
                bot.answer_callback_query(c.id, "Pullback scan already running")
                return
            SESSION_STATE["active"] = True
            SESSION_STATE["in_pullback"] = True
            SESSION_STATE["rest_until"] = 0.0

        parts = data.replace("manual_loss_", "", 1).rsplit("_", 1)
        pair = parts[0]
        orig_dir = parts[1] if len(parts) > 1 else "CALL"
        record_brain(pair, False, ACTIVE_SIGNAL.get("conf", 88), ACTIVE_SIGNAL.get("rsi", 50), ACTIVE_SIGNAL.get("adx", 30))
        OTC_MARTI["loss_streak"] += 1
        STATS["loss"] += 1
        count_trade()
        if OTC_MARTI["loss_streak"] >= len(OTC_MARTI["levels"]):
            OTC_MARTI["loss_streak"] = 0
            if cid in PULLBACK_STATE:
                PULLBACK_STATE[cid]["active"] = False
            finish_trading_session_and_rest(POST_SESSION_REST_SEC)
            bot.answer_callback_query(c.id, "Martingale chain complete - 3m rest")
            bot.send_message(
                cid,
                f"⛔ **CHAIN FINISHED on {pair}**\n♻️ Reset stake to **{format_money(OTC_MARTI['base'])}**.\n⏳ Resting **3 minutes** before next scan.",
                parse_mode="Markdown"
            )
            return
        idx = OTC_MARTI["loss_streak"]
        next_amt = get_current_stake()
        bot.answer_callback_query(c.id, f"LOSS - Scanning pullback for {format_money(next_amt)}")
        bot.send_message(
            cid,
            f"❌ **LOSS Recorded on {pair}**\n🔍 Scanning pullback for Martingale Level {idx + 1}/4 (**{format_money(next_amt)}** {orig_dir})...",
            parse_mode="Markdown"
        )
        threading.Thread(
            target=pullback_scanner_loop,
            args=(cid, pair, orig_dir, ACTIVE_SIGNAL.get("expiry", 120), AUTO_TRADE_ENABLED),
            daemon=True
        ).start()
        return

    if data == "brain_btn":
        cmd_brain(c.message)
        return

    if data == "trade_real":
        mk = types.InlineKeyboardMarkup(row_width=2)
        for p in REAL_PAIRS:
            mk.add(types.InlineKeyboardButton(PAIR_EMOJI.get(p, p), callback_data=f"real_pair_{p}"))
        bot.send_message(cid, "📈 **Select a REAL Forex pair:**", reply_markup=mk, parse_mode="Markdown")
        return

    if data == "scan_all_real":
        if is_signal_active():
            bot.send_message(cid, f"⏳ Signal already active on `{ACTIVE_SIGNAL['pair']}`.", parse_mode="Markdown")
            return
        rest_rem = int(get_rest_remaining())
        if rest_rem > 0:
            bot.send_message(cid, f"⏳ Resting **{rest_rem}s** after previous session before new scans.", parse_mode="Markdown")
            return
        bot.answer_callback_query(c.id, "Scanning REAL pairs...")
        scan_msg = bot.send_message(cid, "🔍 Scanning REAL pairs...")
        results = []
        datas = {}
        for pair in REAL_PAIRS:
            if is_pair_blocked(pair) or is_news_blocking_pair(pair, minutes=30):
                continue
            d = analyze_sniper_v12(pair, sniper_mode=False)
            if d:
                results.append((pair, d["conf"], d["dir"], d["reason"]))
                datas[pair] = d
        results.sort(key=lambda x: x[1], reverse=True)
        lines = [f"📊 **REAL SCAN ({OTC_MARTI['bal']} {OTC_MARTI['currency']})**\n"]
        for pair, conf, dir_, reason in results[:8]:
            icon = "🟢" if conf >= MIN_CONFIDENCE else "🟡" if conf >= 70 else "🔴"
            lines.append(f"{icon} **{pair}**: {conf:.0f}% {dir_} — {reason}")
        try:
            bot.edit_message_text("\n".join(lines), cid, scan_msg.message_id, parse_mode="Markdown")
        except Exception:
            pass
        if results and results[0][1] >= MIN_CONFIDENCE and can_start_new_scan_or_signal():
            handle_new_signal(cid, datas[results[0][0]], send_channel=False)
        return

    if data.startswith("real_pair_"):
        pair = data.replace("real_pair_", "", 1)
        if pair not in REAL_PAIRS:
            bot.send_message(cid, f"⚠️ Pair `{pair}` is not enabled.", parse_mode="Markdown")
            return
        if is_pair_blocked(pair):
            bot.send_message(cid, f"🧠 `{pair}` is temporarily blocked by AI Brain.", parse_mode="Markdown")
            return
        nb = is_news_blocking_pair(pair, minutes=30)
        if nb:
            bot.send_message(cid, f"📰 `{pair}` blocked by high-impact news: {nb['title']}", parse_mode="Markdown")
            return
        bot.answer_callback_query(c.id, f"Scanning {pair}...")
        scan_msg = bot.send_message(cid, f"🔍 Scanning {pair}...")
        legit_live_scan(cid, scan_msg.message_id, pair)
        d = analyze_sniper_v12(pair, sniper_mode=False)
        if not d or d["conf"] < MIN_CONFIDENCE:
            bot.send_message(
                cid,
                f"⚠️ No 88%+ trade for `{pair}` (Conf: {d['conf'] if d else 0:.0f}% — {d['reason'] if d else 'No data'}).",
                parse_mode="Markdown"
            )
            return
        handle_new_signal(cid, d, send_channel=False)
        return

    if data == "stats":
        cmd_status(c.message)
        return

    if data == "settings":
        sync_currency_config()
        bot.send_message(
            cid,
            f"⚙️ **SETTINGS**\n"
            f"• Mode: `{get_mode_text(cid)}`\n"
            f"• Base Stake: `{format_money(OTC_MARTI['base'])}`\n"
            f"• Martingale: `{get_martingale_sequence_str()}`\n"
            f"• Min Confidence: `{MIN_CONFIDENCE:.0f}%`\n"
            f"• Post-Session Rest: `{POST_SESSION_REST_SEC}s`",
            parse_mode="Markdown"
        )


@app.route("/")
def home():
    return f"V18 TRAILBLAZER RUNNING IQ:{IQ_CONNECTED} AUTO:{AUTO_TRADE_ENABLED} OTC:{ENABLE_OTC} BAL:{OTC_MARTI['bal']}({OTC_MARTI['currency']}) {get_lagos_now().strftime('%H:%M:%S')}"


@app.route(f"/{BOT_TOKEN}", methods=["POST"])
def wh():
    if not BOT_TOKEN:
        return "missing token", 500
    update = telebot.types.Update.de_json(request.get_data().decode("utf-8"))
    bot.process_new_updates([update])
    return "ok"


if __name__ == "__main__":
    print("Starting Trailblazer IQ Bot...")
    threading.Thread(target=background_iq, daemon=True).start()
    threading.Thread(target=daily_summary_loop, daemon=True).start()
    threading.Thread(target=trailblazer_market_scanner, daemon=True).start()
    threading.Thread(target=morning_greet_loop, daemon=True).start()
    threading.Thread(target=real_signal_scanner, daemon=True).start()
    threading.Thread(target=otc_signal_scanner, daemon=True).start()

    def run_polling():
        while True:
            try:
                bot.infinity_polling(timeout=30, long_polling_timeout=30)
            except Exception as e:
                print(f"Polling error: {e} - Retrying in 5s...")
                time.sleep(5)

    threading.Thread(target=run_polling, daemon=True).start()
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
