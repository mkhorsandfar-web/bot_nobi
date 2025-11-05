import requests
import pandas as pd
from typing import Tuple
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import ApplicationBuilder, CommandHandler, CallbackQueryHandler, ContextTypes
from telegram.error import BadRequest

# تنظیمات اولیه و ثابت‌ها
TOKEN = "8578515583:AAEtrHFRQ88ftWlCE2ax7Jn9tZta8iZQw2U"
OWNER_CHAT_ID = 811267342  # آیدی تلگرام ادمین
MAX_FREE_SIGNALS = 5
PAYMENT_WALLET_ADDRESS = "TCppENrjGmB8UxXuuVdk6LKFkYkwca3G1x"
SUPPORT_CHAT_ID = "@navisking"

KUCOIN_SPOT_URL = "https://api.kucoin.com/api/v1/market/candles"
KUCOIN_FUTURES_URL = "https://api-futures.kucoin.com/api/v1/kline/query"

LIMIT = 50  # تعداد کندل‌های دریافت‌شده

SPOT_SYMBOLS = {
    "btc": "BTC-USDT",
    "eth": "ETH-USDT",
    "xrp": "XRP-USDT",
    "ltc": "LTC-USDT",
    "bnb": "BNB-USDT",
    "ada": "ADA-USDT",
}

FUTURES_SYMBOLS = {
    "btc": "XBTUSDM",
    "eth": "ETHUSDM",
    "xrp": "XRPUSDM",
    "ltc": "LTCUSDM",
    "bnb": "BNBUSDM",
    "ada": "ADAUSDM",
}

# ======== داده‌ها از KuCoin اسپات =========
def get_kucoin_spot_data(symbol: str, granularity: int = 60, limit: int = LIMIT):
    try:
        params = {"symbol": symbol, "type": "1min", "limit": limit}
        r = requests.get(KUCOIN_SPOT_URL, params=params, timeout=10)
        r.raise_for_status()
        j = r.json()
        if "data" not in j or not j["data"]:
            return pd.DataFrame()
        data = j["data"]
        # هر ورودی: [time, open, close, high, low, volume, turnover]
        df = pd.DataFrame(data, columns=["time", "open", "close", "high", "low", "volume", "turnover"])
        for c in ["open", "high", "low", "close", "volume"]:
            df[c] = pd.to_numeric(df[c], errors="coerce")
        df = df.iloc[::-1].reset_index(drop=True)
        return df
    except Exception as e:
        print("Error fetching spot data:", e)
        return pd.DataFrame()

# ======== داده‌ها از KuCoin فیوچرز =========
def get_kucoin_futures_data(symbol: str, granularity: int = 60, limit: int = LIMIT):
    try:
        params = {"symbol": symbol, "granularity": granularity, "limit": limit}
        r = requests.get(KUCOIN_FUTURES_URL, params=params, timeout=10)
        r.raise_for_status()
        j = r.json()
        if "data" not in j or not j["data"]:
            return pd.DataFrame()
        data = j["data"]
        df = pd.DataFrame([row[:6] for row in data], columns=["time", "open", "high", "low", "close", "volume"])
        for c in ["open", "high", "low", "close", "volume"]:
            df[c] = pd.to_numeric(df[c], errors="coerce")
        df = df.iloc[::-1].reset_index(drop=True)
        return df
    except Exception as e:
        print("Error fetching futures data:", e)
        return pd.DataFrame()

# ========== تولید سیگنال اسپات ===========
def generate_spot_signal(df: pd.DataFrame, coin: str) -> Tuple[bool, str]:
    if df is None or df.empty or len(df) < 20:
        return False, f"⚠️ دادهٔ کافی برای {coin.upper()} یافت نشد.\n⚠️ Not enough data for {coin.upper()}."
    ma20 = df["close"].rolling(20).mean().iloc[-1]
    last = float(df["close"].iloc[-1])
    if last > ma20:
        entry = last
        tp = entry * 1.02
        sl = entry * 0.98
        msg = (
            f"📈 سیگنال خرید برای {coin.upper()} (Spot):\n"
            f"قیمت ورود (Entry): {entry:.6f}\n"
            f"حد سود (TP): {tp:.6f}\n"
            f"حد ضرر (SL): {sl:.6f}\n\n"
            f"📈 BUY signal for {coin.upper()} (Spot):\n"
            f"Entry: {entry:.6f}\nTP: {tp:.6f}\nSL: {sl:.6f}"
        )
        return True, msg
    else:
        entry = last
        tp = entry * 0.98
        sl = entry * 1.02
        msg = (
            f"📉 سیگنال فروش برای {coin.upper()} (Spot):\n"
            f"قیمت ورود (Entry): {entry:.6f}\n"
            f"حد سود (TP): {tp:.6f}\n"
            f"حد ضرر (SL): {sl:.6f}\n\n"
            f"📉 SELL signal for {coin.upper()} (Spot):\n"
            f"Entry: {entry:.6f}\nTP: {tp:.6f}\nSL: {sl:.6f}"
        )
        return True, msg

# ========== تولید سیگنال فیوچرز ===========
def generate_futures_signal(df: pd.DataFrame, coin: str) -> Tuple[bool, str]:
    if df is None or df.empty or len(df) < 21:
        return False, f"⚠️ دادهٔ کافی برای {coin.upper()} یافت نشد.\n⚠️ Not enough data for {coin.upper()}."
    ema9 = df["close"].ewm(span=9, adjust=False).mean().iloc[-1]
    ema21 = df["close"].ewm(span=21, adjust=False).mean().iloc[-1]
    last = float(df["close"].iloc[-1])
    if ema9 > ema21:
        entry = last
        tp = entry * 1.03
        sl = entry * 0.97
        msg = (
            f"🚀 سیگنال لانگ برای {coin.upper()} (Futures):\n"
            f"قیمت ورود: {entry:.6f}\n"
            f"حد سود: {tp:.6f}\n"
            f"حد ضرر: {sl:.6f}\n\n"
            f"🚀 LONG signal for {coin.upper()} (Futures):\n"
            f"Entry: {entry:.6f}\nTP: {tp:.6f}\nSL: {sl:.6f}"
        )
        return True, msg
    elif ema9 < ema21:
        entry = last
        tp = entry * 0.97
        sl = entry * 1.03
        msg = (
            f"🔻 سیگنال شورت برای {coin.upper()} (Futures):\n"
            f"قیمت ورود: {entry:.6f}\n"
            f"حد سود: {tp:.6f}\n"
            f"حد ضرر: {sl:.6f}\n\n"
            f"🔻 SHORT signal for {coin.upper()} (Futures):\n"
            f"Entry: {entry:.6f}\nTP: {tp:.6f}\nSL: {sl:.6f}"
        )
        return True, msg
    else:
        return False, f"سیگنال قوی و قابل اعتماد برای {coin.upper()} یافت نشد."

# ========== منوهای UI ==========
def main_menu():
    keyboard = [
        [InlineKeyboardButton("📈 اسپات / Spot", callback_data="market_spot")],
        [InlineKeyboardButton("📉 فیوچرز / Futures", callback_data="market_futures")],
        [InlineKeyboardButton("👤 پروفایل من / My Profile", callback_data="profile")],
        [InlineKeyboardButton("💰 ارتقاء / Upgrade", callback_data="upgrade")],
        [InlineKeyboardButton("ℹ️ راهنما / Help", callback_data="help")],
        [InlineKeyboardButton("🧑‍💼 پشتیبانی / Support", callback_data="support")],
    ]
    return InlineKeyboardMarkup(keyboard)

def coins_menu(market_type: str):
    coins = list(SPOT_SYMBOLS.keys())
    keyboard = [[InlineKeyboardButton(c.upper(), callback_data=f"signal_{market_type}_{c}")] for c in coins]
    keyboard.append([InlineKeyboardButton("🔙 بازگشت / Back", callback_data="menu")])
    return InlineKeyboardMarkup(keyboard)

# ========== مدیریت کاربران ==========
import json
import os

USERS_FILE = "users.json"

def load_users():
    if not os.path.exists(USERS_FILE):
        return {}
    with open(USERS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def save_users(users):
    with open(USERS_FILE, "w", encoding="utf-8") as f:
        json.dump(users, f, ensure_ascii=False, indent=2)

def ensure_user(chat_id, username):
    users = load_users()
    uid = str(chat_id)
    if uid not in users:
        users[uid] = {"username": username, "signals_sent": 0, "paid": False, "locked": False}
        save_users(users)
    elif users[uid].get("username") != username:
        users[uid]["username"] = username
        save_users(users)

def can_send_signal(chat_id, message):
    users = load_users()
    uid = str(chat_id)
    u = users.get(uid, {"signals_sent": 0, "paid": False, "locked": False})
    if u.get("locked", False):
        return False, "🚫 حساب شما مسدود شده است. لطفاً با پشتیبانی تماس بگیرید."
    if u.get("signals_sent", 0) >= MAX_FREE_SIGNALS and not u.get("paid", False):
        return False, (
            f"⚠️ تعداد سیگنال‌های رایگان شما تمام شده است.\nYou have run out of free signals.⚠️"
            f"لطفاً ابتدا ۱۰ تتر به آدرس زیر واریز کنید:\nPlease first deposit 10 Tethers to the address below.{PAYMENT_WALLET_ADDRESS}\n"
            f"و سپس از منوی ارتقاء، اشتراک خود را فعال کنید.\nAnd then activate your subscription from the Upgrade menu."
        )
    # اگر مجاز به ارسال است، شمارنده سیگنال‌ها افزایش می‌یابد
    users[uid]["signals_sent"] = u.get("signals_sent", 0) + 1
    save_users(users)
    return True, ""

# ========== هندلرهای تلگرام ==========

async def start_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    username = (update.effective_user.username or "")
    ensure_user(chat_id, username)
    try:
        await update.message.reply_text(
            "👋 سلام! به ربات سیگنال خوش آمدید.\nWelcome to the signal bot.\n\nلطفاً یک گزینه انتخاب کنید / Please choose an option:\n\n در صورت نبود سیگنال معتبر برای ارز مورد نظر پیغام سیگنال قوی و قابل اعتماد نیست دریافت میکنید \n\nIf there is no valid signal for the desired currency, you will receive a message that the signal is not strong and reliable.",
            reply_markup=main_menu()
        )
    except Exception:
        pass

async def menu_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        if update.callback_query:
            await update.callback_query.answer()
            await update.callback_query.edit_message_text("بازگشت به منوی اصلی / Back to main menu:", reply_markup=main_menu())
        else:
            await update.message.reply_text("بازگشت به منوی اصلی / Back to main menu:", reply_markup=main_menu())
    except Exception:
        pass

async def market_choice_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        await update.callback_query.answer()
        data = update.callback_query.data  # market_spot or market_futures
        parts = data.split("_")
        if len(parts) != 2:
            await update.callback_query.edit_message_text("درخواست نامعتبر / Invalid request", reply_markup=main_menu())
            return
        _, market_type = parts
        await update.callback_query.edit_message_text(f"📊 انتخاب کوین ({market_type.title()}) / Choose coin ({market_type.title()}):", reply_markup=coins_menu(market_type))
    except Exception:
        pass

async def send_signal_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        await update.callback_query.answer()
    except BadRequest:
        pass

    try:
        data = update.callback_query.data  # signal_spot_btc or signal_futures_eth
        parts = data.split("_")
        if len(parts) != 3:
            try:
                await update.callback_query.edit_message_text("درخواست نامعتبر / Invalid request", reply_markup=main_menu())
            except BadRequest:
                pass
            return
        _, market_type, coin = parts
        chat_id = update.effective_chat.id
        username = (update.effective_user.username or "")
        ensure_user(chat_id, username)

        if market_type == "spot":
            df = get_kucoin_spot_data(SPOT_SYMBOLS[coin])
            ok, message = generate_spot_signal(df, coin)
        else:
            df = get_kucoin_futures_data(FUTURES_SYMBOLS[coin])
            ok, message = generate_futures_signal(df, coin)

        allowed, block_reason = can_send_signal(chat_id, message)
        if not allowed:
            try:
                await update.callback_query.edit_message_text(block_reason, reply_markup=main_menu())
            except BadRequest:
                pass
            return

        try:
            await update.callback_query.edit_message_text(message, reply_markup=main_menu())
        except BadRequest:
            pass

    except Exception as e:
        print("Error in send_signal_handler:", e)
        try:
            await update.callback_query.edit_message_text("⚠️ خطا در پردازش سیگنال. لطفاً بعداً تلاش کنید.\n⚠️ Error while processing signal. Try later.", reply_markup=main_menu())
        except:
            pass

async def profile_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    users = load_users()
    u = users.get(str(chat_id), None)
    if not u:
        await update.callback_query.edit_message_text("کاربر یافت نشد. لطفا /start بزنید.")
        return
    left = max(0, MAX_FREE_SIGNALS - u.get("signals_sent", 0))
    text = (
        f"👤 پروفایل شما / Your Profile:\n\n"
        f"Username: @{u.get('username','')}\n"
        f"سیگنال‌های استفاده شده: {u.get('signals_sent',0)}\n"
        f"سیگنال‌های باقی‌مانده رایگان: {left}\n"
        f"اشتراک فعال: {'✅' if u.get('paid') else '❌'}\n"
        f"وضعیت مسدودی: {'🚫 مسدود' if u.get('locked') else '✅ فعال'}"
    )
    await update.callback_query.edit_message_text(text, reply_markup=main_menu())

async def upgrade_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
        "💳 ارتقاء اشتراک / Upgrade Subscription:\n\n"
        f"لطفاً ۱۰ تتر به آدرس زیر واریز کنید:\nPlease deposit 10 Tethers to the address below.\n\nAdress Wallet:\n{PAYMENT_WALLET_ADDRESS}\n\n"
        f"سپس از طریق @navisking با ادمین تماس بگیرید.\n"
        f"then contact admin via /@navisking."
    )
    await update.callback_query.edit_message_text(text, reply_markup=main_menu())

async def help_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
        "ℹ️ راهنمای ربات / Help:\n"
        "- با انتخاب اسپات یا فیوچرز سیگنال دریافت کنید.\nReceive signals by choosing Spot or Futures.\n\n"
        "- برای ارتقاء اشتراک ۱۰ تتر واریز کنید.\nDeposit 10 Tether to upgrade your subscription.\n\n" \
        "Adress Wallet: TCppENrjGmB8UxXuuVdk6LKFkYkwca3G1x\n\n"
        "- پشتیبانی: @navisking"
    )
    await update.callback_query.edit_message_text(text, reply_markup=main_menu())

async def support_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = "🧑‍💼 پشتیبانی:\nبرای پشتیبانی با ادمین تماس بگیرید:\n Contact admin for support: @navisking"
    await update.callback_query.edit_message_text(text, reply_markup=main_menu())

# ======== دستورات ادمین ==========
async def admin_unlock(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != 811267342:
        await update.message.reply_text("⛔ فقط ادمین مجاز است. / Admin only.")
        return
    if len(context.args) != 1:
        await update.message.reply_text("Usage: /unlock <chat_id> or /unlock @username\nفرمت: /unlock <chat_id> یا /unlock @username")
        return
    target = context.args[0].strip()
    users = load_users()
    target_id = None
    if target.isdigit():
        target_id = target
    elif target.startswith("@"):
        username = target[1:].lower()
        for uid, info in users.items():
            if (info.get("username") or "").lower() == username:
                target_id = uid
                break
    if not target_id or target_id not in users:
        await update.message.reply_text("❌ کاربر یافت نشد / User not found.")
        return
    users[target_id]["paid"] = True
    users[target_id]["locked"] = False
    users[target_id]["signals_sent"] = 0
    save_users(users)
    try:
        await context.bot.send_message(chat_id=int(target_id), text="✅ اشتراک شما فعال شد. اکنون می‌توانید سیگنال دریافت کنید.\n✅ Your subscription is activated.")
    except Exception:
        pass
    await update.message.reply_text(f"✅ کاربر {target_id} آزاد و فعال شد. / User {target_id} unlocked.")

async def admin_lock(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != 811267342:
        await update.message.reply_text("⛔ فقط ادمین مجاز است. / Admin only.")
        return
    if len(context.args) != 1:
        await update.message.reply_text("Usage: /lock <chat_id> or /lock @username\nفرمت: /lock <chat_id> یا /lock @username")
        return
    target = context.args[0].strip()
    users = load_users()
    target_id = None
    if target.isdigit():
        target_id = target
    elif target.startswith("@"):
        username = target[1:].lower()
        for uid, info in users.items():
            if (info.get("username") or "").lower() == username:
                target_id = uid
                break
    if not target_id or target_id not in users:
        await update.message.reply_text("❌ کاربر یافت نشد / User not found.")
        return
    users[target_id]["locked"] = True
    users[target_id]["paid"] = False
    save_users(users)
    try:
        await context.bot.send_message(chat_id=int(target_id), text="🚫 حساب شما توسط مدیریت مسدود شد. لطفاً با پشتیبانی تماس بگیرید.\n🚫 Your account has been suspended by admin.")
    except Exception:
        pass
    await update.message.reply_text(f"🔒 کاربر {target_id} مسدود شد. / User {target_id} locked.")

async def admin_status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != 811267342:
        await update.message.reply_text("⛔ فقط ادمین مجاز است. / Admin only.")
        return
    if len(context.args) != 1:
        await update.message.reply_text("Usage: /status <chat_id>\nفرمت: /status <chat_id>")
        return
    target = context.args[0].strip()
    users = load_users()
    if target not in users:
        await update.message.reply_text("❌ کاربر یافت نشد / User not found.")
        return
    u = users[target]
    left = max(0, MAX_FREE_SIGNALS - u.get("signals_sent", 0))
    text = (
        f"وضعیت کاربر / User status:\n\n"
        f"ID: {target}\n"
        f"Username: @{u.get('username','')}\n"
        f"Signals used: {u.get('signals_sent',0)}\n"
        f"Signals left: {left}\n"
        f"Paid: {u.get('paid')}\n"
        f"Locked: {u.get('locked')}\n"
    )
    await update.message.reply_text(text)

async def admin_list_users(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != 811267342:
        await update.message.reply_text("⛔ فقط ادمین مجاز است. / Admin only.")
        return
    users = load_users()
    if not users:
        await update.message.reply_text("هیچ کاربری یافت نشد / No users found.")
        return
    lines = []
    for uid, u in users.items():
        left = max(0, MAX_FREE_SIGNALS - u.get("signals_sent", 0))
        lines.append(f"ID:{uid} | @{u.get('username','')} | left:{left} | paid:{u.get('paid')} | locked:{u.get('locked')}")
    msg = "📋 لیست کاربران / Users list:\n\n" + "\n".join(lines)
    await update.message.reply_text(msg)

# ======================== ثبت هندلرها و شروع ========================
def main():
    app = ApplicationBuilder().token(TOKEN).build()

    # user commands / UI
    app.add_handler(CommandHandler("start", start_handler))
    app.add_handler(CallbackQueryHandler(menu_handler, pattern="^menu$"))
    app.add_handler(CallbackQueryHandler(market_choice_handler, pattern="^market_"))
    app.add_handler(CallbackQueryHandler(send_signal_handler, pattern="^signal_"))
    app.add_handler(CallbackQueryHandler(profile_handler, pattern="^profile$"))
    app.add_handler(CallbackQueryHandler(upgrade_handler, pattern="^upgrade$"))
    app.add_handler(CallbackQueryHandler(help_handler, pattern="^help$"))
    app.add_handler(CallbackQueryHandler(support_handler, pattern="^support$"))

    # admin commands
    app.add_handler(CommandHandler("unlock", admin_unlock))
    app.add_handler(CommandHandler("lock", admin_lock))
    app.add_handler(CommandHandler("status", admin_status))
    app.add_handler(CommandHandler("list_users", admin_list_users))

    print("✅ bot_nobi_v2 started")
    app.run_polling()

if __name__ == "__main__":
    main()
