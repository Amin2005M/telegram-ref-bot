import os
import sqlite3
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from datetime import datetime, timedelta
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, ContextTypes, CallbackQueryHandler, ChatMemberHandler, MessageHandler, filters

TOKEN = os.environ.get("BOT_TOKEN")
DB_PATH = "refs.db"

ADMIN_ID = 6177047553
CHANNEL_ID = "@configconconi"
CHANNEL_LINK = "https://t.me/configconconi"

CARD_NUMBER = "5859834675074416"
CARD_NAME = "محمدامین مداح"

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
def init_db():
    con = sqlite3.connect(DB_PATH)
    con.execute("""CREATE TABLE IF NOT EXISTS joins(
        user_id INTEGER PRIMARY KEY, ref TEXT, ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
    con.execute("""CREATE TABLE IF NOT EXISTS leaves(
        user_id INTEGER PRIMARY KEY, ref TEXT, ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
    con.execute("""CREATE TABLE IF NOT EXISTS wallets(
        user_id INTEGER PRIMARY KEY, balance INTEGER DEFAULT 0)""")
    con.execute("""CREATE TABLE IF NOT EXISTS transactions(
        id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, amount INTEGER, type TEXT, description TEXT, ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
    con.commit()
    con.close()

def get_join_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📢 عضویت در کانال", url=CHANNEL_LINK)],
        [InlineKeyboardButton("✅ عضو شدم، تایید کن", callback_data="check_join")]
    ])

# ---------- استارت و عضویت ----------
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

# ---------- منوی اصلی ----------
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

# ---------- فروشگاه ----------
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
    if query.data == "buy_1m":
        await query.edit_message_text("✅ در حال انتقال به درگاه پرداخت برای پلن ۱ ماهه...\n(در نسخه واقعی، فایل کانفیگ بعد از پرداخت ارسال می‌شود.)")
    elif query.data == "buy_2m":
        await query.edit_message_text("✅ در حال انتقال به درگاه پرداخت برای پلن ۲ ماهه...\n(در نسخه واقعی، فایل کانفیگ بعد از پرداخت ارسال می‌شود.)")

# ---------- کیف پول ----------
async def wallet_menu(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    uid = query.from_user.id
    
    con = sqlite3.connect(DB_PATH)
    con.execute("INSERT OR IGNORE INTO wallets(user_id, balance) VALUES(?, 0)", (uid,))
    balance = con.execute("SELECT balance FROM wallets WHERE user_id = ?", (uid,)).fetchone()[0]
    con.commit()
    con.close()
    
    keyboard = [
        [InlineKeyboardButton("➕ افزایش موجودی", callback_data="charge_wallet")],
        [InlineKeyboardButton("📜 تاریخچه تراکنش‌ها", callback_data="history")],
        [InlineKeyboardButton("🔙 بازگشت", callback_data="main_menu")]
    ]
    
    text = f"💳 **کیف پول شما**\n\n💰 موجودی فعلی: **{balance:,} تومان**"
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def charge_wallet(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    keyboard = [
        [InlineKeyboardButton("🔙 بازگشت", callback_data="wallet_menu")]
    ]
    
    text = (f"💳 **شارژ کیف پول**\n\n"
            f"لطفاً مبلغ مورد نظر را به شماره کارت زیر واریز کنید:\n\n"
            f"👤 به نام: **{CARD_NAME}**\n"
            f"💳 شماره کارت: `{CARD_NUMBER}`\n\n"
            f"پس از واریز، **تصویر فیش پرداختی** خود را به همراه **مبلغ واریزی** (به صورت عدد انگلیسی) در همین چت ارسال کنید.\n"
            f"مثال: عکس فیش + کپشن `200000`")
    
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

# ---------- تاریخچه کامل ----------
async def history(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    uid = query.from_user.id
    
    con = sqlite3.connect(DB_PATH)
    # تمام تراکنش‌ها بدون محدودیت
    rows = con.execute("SELECT amount, type, description, ts FROM transactions WHERE user_id = ? ORDER BY id DESC", (uid,)).fetchall()
    con.close()
    
    if not rows:
        await query.edit_message_text("📜 تاریخچه تراکنش‌های شما خالی است.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 بازگشت", callback_data="wallet_menu")]]))
        return
    
    txt = "📜 **تمام تراکنش‌های شما:**\n\n"
    for amount, t_type, desc, ts in rows:
        sign = "🟢 +" if t_type == "deposit" else "🔴 -"
        txt += f"{sign}{amount:,} تومان | {desc}\n"
        txt += f"📅 {ts[:16]}\n\n"
        
    # اگر تاریخچه خیلی طولانی بود، تلگرام ارور میده. برای اطمینان، پیام رو به بخش‌های 4000 کاراکتری تقسیم می‌کنیم.
    if len(txt) > 4000:
        txt = txt[:4000] + "\n\n...(نمایش بخشی از تراکنش‌ها)"
        
    await query.edit_message_text(txt, reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 بازگشت", callback_data="wallet_menu")]]), parse_mode="Markdown")

# ---------- دریافت فیش ----------
async def handle_receipt(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if update.message.photo:
        uid = update.effective_user.id
        caption = update.message.caption
        
        if not caption or not caption.isdigit():
            await update.message.reply_text("⚠️ لطفاً **مبلغ واریزی** را همراه با عکس (به صورت عدد انگلیسی) به عنوان کپشن ارسال کنید.\nمثال: `200000`", parse_mode="Markdown")
            return
            
        amount = int(caption)
        photo_id = update.message.photo[-1].file_id
        
        admin_text = f"💰 **فیش واریزی جدید**\n\n👤 کاربر: {update.effective_user.first_name}\n🆔 آیدی کاربر: `{uid}`\n💵 مبلغ ادعا شده: {amount:,} تومان"
        
        keyboard = [
            [InlineKeyboardButton("✅ تایید و شارژ", callback_data=f"approve_{uid}_{amount}")],
            [InlineKeyboardButton("❌ رد کردن", callback_data=f"reject_{uid}")]
        ]
        
        await ctx.bot.send_photo(chat_id=ADMIN_ID, photo=photo_id, caption=admin_text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
        await update.message.reply_text("✅ فیش شما برای بررسی ارسال شد. پس از تایید، کیف پول شما شارژ می‌شود.")

# ---------- تایید/رد توسط ادمین ----------
async def handle_admin_action(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    if query.from_user.id != ADMIN_ID: return
    
    data = query.data.split("_")
    action = data[0]
    
    if action == "approve":
        user_id = int(data[1])
        amount = int(data[2])
        
        con = sqlite3.connect(DB_PATH)
        con.execute("UPDATE wallets SET balance = balance + ? WHERE user_id = ?", (amount, user_id))
        con.execute("INSERT INTO transactions(user_id, amount, type, description) VALUES(?, ?, 'deposit', 'شارژ با کارت به کارت')", (user_id, amount))
        con.commit()
        con.close()
        
        await query.edit_message_caption(caption=f"✅ تایید شد. مبلغ {amount:,} تومان برای کاربر {user_id} شارژ شد.")
        try:
            await ctx.bot.send_message(chat_id=user_id, text=f"✅ کیف پول شما به مبلغ **{amount:,} تومان** شارژ شد.", parse_mode="Markdown")
        except: pass
        
    elif action == "reject":
        user_id = int(data[1])
        await query.edit_message_caption(caption="❌ فیش رد شد.")
        try:
            await ctx.bot.send_message(chat_id=user_id, text="❌ متاسفانه فیش واریزی شما تایید نشد. لطفاً با پشتیبانی تماس بگیرید.")
        except: pass

# ---------- هندلر دکمه‌ها ----------
async def button_handler(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    if query.data == "main_menu":
        await show_main_menu(update, ctx)
    elif query.data == "shop":
        await shop_menu(update, ctx)
    elif query.data in ["buy_1m", "buy_2m"]:
        await process_buy(update, ctx)
    elif query.data == "wallet_menu":
        await wallet_menu(update, ctx)
    elif query.data == "charge_wallet":
        await charge_wallet(update, ctx)
    elif query.data == "history":
        await history(update, ctx)

# ---------- درخواست تبادل ----------
async def handle_exchange_request(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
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
            
            await ctx.bot.send_message(
                chat_id=ADMIN_ID,
                text=f"📩 درخواست تبادل جدید:\nاز طرف: {update.effective_user.first_name}\nکانال: {channel}\nممبر: {members}\nآیدی کاربر: {update.effective_user.id}"
            )
            await update.message.reply_text("✅ درخواست شما برای ادمین ارسال شد.")
        except:
            await update.message.reply_text("❌ فرمت اشتباه است. مثال: @channel 500")

# ---------- آمار و لینک ----------
def get_stats_text():
    con = sqlite3.connect(DB_PATH)
    joins = con.execute("SELECT ref, COUNT(*) FROM joins GROUP BY ref").fetchall()
    leaves = con.execute("SELECT ref, COUNT(*) FROM leaves GROUP BY ref").fetchall()
    yesterday = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d %H:%M:%S')
    stable_members = con.execute("SELECT ref, COUNT(*) FROM joins WHERE ts < ? GROUP BY ref", (yesterday,)).fetchall()
    con.close()
    
    txt = "📊 **آمار کامل:**\n\n🟢 **کل عضویت‌ها:**\n"
    for r, c in joins: txt += f"  - {r}: {c} نفر\n"
    txt += "\n🔴 **کل خروجی‌ها:**\n"
    for r, c in leaves: txt += f"  - {r}: {c} نفر\n"
    txt += "\n💎 **ممبر ماندگار:**\n"
    for r, c in stable_members: txt += f"  - {r}: {c} نفر\n"
    return txt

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

# ---------- اجرای اصلی ----------
def main():
    init_db()
    threading.Thread(target=run_dummy_server, daemon=True).start()
    app = Application.builder().token(TOKEN).build()
    
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("link", get_link))
    app.add_handler(CommandHandler("stats", get_stats_command))
    
    app.add_handler(CallbackQueryHandler(check_join, pattern="check_join"))
    app.add_handler(CallbackQueryHandler(handle_admin_action, pattern="^(approve|reject)_"))
    app.add_handler(CallbackQueryHandler(button_handler))
    
    app.add_handler(MessageHandler(filters.PHOTO, handle_receipt))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_exchange_request))
    app.add_handler(ChatMemberHandler(track_chats, ChatMemberHandler.CHAT_MEMBER))
    
    print("ربات در حال اجراست...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
