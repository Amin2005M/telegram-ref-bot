import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from datetime import datetime, timedelta
import psycopg2
from psycopg2.extras import DictCursor
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, LinkPreviewOptions
from telegram.ext import Application, CommandHandler, ContextTypes, CallbackQueryHandler, ChatMemberHandler, MessageHandler, filters

TOKEN = os.environ.get("BOT_TOKEN")
DB_URI = os.environ.get("DATABASE_URL")

ADMIN_ID = 6177047553
CHANNEL_ID = "@configconconi"
CHANNEL_LINK = "https://t.me/configconconi"
CARD_NUMBER = "5859834675074416"
CARD_NAME = "محمدامین مداح"

WELCOME_IMAGE_URL = "https://raw.githubusercontent.com/Amin2005M/telegram-ref-bot/main/file_000000006eb881f49a25ef54c7f9ccde.png"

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
    cur.execute("""CREATE TABLE IF NOT EXISTS joins(user_id BIGINT PRIMARY KEY, ref TEXT, ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
    cur.execute("""CREATE TABLE IF NOT EXISTS leaves(user_id BIGINT PRIMARY KEY, ref TEXT, ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
    cur.execute("""CREATE TABLE IF NOT EXISTS wallets(user_id BIGINT PRIMARY KEY, balance INTEGER DEFAULT 0)""")
    cur.execute("""CREATE TABLE IF NOT EXISTS transactions(id SERIAL PRIMARY KEY, user_id BIGINT, amount INTEGER, type TEXT, description TEXT, ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
    cur.execute("""CREATE TABLE IF NOT EXISTS invites(inviter_id BIGINT, invited_id BIGINT PRIMARY KEY)""")
    cur.execute("""CREATE TABLE IF NOT EXISTS orders(id SERIAL PRIMARY KEY, user_id BIGINT, plan_name TEXT, amount INTEGER, status TEXT, ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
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

# ---------- تنظیمات ظاهری ----------
async def set_bot_appearance(bot):
    try:
        desc_text = (
            "این ربات چه می‌کند؟\n\n"
            "به ربات رسمی ما خوش آمدید! 🩸\n"
            "اینجا شروع یک خرید سریع، آسان و مطمئنه. ⚡\n\n"
            "🌐 سرویس موردنظرت رو انتخاب کن\n"
            "💳 پرداخت آسان با تأیید خودکار\n"
            "🚀 دریافت سریع سرویس پس از خرید\n\n"
            "برای شروع، روی دکمه «Start» بزنید."
        )
        await bot.set_my_description(
            description=desc_text,
            link_preview_options=LinkPreviewOptions(url=WELCOME_IMAGE_URL, prefer_large_media=True, show_above_text=True)
        )
    except Exception as e:
        print(f"Error setting bot appearance: {e}")

# ---------- منوها ----------
def get_join_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("عضویت در کانال", url=CHANNEL_LINK)],
        [InlineKeyboardButton("✅ عضو شدم", callback_data="check_join")]
    ])

async def show_main_menu(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    bot_username = (await ctx.bot.get_me()).username
    ref_link = f"https://t.me/{bot_username}?start=user_{update.effective_user.id}"
    keyboard = [
        [InlineKeyboardButton("خرید کانفیگ", callback_data="shop")],
        [InlineKeyboardButton("کیف پول", callback_data="wallet_menu")],
        [InlineKeyboardButton("🎁 دعوت دوستان", callback_data="invite_menu")],
    ]
    if update.effective_user.id == ADMIN_ID:
        keyboard.append([InlineKeyboardButton("پنل مدیریت", callback_data="admin_panel")])
    text = "خوش اومدی دوست من🙂:"
    if update.message:
        await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard))
    else:
        await update.callback_query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))

# ---------- استارت و عضویت ----------
async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    ref = ctx.args[0] if ctx.args else "direct"
    ctx.user_data['ref'] = ref
    
    if ref.startswith("user_"):
        try:
            inviter_id = int(ref.split("_")[1])
            if inviter_id != uid:
                con = get_db()
                cur = con.cursor()
                cur.execute("INSERT INTO invites (inviter_id, invited_id) VALUES (%s, %s) ON CONFLICT (invited_id) DO NOTHING", (inviter_id, uid))
                con.commit()
                cur.close()
                con.close()
        except: pass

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
            await show_main_menu(update, ctx)
            return
    except Exception: pass
    await update.message.reply_text(f" \n عضو شو و پولدارم کن.\nمنبع ورود: {ref}", reply_markup=get_join_keyboard())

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
            await query.edit_message_text(" عضویت شما تایید شد.")
            await show_main_menu(update, ctx)
        else:
            await query.answer("❌ببخشیدا ولی عضو کانال نیستی!", show_alert=True)
    except Exception:
        await query.answer("خطا در بررسی. مطمئن شوید ربات ادمین است.", show_alert=True)

# ---------- کیف پول ----------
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
    text = f"💳 **شارژ کیف پول**\n\nلطفاً مبلغ مورد نظر را به شماره کارت زیر واریز کنید:\n\n👤 به نام: **{CARD_NAME}**\n💳 شماره کارت: `{CARD_NUMBER}`\n\nپس از واریز، **تصویر فیش پرداختی** خود را در همین چت ارسال کنید"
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
        await query.edit_message_text("ما که تراکنشی ازت ندیدیم.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 بازگشت", callback_data="wallet_menu")]]))
        return
    txt = "📜 **تمام تراکنش‌های شما:**\n\n"
    for row in rows:
        sign = "🟢 +" if row['type'] == "deposit" else "🔴 -"
        txt += f"{sign}{row['amount']:,} تومان | {row['description']}\n📅 {row['ts'].strftime('%Y-%m-%d %H:%M')}\n\n"
    await query.edit_message_text(txt[:4000], reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 بازگشت", callback_data="wallet_menu")]]), parse_mode="Markdown")

# ---------- دعوت ----------
async def invite_menu(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    uid = query.from_user.id
    bot_username = (await ctx.bot.get_me()).username
    ref_link = f"https://t.me/{bot_username}?start=user_{uid}"
    con = get_db()
    cur = con.cursor()
    cur.execute("SELECT COUNT(*) FROM invites WHERE inviter_id = %s", (uid,))
    count = cur.fetchone()[0]
    cur.close()
    con.close()
    text = f"🎁 **دعوت از دوستان**\n\nبا ارسال لینک زیر به دوستانتان، آن‌ها را به ربات دعوت کنید:\n`{ref_link}`\n\n👥 **تعداد افرادی که دعوت کرده‌اید:**\n**{count} نفر**"
    keyboard = [
        [InlineKeyboardButton("🔗 اشتراک‌گذاری لینک", url=f"https://t.me/share/url?url={ref_link}&text=به ربات ما بپیوندید!")],
        [InlineKeyboardButton("🔙 بازگشت", callback_data="main_menu")]
    ]
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

# ---------- فروشگاه ----------
async def shop_menu(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    keyboard = [
        [InlineKeyboardButton("۱ ماهه ۴۴,۰۰۰ تومان", callback_data="plan_1")],
        [InlineKeyboardButton("۲ ماهه ۸۰,۰۰۰ تومان", callback_data="plan_2")],
        [InlineKeyboardButton("۳ ماهه ۱۱۰,۰۰۰ تومان", callback_data="plan_3")],
        [InlineKeyboardButton("۴ ماهه ۱۴۰,۰۰۰ تومان", callback_data="plan_4")],
        [InlineKeyboardButton("۵ ماهه ۱۷۰,۰۰۰ تومان", callback_data="plan_5")],
        [InlineKeyboardButton("۶ ماهه ۲۰۰,۰۰۰ تومان", callback_data="plan_6")],
        [InlineKeyboardButton("۷ ماهه ۲۳۰,۰۰۰ تومان", callback_data="plan_7")],
        [InlineKeyboardButton("🔙 بازگشت", callback_data="main_menu")]
    ]
    await query.edit_message_text("🛒 لطفاً پلن مورد نظر را انتخاب کنید:", reply_markup=InlineKeyboardMarkup(keyboard))

async def plan_selected(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    prices = {"plan_1": 44000, "plan_2": 80000, "plan_3": 110000, "plan_4": 140000, "plan_5": 170000, "plan_6": 200000, "plan_7": 230000}
    plan_names = {"plan_1": "۱ ماهه", "plan_2": "۲ ماهه", "plan_3": "۳ ماهه", "plan_4": "۴ ماهه", "plan_5": "۵ ماهه", "plan_6": "۶ ماهه", "plan_7": "۷ ماهه"}
    amount = prices.get(data, 0)
    plan_name = plan_names.get(data, "")
    ctx.user_data['selected_plan'] = plan_name
    ctx.user_data['selected_amount'] = amount
    keyboard = [
        [InlineKeyboardButton("💳 پرداخت با کیف پول", callback_data=f"pay_wallet_{amount}_{plan_name}")],
        [InlineKeyboardButton("🏦 پرداخت کارت به کارت", callback_data="pay_card")],
        [InlineKeyboardButton("🔙 بازگشت", callback_data="shop")]
    ]
    await query.edit_message_text(f"شما پلن **{plan_name}** با مبلغ {amount:,} تومان را انتخاب کردید.\nروش پرداخت را انتخاب کنید:", reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def pay_with_wallet(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    parts = query.data.split("_")
    amount = int(parts[2])
    plan_name = parts[3]
    uid = query.from_user.id
    con = get_db()
    cur = con.cursor()
    cur.execute("SELECT balance FROM wallets WHERE user_id = %s", (uid,))
    res = cur.fetchone()
    balance = res[0] if res else 0
    if balance >= amount:
        cur.execute("UPDATE wallets SET balance = balance - %s WHERE user_id = %s", (amount, uid))
        cur.execute("INSERT INTO transactions (user_id, amount, type, description) VALUES (%s, %s, 'withdraw', %s)", (uid, amount, f'خرید کانفیگ {plan_name}'))
        con.commit()
        await query.edit_message_text("✅ پرداخت از کیف پول با موفقیت انجام شد! لطفاً برای دریافت کانفیگ با پشتیبانی در ارتباط باشید.")
    else:
        await query.answer(f"❌ موجودی کیف پول شما کافی نیست. (موجودی شما: {balance:,})", show_alert=True)
    cur.close()
    con.close()

async def pay_card(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    plan_name = ctx.user_data.get('selected_plan', 'نامشخص')
    amount = ctx.user_data.get('selected_amount', 0)
    text = f"🏦 **پرداخت کارت به کارت برای پلن {plan_name}**\n\nلطفاً مبلغ **{amount:,} تومان** را به شماره کارت زیر واریز کنید:\n\n👤 به نام: **{CARD_NAME}**\n💳 شماره کارت: `{CARD_NUMBER}`\n\nپس از واریز، **تصویر فیش پرداختی** خود را در همین چت ارسال کنید."
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 بازگشت", callback_data="shop")]]), parse_mode="Markdown")

# ---------- فیش‌ها و تایید ----------
async def handle_receipt(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if update.message.photo:
        uid = update.effective_user.id
        photo_id = update.message.photo[-1].file_id
        plan_name = ctx.user_data.get('selected_plan')
        amount = ctx.user_data.get('selected_amount')
        
        if plan_name and amount:
            admin_text = f"💰 **فیش خرید پلن جدید**\n\n👤 کاربر: {update.effective_user.first_name}\n🆔 `{uid}`\n📦 پلن درخواستی: **{plan_name}**\n💵 مبلغ: **{amount:,} تومان**"
            keyboard = [[InlineKeyboardButton("✅ تایید و ارسال کانفیگ", callback_data=f"approve_order_{uid}_{amount}_{plan_name}")], [InlineKeyboardButton("❌ رد کردن", callback_data=f"reject_{uid}")]]
            await ctx.bot.send_photo(chat_id=ADMIN_ID, photo=photo_id, caption=admin_text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
            await update.message.reply_text("✅ فیش شما برای بررسی ارسال شد. پس از تایید، کانفیگ برای شما ارسال می‌شود.")
            ctx.user_data['selected_plan'] = None
            ctx.user_data['selected_amount'] = None
        else:
            caption = update.message.caption
            if not caption or not caption.isdigit():
                await update.message.reply_text("⚠️ لطفاً فیش پرداخت را با مبلغ (عدد انگلیسی) به عنوان کپشن ارسال کنید.", parse_mode="Markdown")
                return
            amount = int(caption)
            admin_text = f"💰 **فیش شارژ کیف پول**\n👤 کاربر: {update.effective_user.first_name}\n🆔 `{uid}`\n💵 مبلغ: {amount:,} تومان"
            keyboard = [[InlineKeyboardButton("✅ تایید شارژ", callback_data=f"approve_wallet_{uid}_{amount}")], [InlineKeyboardButton("❌ رد", callback_data=f"reject_{uid}")]]
            await ctx.bot.send_photo(chat_id=ADMIN_ID, photo=photo_id, caption=admin_text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
            await update.message.reply_text("✅ فیش شما برای بررسی ارسال شد.")

async def handle_admin_action(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if query.from_user.id != ADMIN_ID: return
    data = query.data.split("_")
    
    if data[0] == "approve" and data[1] == "wallet":
        user_id, amount = int(data[2]), int(data[3])
        con = get_db()
        cur = con.cursor()
        cur.execute("UPDATE wallets SET balance = balance + %s WHERE user_id = %s", (amount, user_id))
        cur.execute("INSERT INTO transactions (user_id, amount, type, description) VALUES (%s, %s, 'deposit', 'شارژ با کارت به کارت')", (user_id, amount))
        con.commit()
        cur.close()
        con.close()
        await query.edit_message_caption(caption=f"✅ تایید شد. کیف پول کاربر {user_id} به مبلغ {amount:,} تومان شارژ شد.")
        try: await ctx.bot.send_message(chat_id=user_id, text=f"✅ کیف پول شما به مبلغ **{amount:,} تومان** شارژ شد.", parse_mode="Markdown")
        except: pass
        
    elif data[0] == "approve" and data[1] == "order":
        user_id = int(data[2])
        amount = int(data[3])
        plan_name = data[4]
        con = get_db()
        cur = con.cursor()
        cur.execute("INSERT INTO orders (user_id, plan_name, amount, status) VALUES (%s, %s, %s, 'approved')", (user_id, plan_name, amount))
        con.commit()
        cur.close()
        con.close()
        await query.edit_message_caption(caption=f"✅ سفارش تایید شد. (کاربر: {user_id} | پلن: {plan_name})")
        try: await ctx.bot.send_message(chat_id=user_id, text=f"✅ **پرداخت شما تایید شد!**\n\nپلن: **{plan_name}**\nمبلغ: {amount:,} تومان\n\nکانفیگ شما در اسرع وقت توسط پشتیبانی برای شما ارسال می‌شود.", parse_mode="Markdown")
        except: pass
        
    elif data[0] == "reject":
        user_id = int(data[1])
        await query.edit_message_caption(caption="😒 فیش رد شد.")
        try: await ctx.bot.send_message(chat_id=user_id, text="❌ متاسفانه فیش پرداختی شما تایید نشد. لطفاً با پشتیبانی تماس بگیرید.")
        except: pass

# ---------- پنل ادمین (اصلاح شده) ----------
async def admin_panel(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if query.from_user.id != ADMIN_ID: return
    keyboard = [
        [InlineKeyboardButton("📊 آمار کانال‌ها", callback_data="admin_stats")],
        [InlineKeyboardButton("👥 آمار کل کاربران", callback_data="admin_total_users")],
        [InlineKeyboardButton("✉️ ارسال پیام همگانی", callback_data="admin_broadcast")],
        [InlineKeyboardButton("🔙 بازگشت", callback_data="main_menu")]
    ]
    await query.edit_message_text("👑 **پنل مدیریت:**", reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def admin_stats(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if query.from_user.id != ADMIN_ID: return
    con = get_db()
    cur = con.cursor()
    cur.execute("SELECT ref, COUNT(*) FROM joins GROUP BY ref")
    joins = cur.fetchall()
    cur.execute("SELECT ref, COUNT(*) FROM leaves GROUP BY ref")
    leaves = cur.fetchall()
    cur.close()
    con.close()
    
    txt = "📊 **آمار تبادل کانال‌ها:**\n\n🟢 **کل عضویت‌ها:**\n"
    for j in joins:
        txt += f"  - {j[0]}: {j[1]} نفر\n"
    
    txt += "\n🔴 **کل خروجی‌ها:**\n"
    for l in leaves:
        txt += f"  - {l[0]}: {l[1]} نفر\n"
        
    await query.edit_message_text(txt[:4000], reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 بازگشت", callback_data="admin_panel")]]), parse_mode="Markdown")

async def admin_total_users(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if query.from_user.id != ADMIN_ID: return
    con = get_db()
    cur = con.cursor()
    cur.execute("SELECT COUNT(*) FROM joins")
    total = cur.fetchone()[0]
    cur.close()
    con.close()
    await query.edit_message_text(f"👥 **تعداد کل کاربران:**\n\n**{total} نفر**", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 بازگشت", callback_data="admin_panel")]]), parse_mode="Markdown")

async def admin_broadcast_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if query.from_user.id != ADMIN_ID: return
    ctx.user_data['broadcast_mode'] = True
    await query.edit_message_text("✉️ لطفاً **متن پیام همگانی** خود را ارسال کنید.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 لغو", callback_data="admin_panel")]]))

async def handle_broadcast_text(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if ctx.user_data.get('broadcast_mode') and update.effective_user.id == ADMIN_ID:
        ctx.user_data['broadcast_mode'] = False
        text = update.message.text
        con = get_db()
        cur = con.cursor()
        cur.execute("SELECT user_id FROM joins")
        users = cur.fetchall()
        cur.close()
        con.close()
        
        success = 0
        await update.message.reply_text(f"⏳ در حال ارسال پیام به {len(users)} کاربر...")
        for user_row in users:
            try:
                await ctx.bot.send_message(chat_id=user_row[0], text=text)
                success += 1
            except: 
                pass
        await update.message.reply_text(f"✅ پیام همگانی برای {success} کاربر ارسال شد.")

# ---------- هندلر دکمه‌ها ----------
async def button_handler(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    
    if data == "main_menu": await show_main_menu(update, ctx)
    elif data == "shop": await shop_menu(update, ctx)
    elif data in ["plan_1", "plan_2", "plan_3", "plan_4", "plan_5", "plan_6", "plan_7"]: await plan_selected(update, ctx)
    elif data.startswith("pay_wallet_"): await pay_with_wallet(update, ctx)
    elif data == "pay_card": await pay_card(update, ctx)
    elif data == "wallet_menu": await wallet_menu(update, ctx)
    elif data == "charge_wallet": await charge_wallet(update, ctx)
    elif data == "history": await history(update, ctx)
    elif data == "invite_menu": await invite_menu(update, ctx)
    elif data == "admin_panel": await admin_panel(update, ctx)
    elif data == "admin_stats": await admin_stats(update, ctx)
    elif data == "admin_total_users": await admin_total_users(update, ctx)
    elif data == "admin_broadcast": await admin_broadcast_start(update, ctx)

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
            try: await ctx.bot.send_message(chat_id=user_id, text=" میدونم دستت خورد لفت دادی، برگرد🌻🙂 ", reply_markup=get_join_keyboard())
            except: pass

# ---------- اجرای اصلی ----------
def main():
    if not DB_URI: return
    init_db()
    threading.Thread(target=run_dummy_server, daemon=True).start()
    threading.Thread(target=keep_db_alive, daemon=True).start()
    app = Application.builder().token(TOKEN).post_init(set_bot_appearance).build()
    
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(check_join, pattern="check_join"))
    app.add_handler(CallbackQueryHandler(handle_admin_action, pattern="^(approve|reject)_"))
    app.add_handler(CallbackQueryHandler(button_handler))
    app.add_handler(MessageHandler(filters.PHOTO, handle_receipt))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_broadcast_text))
    app.add_handler(ChatMemberHandler(track_chats, ChatMemberHandler.CHAT_MEMBER))
    
    print("ربات در حال اجراست...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
