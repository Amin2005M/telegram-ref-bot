import os
import sqlite3
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

TOKEN = os.environ.get("BOT_TOKEN")
DB_PATH = "refs.db"
ADMIN_ID = 6177047553  # <--- اینجا آیدی عددی خودت رو بذار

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

# ---------- بخش دیتابیس ----------
def init_db():
    con = sqlite3.connect(DB_PATH)
    con.execute("""CREATE TABLE IF NOT EXISTS joins(
        user_id INTEGER, ref TEXT, ts TEXT DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY(user_id))""")
    con.commit()
    con.close()

# ---------- دستورات ربات ----------
async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    ref = ctx.args[0] if ctx.args else "direct"
    
    con = sqlite3.connect(DB_PATH)
    con.execute("INSERT OR IGNORE INTO joins(user_id, ref) VALUES(?,?)", (uid, ref))
    con.commit()
    con.close()
    
    await update.message.reply_text(
        f"سلام! 👋\nبه ربات ما خوش آمدید.\nمنبع ورود شما: {ref}"
    )

async def get_link(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    # چک کردن ادمین
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("⛔ شما دسترسی به این دستور ندارید.")
        return

    if not ctx.args:
        await update.message.reply_text("لطفاً اسم کانال رو بعد از دستور بنویس.\nمثال: /link channelA")
        return
    
    ref_name = ctx.args[0]
    bot_username = (await ctx.bot.get_me()).username
    link = f"https://t.me/{bot_username}?start={ref_name}"
    
    await update.message.reply_text(
        f"✅ لینک اختصاصی شما برای تبادل با {ref_name} ساخته شد:\n\n{link}\n\nاین لینک رو برای تبلیغ در کانال طرف مقابل قرار بده."
    )

async def stats(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    # چک کردن ادمین
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("⛔ شما دسترسی به این دستور ندارید.")
        return

    con = sqlite3.connect(DB_PATH)
    rows = con.execute("SELECT ref, COUNT(*) FROM joins GROUP BY ref ORDER BY COUNT(*) DESC").fetchall()
    con.close()
    
    if not rows:
        await update.message.reply_text("هنوز هیچ عضوی از طریق لینک‌ها ثبت نشده است.")
        return
    
    txt = "📊 آمار عضویت بر اساس منابع:\n\n"
    for ref, count in rows:
        txt += f"🔹 {ref}: {count} نفر\n"
        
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
    app.add_handler(CommandHandler("link", get_link))
    app.add_handler(CommandHandler("stats", stats))
    
    print("ربات در حال اجراست...")
    app.run_polling()

if __name__ == "__main__":
    main()
