import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from datetime import datetime, timedelta
import psycopg2
from psycopg2.extras import DictCursor
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, ContextTypes, CallbackQueryHandler, ChatMemberHandler, MessageHandler, filters

TOKEN = os.environ.get("BOT_TOKEN")
DB_URI = os.environ.get("DATABASE_URL")

ADMIN_ID = 6177047553
CHANNEL_ID = "@configconconi"
CHANNEL_LINK = "https://t.me/configconconi"
CARD_NUMBER = "5859834675074416"
CARD_NAME = "محمدامین مداح"

# --- لینک عکس گربه ---
# (اگر با کلیک روی Raw لینک جدید گرفتی، اینجا بذار)
WELCOME_IMAGE_URL = "https://raw.githubusercontent.com/Amin2005M/telegram-ref-bot/main/IMG_20260810_155009_863.jpg"

# ---------- وب‌سرور ----------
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
def get_db():
    return psycopg2.connect(DB_URI, sslmode='require')

def init_db():
    con = get_db()
    cur = con.cursor()
    cur.execute("""CREATE TABLE IF NOT EXISTS joins(
        user_id BIGINT PRIMARY KEY, ref TEXT, ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
    cur.execute("""CREATE TABLE IF NOT EXISTS leaves(
        user_id BIGINT PRIMARY KEY, ref TEXT, ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
    cur.execute("""CREATE TABLE IF NOT EXISTS wallets(
        user_id BIGINT PRIMARY KEY, balance INTEGER DEFAULT 0)""")
    cur.execute("""CREATE TABLE IF NOT EXISTS transactions(
        id SERIAL PRIMARY KEY, user_id BIGINT, amount INTEGER, type TEXT, description TEXT, ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
    con.commit()
    cur.close()
    con.close()

def keep_db_alive():
    while True:
        try:
            con = get_db()
            cur = con.cursor()
            cur.execute("SELECT 1")
            cur.close()
            con.close()
            print("Database pinged to stay awake.")
        except Exception as e:
            print(f"DB Ping error: {e}")
        threading.Event().wait(4 * 24 * 60 * 60)

# ---------- کیبوردها ----------
def get_join_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📢 عضویت در کانال", url=CHANNEL_LINK)],
        [InlineKeyboardButton("✅ عضو شدم، تایید کن", callback_data="check_join")]
    ])

async def show_main_menu(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    bot_username = (await ctx.bot.get_me()).username
    ref_link = f"https://t.me/{bot_username}?start=user_{update.effective_user.id}"
    keyboard = [
        [InlineKeyboardButton("🛒 فروشگاه کانفیگ", callback_data="shop")],
        [InlineKeyboardButton("💳 کیف پول", callback_data="wallet_menu")],
        [InlineKeyboardButton("🎁 دعوت دوستان", url=f"https://t.me/share/url?url={ref_link}&text=به ربات ما بپیوندید!")],
        [InlineKeyboardButton("📞 پشتیبانی", url="https://t.me/YourSupportID")]
    ]
    if update.effective_user.id == ADMIN_ID:
        keyboard.append([InlineKeyboardButton("👑 پنل مدیریت", callback_data="admin_panel")])
        
    text = "به ربات ما خوش آمدید! از منوی زیر انتخاب کنید:"
    if update.message:
        await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard))
    else:
        await update.callback_query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))

# ---------- استارت و عضویت ----------
async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    ref = ctx.args[0] if ctx.args else "direct"
    ctx.user_data['ref'] = ref
    
    try:
        member = await ctx.bot.get_chat_member(chat_id=CHANNEL_ID, user_id=uid)
        if member.status in ['member', 'administrator', 'creator']:
            con = get_db()
            cur = con.cursor()
            cur.execute("INSERT INTO joins (user_id, ref) VALUES (%s, %s) ON CONFLICT (user_id) DO NOTHING", (uid, ref))
            cur.execute("DELETE FROM leaves WHERE user_id = %s", (uid,))
            con.commit()
            cur.close()
            con.close()
            
            # --- ارسال عکس بنر ---
            await update.message.reply_photo(
                photo=WELCOME_IMAGE_URL,
                caption="به ربات ما خوش آمدید! 👋\nاز منوی زیر انتخاب کنید:"
            )
            await show_main_menu(update, ctx)
            return
    except Exception as e:
        print(f"Error sending welcome image: {e}")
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
            con = get_db()
            cur = con.cursor()
            cur.execute("INSERT INTO joins (user_id, ref) VALUES (%s, %s) ON CONFLICT (user_id) DO NOTHING", (uid, ref))
            cur.execute("DELETE FROM leaves WHERE user_id = %s", (uid,))
            con.commit()
            cur.close()
            con.close()
            
            await query.edit_message_text("✅ عضویت شما تایید شد! خوش آمدید.")
            
            # ارسال عکس و منو بعد از تایید عضویت
            await ctx.bot.send_photo(chat_id=uid, photo=WELCOME_IMAGE_URL, caption="به ربات ما خوش آمدید! 👋\nاز منوی زیر انتخاب کنید:")
            await show_main_menu(update, ctx)
        else:
            await query.answer("❌ شما هنوز در کانال عضو نشده‌اید!", show_alert=True)
    except Exception:
        await query.answer("خطا در بررسی. مطمئن شوید ربات ادمین است.", show_alert=True)

# ---------- کیف پول و تراکنش‌ها ----------
async def wallet_menu(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    uid = query.from_user.id
    con = get_db()
    cur = con.cursor()
    cur.execute("INSERT INTO wallets (user_id, balance) VALUES (%s, 0) ON CONFLICT (user_id) DO NOTHING", (uid,))
    cur.execute("SELECT balance FROM wallets WHERE user_id = %s", (uid,))
    balance = cur.fetchone()[0]
    con.commit()
    cur.close()
    con.close()
    keyboard = [
        [InlineKeyboardButton("➕ افزایش موجودی", callback_data="charge_wallet")],
        [InlineKeyboardButton("📜 تاریخچه تراکنش‌ها", callback_data="history")],
        [InlineKeyboardButton("🔙 بازگشت", callback_data="main_menu")]
    ]
    await query.edit_message_text(f"💳 **کیف پول شما**\n\n💰 موجودی فعلی: **{balance:,} تومان**", reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def charge_wallet(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    text = (f"💳 **شارژ کیف پول**\n\nلطفاً مبلغ مورد نظر را به شماره کارت زیر واریز کنید:\n\n"
            f"👤 به نام: **{CARD_NAME}**\n💳 شماره کارت: `{CARD_NUMBER}`\n\n"
            f"پس از واریز، **تصویر فیش پرداختی** خود را به همراه **مبلغ واریزی** (به صورت عدد انگلیسی) در همین چت ارسال کنید.\nمثال: عکس فیش + کپشن `200000`")
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 بازگشت", callback_data="wallet_menu")]]), parse_mode="Markdown")

async def history(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    uid = query.from_user.id
    con = get_db()
    cur = con.cursor(cursor_factory=DictCursor)
    cur.execute("SELECT amount, type, description, ts FROM transactions WHERE user_id = %s ORDER BY id DESC", (uid,))
    rows = cur.fetchall()
    cur.close()
    con.close()
    if not rows:
        await query.edit_message_text("📜 تاریخچه تراکنش‌های شما خالی است.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 بازگشت", callback_data="wallet_menu")]]))
        return
    txt = "📜 **تمام تراکنش‌های شما:**\n\n"
    for row in rows:
        sign = "🟢 +" if row['type'] == "deposit" else "🔴 -"
        txt += f"{sign}{row['amount']:,} تومان | {row['description']}\n📅 {row['ts'].strftime('%Y-%m-%d %H:%M')}\n\n"
    await query.edit_message_text(txt[:4000], reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 بازگشت", callback_data="wallet_menu")]]), parse_mode="Markdown")

# ---------- فیش و تایید ادمین ----------
async def handle_receipt(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if update.message.photo:
        uid = update.effective_user.id
        caption = update.message.caption
        if not caption or not caption.isdigit():
            await update.message.reply_text("⚠️ لطفاً **مبلغ واریزی** را همراه با عکس (عدد انگلیسی) ارسال کنید.", parse_mode="Markdown")
            return
        amount = int(caption)
        photo_id = update.message.photo[-1].file_id
        admin_text = f"💰 **فیش جدید**\n👤 کاربر: {update.effective_user.first_name}\n🆔 `{uid}`\n💵 مبلغ: {amount:,} تومان"
        keyboard = [[InlineKeyboardButton("✅ تایید", callback_data=f"approve_{uid}_{amount}")], [InlineKeyboardButton("❌ رد", callback_data=f"reject_{uid}")]]
        await ctx.bot.send_photo(chat_id=ADMIN_ID, photo=photo_id, caption=admin_text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
        await update.message.reply_text("✅ فیش شما برای بررسی ارسال شد.")

async def handle_admin_action(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if query.from_user.id != ADMIN_ID: return
    data = query.data.split("_")
    if data[0] == "approve":
        user_id, amount = int(data[1]), int(data[2])
        con = get_db()
        cur = con.cursor()
        cur.execute("UPDATE wallets SET balance = balance + %s WHERE user_id = %s", (amount, user_id))
        cur.execute("INSERT INTO transactions (user_id, amount, type, description) VALUES (%s, %s, 'deposit', 'شارژ با کارت به کارت')", (user_id, amount))
        con.commit()
        cur.close()
        con.close()
        await query.edit_message_caption(caption=f"✅ تایید شد. مبلغ {amount:,} تومان شارژ شد.")
        try: await ctx.bot.send_message(chat_id=user_id, text=f"✅ کیف پول شما به مبلغ **{amount:,} تومان** شارژ شد.", parse_mode="Markdown")
        except: pass
    elif data[0] == "reject":
        user_id = int(data[1])
        await query.edit_message_caption(caption="❌ فیش رد شد.")

# ---------- سایر منوها ----------
async def shop_menu(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    keyboard = [[InlineKeyboardButton("خرید ۱ ماهه", callback_data="buy_1m")], [InlineKeyboardButton("🔙 بازگشت", callback_data="main_menu")]]
    await query.edit_message_text("🛒 لطفاً پلن را انتخاب کنید:", reply_markup=InlineKeyboardMarkup(keyboard))

async def button_handler(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if query.data == "main_menu": await show_main_menu(update, ctx)
    elif query.data == "shop": await shop_menu(update, ctx)
    elif query.data == "wallet_menu": await wallet_menu(update, ctx)
    elif query.data == "charge_wallet": await charge_wallet(update, ctx)
    elif query.data == "history": await history(update, ctx)

async def track_chats(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    result = update.chat_member
    if result.chat.username == "configconconi":
        if result.old_chat_member.status in ['member', 'administrator', 'creator'] and result.new_chat_member.status in ['left', 'kicked']:
            user_id = result.new_chat_member.user.id
            con = get_db()
            cur = con.cursor()
            cur.execute("SELECT ref FROM joins WHERE user_id = %s", (user_id,))
            row = cur.fetchone()
            user_ref = row[0] if row else "unknown"
            cur.execute("INSERT INTO leaves (user_id, ref) VALUES (%s, %s) ON CONFLICT (user_id) DO UPDATE SET ref = EXCLUDED.ref", (user_id, user_ref))
            con.commit()
            cur.close()
            con.close()
            try: await ctx.bot.send_message(chat_id=user_id, text="⚠️ شما از کانال خارج شدید!", reply_markup=get_join_keyboard())
            except: pass

async def get_stats_command(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID: return
    con = get_db()
    cur = con.cursor()
    cur.execute("SELECT ref, COUNT(*) FROM joins GROUP BY ref")
    joins = cur.fetchall()
    cur.execute("SELECT ref, COUNT(*) FROM leaves GROUP BY ref")
    leaves = cur.fetchall()
    cur.close()
    con.close()
    txt = "📊 **آمار کامل:**\n\n🟢 **کل عضویت‌ها:**\n"
    for r, c in joins: txt += f"  - {r}: {c} نفر\n"
    txt += "\n🔴 **کل خروجی‌ها:**\n"
    for r, c in leaves: txt += f"  - {r}: {c} نفر\n"
    await update.message.reply_text(txt, parse_mode="Markdown")

# ---------- اجرای اصلی ----------
def main():
    if not DB_URI: return
    init_db()
    threading.Thread(target=run_dummy_server, daemon=True).start()
    threading.Thread(target=keep_db_alive, daemon=True).start()
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("stats", get_stats_command))
    app.add_handler(CallbackQueryHandler(check_join, pattern="check_join"))
    app.add_handler(CallbackQueryHandler(handle_admin_action, pattern="^(approve|reject)_"))
    app.add_handler(CallbackQueryHandler(button_handler))
    app.add_handler(MessageHandler(filters.PHOTO, handle_receipt))
    app.add_handler(ChatMemberHandler(track_chats, ChatMemberHandler.CHAT_MEMBER))
    print("ربات در حال اجراست...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
