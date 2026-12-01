import os
import sqlite3
import threading
import requests
from http.server import BaseHTTPRequestHandler, HTTPServer
from datetime import datetime, timedelta
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, ContextTypes, CallbackQueryHandler, ChatMemberHandler, MessageHandler, filters

TOKEN = os.environ.get("BOT_TOKEN")
DB_PATH = "refs.db"
ADMIN_ID = 6177047553
CHANNEL_ID = "@configconconi"
CHANNEL_LINK = "https://t.me/configconconi"

# ---------- بخش وب‌سرور ----------
def run_dummy_server():
    port = int(os.environ.get("PORT", 8080))
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"Bot is running!")
    server = HTTPServer(('0.0.0.0', port), Handler)
    server.serve_forever()

# ---------- دیتابیس ----------
def init_db():
    con = sqlite3.connect(DB_PATH)
    # جدول عضویت با زمان دقیق
    con.execute("""CREATE TABLE IF NOT EXISTS joins(
        user_id INTEGER PRIMARY KEY, ref TEXT, ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
    # جدول خروج با زمان
    con.execute("""CREATE TABLE IF NOT EXISTS leaves(
        user_id INTEGER PRIMARY KEY, ref TEXT, ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
    # جدول درخواست‌های تبادل (آپشن ۳)
    con.execute("""CREATE TABLE IF NOT EXISTS requests(
        id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, channel_name TEXT, members INTEGER, ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
    con.commit()
    con.close()

def get_join_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📢 عضویت در کانال", url=CHANNEL_LINK)],
        [InlineKeyboardButton("✅ عضو شدم، تایید کن", callback_data="check_join")]
    ])

# ---------- ۵. منوی اصلی و خوش‌آمدگویی هوشمند ----------
async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    ref = ctx.args[0] if ctx.args else "direct"
    ctx.user_data['ref'] = ref
    
    try:
        member = await ctx.bot.get_chat_member(chat_id=CHANNEL_ID, user_id=uid)
        if member.status in ['member', 'administrator', 'creator']:
            con = sqlite3.connect(DB_PATH)
            con.execute("INSERT OR IGNORE INTO joins(user_id, ref) VALUES(?,?)", (uid, ref))
            con.execute("DELETE FROM leaves WHERE user_id = ?", (uid,))
            con.commit()
            con.close()
            await show_main_menu(update, ctx)
            return
    except Exception:
        pass

    await update.message.reply_text(
        f"سلام! 👋\nبرای استفاده از ربات، ابتدا باید در کانال ما عضو شوید.\nمنبع ورود: {ref}",
        reply_markup=get_join_keyboard()
    )

async def check_join(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    uid = query.from_user.id
    try:
        member = await ctx.bot.get_chat_member(chat_id=CHANNEL_ID, user_id=uid)
        if member.status in ['member', 'administrator', 'creator']:
            ref = ctx.user_data.get('ref', 'direct')
            con = sqlite3.connect(DB_PATH)
            con.execute("INSERT OR IGNORE INTO joins(user_id, ref) VALUES(?,?)", (uid, ref))
            con.execute("DELETE FROM leaves WHERE user_id = ?", (uid,))
            con.commit()
            con.close()
            await query.edit_message_text("✅ عضویت شما تایید شد! خوش آمدید.")
            await show_main_menu(update, ctx)
        else:
            await query.answer("❌ شما هنوز در کانال عضو نشده‌اید!", show_alert=True)
    except Exception:
        await query.answer("خطا در بررسی. مطمئن شوید ربات ادمین است.", show_alert=True)

async def show_main_menu(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    # ۶. دکمه ریفرال برای کاربر
    bot_username = (await ctx.bot.get_me()).username
    ref_link = f"https://t.me/{bot_username}?start=user_{update.effective_user.id}"
    
    keyboard = [
        [InlineKeyboardButton("🛒 فروشگاه کانفیگ", callback_data="shop")],
        [InlineKeyboardButton("🎁 دعوت دوستان (دریافت تخفیف)", url=f"https://t.me/share/url?url={ref_link}&text=به ربات ما بپیوندید!")],
        [InlineKeyboardButton("📞 پشتیبانی", url="https://t.me/YourSupportID")]
    ]
    if update.effective_user.id == ADMIN_ID:
        keyboard.append([InlineKeyboardButton("👑 پنل مدیریت", callback_data="admin_panel")])

    text = "به ربات ما خوش آمدید! از منوی زیر انتخاب کنید:"
    if update.message:
        await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard))
    else:
        await update.callback_query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))

# ---------- ۲. ربات فروشگاه (شبیه‌سازی) ----------
async def shop_menu(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    keyboard = [
        [InlineKeyboardButton("💳 خرید کانفیگ ۱ ماهه - 50,000 تومان", callback_data="buy_1m")],
        [InlineKeyboardButton("💳 خرید کانفیگ ۲ ماهه - 90,000 تومان", callback_data="buy_2m")],
        [InlineKeyboardButton("🔙 بازگشت", callback_data="main_menu")]
    ]
    await query.edit_message_text("🛒 لطفاً یکی از پلن‌های زیر را انتخاب کنید:", reply_markup=InlineKeyboardMarkup(keyboard))

async def process_buy(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    # اینجا درگاه پرداخت متصل می‌شود (شبیه‌سازی)
    if query.data == "buy_1m":
        await query.edit_message_text("✅ در حال انتقال به درگاه پرداخت برای پلن ۱ ماهه...\n(در نسخه واقعی، فایل کانفیگ بعد از پرداخت ارسال می‌شود.)")
    elif query.data == "buy_2m":
        await query.edit_message_text("✅ در حال انتقال به درگاه پرداخت برای پلن ۲ ماهه...\n(در نسخه واقعی، فایل کانفیگ بعد از پرداخت ارسال می‌شود.)")

# ---------- ۳. سیستم درخواست تبادل ----------
async def request_exchange(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    # این دستور فقط توسط ادمین یا از طریق دکمه اجرا میشه
    await update.message.reply_text("لطفاً نام کانال خود و تعداد ممبر را به این شکل بفرستید:\n\n@channel_name 500")

async def handle_exchange_request(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    # این تابع پیام‌های متنی حاوی درخواست تبادل رو می‌گیره
    text = update.message.text
    if update.effective_user.id != ADMIN_ID and " " in text:
        try:
            parts = text.split(" ")
            channel = parts[0]
            members = int(parts[1])
            
            con = sqlite3.connect(DB_PATH)
            con.execute("INSERT INTO requests(user_id, channel_name, members) VALUES(?,?,?)", (update.effective_user.id, channel, members))
            con.commit()
            con.close()
            
            # ارسال به ادمین
            await ctx.bot.send_message(
                chat_id=ADMIN_ID,
                text=f"📩 درخواست تبادل جدید:\nاز طرف: {update.effective_user.first_name}\nکانال: {channel}\nممبر: {members}\nآیدی کاربر: {update.effective_user.id}"
            )
            await update.message.reply_text("✅ درخواست شما برای ادمین ارسال شد. به زودی پاسخ می‌دهیم.")
        except:
            await update.message.reply_text("❌ فرمت اشتباه است. مثال: @channel 500")

# ---------- ۱. آمار پیشرفته (ضد تقلب) ----------
def get_stats_text():
    con = sqlite3.connect(DB_PATH)
    # ممبرهای ماندگار (بیشتر از 24 ساعت)
    joins = con.execute("SELECT ref, COUNT(*) FROM joins GROUP BY ref").fetchall()
    leaves = con.execute("SELECT ref, COUNT(*) FROM leaves GROUP BY ref").fetchall()
    
    # ۲۴ ساعت پیش چقدر بوده
    yesterday = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d %H:%M:%S')
    stable_members = con.execute("SELECT ref, COUNT(*) FROM joins WHERE ts < ? GROUP BY ref", (yesterday,)).fetchall()
    con.close()
    
    txt = "📊 **آمار کامل و ضد تقلب:**\n\n"
    txt += "🟢 **کل عضویت‌ها:**\n"
    for r, c in joins: txt += f"  - {r}: {c} نفر\n"
    txt += "\n🔴 **کل خروجی‌ها:**\n"
    for r, c in leaves: txt += f"  - {r}: {c} نفر\n"
    txt += "\n💎 **ممبر ماندگار (بیش از ۲۴ ساعت):**\n"
    for r, c in stable_members: txt += f"  - {r}: {c} نفر\n"
    return txt

# ---------- ۴. پنل ادمین ----------
async def admin_panel(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if query.from_user.id != ADMIN_ID: return
    
    keyboard = [
        [InlineKeyboardButton("📊 مشاهده آمار", callback_data="view_stats")],
        [InlineKeyboardButton("🔗 ساخت لینک تبادل", callback_data="make_link")],
        [InlineKeyboardButton("🔙 بازگشت", callback_data="main_menu")]
    ]
    await query.edit_message_text("👑 پنل مدیریت ادمین:", reply_markup=InlineKeyboardMarkup(keyboard))

async def view_stats(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    if query.from_user.id != ADMIN_ID: return
    stats = get_stats_text()
    await query.edit_message_text(stats, reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 بازگشت", callback_data="admin_panel")]]))

# ---------- تشخیص خروج ----------
async def track_chats(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    result = update.chat_member
    if result.chat.username == "configconconi":
        if result.old_chat_member.status in ['member', 'administrator', 'creator'] and result.new_chat_member.status in ['left', 'kicked']:
            user_id = result.new_chat_member.user.id
            con = sqlite3.connect(DB_PATH)
            row = con.execute("SELECT ref FROM joins WHERE user_id = ?", (user_id,)).fetchone()
            user_ref = row[0] if row else "unknown"
            con.execute("INSERT OR REPLACE INTO leaves(user_id, ref) VALUES(?, ?)", (user_id, user_ref))
            con.commit()
            con.close()
            try:
                await ctx.bot.send_message(chat_id=user_id, text="⚠️ شما از کانال خارج شدید! برای استفاده مجدد، عضو شوید.", reply_markup=get_join_keyboard())
            except: pass

# ---------- مدیریت دکمه‌های شیشه‌ای ----------
async def button_handler(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    if query.data == "main_menu":
        await show_main_menu(update, ctx)
    elif query.data == "shop":
        await shop_menu(update, ctx)
    elif query.data in ["buy_1m", "buy_2m"]:
        await process_buy(update, ctx)
    elif query.data == "admin_panel":
        await admin_panel(update, ctx)
    elif query.data == "view_stats":
        await view_stats(update, ctx)
    elif query.data == "make_link":
        await query.edit_message_text("برای ساخت لینک، دستور زیر را در چت بفرستید:\n`/link channelName`", parse_mode="Markdown")

# ---------- دستورات متنی ----------
async def get_link(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID: return
    if not ctx.args:
        await update.message.reply_text("مثال: /link channelA")
        return
    ref_name = ctx.args[0]
    bot_username = (await ctx.bot.get_me()).username
    link = f"https://t.me/{bot_username}?start={ref_name}"
    await update.message.reply_text(f"✅ لینک تبادل:\n\n{link}")

async def get_stats_command(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID: return
    await update.message.reply_text(get_stats_text(), parse_mode="Markdown")

# ---------- اجرا ----------
def main():
    init_db()
    threading.Thread(target=run_dummy_server, daemon=True).start()
    app = Application.builder().token(TOKEN).build()
    
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("link", get_link))
    app.add_handler(CommandHandler("stats", get_stats_command))
    app.add_handler(CommandHandler("exchange", request_exchange))
    
    app.add_handler(CallbackQueryHandler(check_join, pattern="check_join"))
    app.add_handler(CallbackQueryHandler(button_handler))
    app.add_handler(ChatMemberHandler(track_chats, ChatMemberHandler.CHAT_MEMBER))
    
    # هندلر برای دریافت درخواست‌های تبادل متنی
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_exchange_request))
    
    print("ربات در حال اجراست...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
