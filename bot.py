import os
import sqlite3
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, ContextTypes, CallbackQueryHandler, ChatMemberHandler

TOKEN = os.environ.get("BOT_TOKEN")
DB_PATH = "refs.db"

# تنظیمات اختصاصی شما
ADMIN_ID = 6177047553
CHANNEL_ID = "@configconconi"

# ---------- بخش وب‌سرور (برای Render) ----------
def run_dummy_server():
    port = int(os.environ.get("PORT", 8080))
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"Bot is running!")
    server = HTTPServer(('0.0.0.0', port), Handler)
    server.serve_forever()

# ---------- بخش دیتابیس ----------
def init_db():
    con = sqlite3.connect(DB_PATH)
    con.execute("""CREATE TABLE IF NOT EXISTS joins(
        user_id INTEGER, ref TEXT, ts TEXT DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY(user_id))""")
    con.execute("""CREATE TABLE IF NOT EXISTS leaves(
        user_id INTEGER, ts TEXT DEFAULT CURRENT_TIMESTAMP)""")
    con.commit()
    con.close()

# ---------- کیبورد تایید عضویت ----------
def get_join_keyboard():
    keyboard = [
        [InlineKeyboardButton("📢 عضویت در کانال", url="https://t.me/configconconi")],
        [InlineKeyboardButton("✅ عضو شدم، تایید کن", callback_data="check_join")]
    ]
    return InlineKeyboardMarkup(keyboard)

# ---------- دستور استارت ----------
async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    ref = ctx.args[0] if ctx.args else "direct"
    
    # ذخیره منبع ورود در حافظه موقت کاربر
    ctx.user_data['ref'] = ref
    
    # بررسی اینکه آیا کاربر از قبل عضو کانال هست یا نه
    try:
        member = await ctx.bot.get_chat_member(chat_id=CHANNEL_ID, user_id=uid)
        if member.status in ['member', 'administrator', 'creator']:
            # اگر از قبل عضو بود
            con = sqlite3.connect(DB_PATH)
            con.execute("INSERT OR IGNORE INTO joins(user_id, ref) VALUES(?,?)", (uid, ref))
            con.commit()
            con.close()
            await update.message.reply_text("سلام! 👋 شما از قبل عضو کانال بودید و ثبت شدید.")
            return
    except Exception:
        pass # اگر ربات ادمین نباشد یا کانال پیدا نشود، به مرحله بعد می‌رود

    # اگر عضو نبود، پیام عضویت اجباری
    await update.message.reply_text(
        f"سلام! 👋\nبرای استفاده از ربات، ابتدا باید در کانال ما عضو شوید.\nمنبع ورود: {ref}",
        reply_markup=get_join_keyboard()
    )

# ---------- چک کردن تایید عضویت ----------
async def check_join(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    uid = query.from_user.id
    
    try:
        member = await ctx.bot.get_chat_member(chat_id=CHANNEL_ID, user_id=uid)
        if member.status in ['member', 'administrator', 'creator']:
            # کاربر عضو شده است
            ref = ctx.user_data.get('ref', 'direct')
            con = sqlite3.connect(DB_PATH)
            con.execute("INSERT OR IGNORE INTO joins(user_id, ref) VALUES(?,?)", (uid, ref))
            con.commit()
            con.close()
            
            await query.edit_message_text("✅ عضویت شما تایید شد! به ربات خوش آمدید.")
        else:
            # کاربر هنوز عضو نشده است
            await query.answer("❌ شما هنوز در کانال عضو نشده‌اید!", show_alert=True)
    except Exception as e:
        await query.answer("خطا در بررسی عضویت. لطفاً مطمئن شوید ربات در کانال ادمین است.", show_alert=True)

# ---------- تشخیص خروج از کانال (Leave) ----------
async def track_chats(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    result = update.chat_member
    # بررسی اینکه تغییر وضعیت در کانال ما رخ داده باشد
    if result.chat.username == "configconconi" or str(result.chat.id) == str(CHANNEL_ID):
        old_status = result.old_chat_member.status
        new_status = result.new_chat_member.status
        
        # اگر قبلا عضو بوده و الان نیست (لفت داده)
        if old_status in ['member', 'administrator', 'creator'] and new_status in ['left', 'kicked']:
            user_id = result.new_chat_member.user.id
            
            # ثبت در دیتابیس
            con = sqlite3.connect(DB_PATH)
            con.execute("INSERT INTO leaves(user_id) VALUES(?)", (user_id,))
            con.commit()
            con.close()
            
            # ارسال پیام به کاربر که از کانال خارج شده
            try:
                await ctx.bot.send_message(
                    chat_id=user_id,
                    text="⚠️ شما از کانال خارج شدید! برای استفاده از خدمات ربات، باید مجدداً عضو شوید.",
                    reply_markup=get_join_keyboard()
                )
            except Exception:
                pass # اگر کاربر ربات را بلاک کرده باشد، پیام ارسال نمی‌شود

# ---------- دستورات ادمین (لینک و آمار) ----------
async def get_link(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    if not ctx.args:
        await update.message.reply_text("مثال: /link channelA")
        return
    ref_name = ctx.args[0]
    bot_username = (await ctx.bot.get_me()).username
    link = f"https://t.me/{bot_username}?start={ref_name}"
    await update.message.reply_text(f"✅ لینک تبادل:\n\n{link}")

async def stats(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    con = sqlite3.connect(DB_PATH)
    rows = con.execute("SELECT ref, COUNT(*) FROM joins GROUP BY ref ORDER BY COUNT(*) DESC").fetchall()
    leaves_count = con.execute("SELECT COUNT(*) FROM leaves").fetchone()[0]
    con.close()
    
    if not rows and leaves_count == 0:
        await update.message.reply_text("آماری وجود ندارد.")
        return
    
    txt = "📊 آمار عضویت:\n\n"
    for ref, count in rows:
        txt += f"🔹 {ref}: {count} نفر\n"
    txt += f"\n🚪 تعداد خروج از کانال: {leaves_count} نفر"
    await update.message.reply_text(txt)

# ---------- اجرای اصلی ----------
def main():
    if not TOKEN:
        print("خطا: توکن پیدا نشد!")
        return
    init_db()
    threading.Thread(target=run_dummy_server, daemon=True).start()

    app = Application.builder().token(TOKEN).build()
    
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(check_join, pattern="check_join"))
    app.add_handler(ChatMemberHandler(track_chats, ChatMemberHandler.CHAT_MEMBER))
    app.add_handler(CommandHandler("link", get_link))
    app.add_handler(CommandHandler("stats", stats))
    
    print("ربات در حال اجراست...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
