import logging
import json
import os
from datetime import time
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

# ─── تنظیمات ───────────────────────────────────────────────────────────────────
BOT_TOKEN = "8763270571:AAFGL107h1WOG53mtqhgvHyCR2svHFaT_4k"   # توکن بات از @BotFather
SEND_HOUR = 8                        # ساعت ارسال روزانه (۰ تا ۲۳)
SEND_MINUTE = 0                      # دقیقه ارسال روزانه
DATA_FILE = "data.json"              # فایل ذخیره اطلاعات
# ───────────────────────────────────────────────────────────────────────────────

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)


# ─── مدیریت داده ───────────────────────────────────────────────────────────────
def load_data() -> dict:
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r") as f:
            return json.load(f)
    return {}


def save_data(data: dict):
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


# ─── هندلرها ───────────────────────────────────────────────────────────────────
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 سلام! به بات ارسال روزانه عکس خوش اومدی!\n\n"
        "📌 *راهنما:*\n"
        "1️⃣ یه عکس برام بفرست\n"
        "2️⃣ آیدی‌های مخاطبان رو بفرست (هر آیدی در یه خط یا با کاما جدا کن)\n"
        "   مثال: `@user1, @user2` یا شناسه عددی مثل `123456789`\n"
        "3️⃣ عکس هر روز ساعت " + f"{SEND_HOUR:02d}:{SEND_MINUTE:02d}" + " براشون ارسال می‌شه!\n\n"
        "📋 دستورات:\n"
        "/status - وضعیت فعلی\n"
        "/stop - توقف ارسال روزانه\n"
        "/list - لیست مخاطبان",
        parse_mode="Markdown",
    )


async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """دریافت عکس از کاربر"""
    user_id = str(update.effective_user.id)
    photo = update.message.photo[-1]  # بهترین کیفیت

    # ذخیره file_id عکس
    context.user_data["pending_photo"] = photo.file_id
    context.user_data["state"] = "waiting_for_ids"

    await update.message.reply_text(
        "✅ عکس دریافت شد!\n\n"
        "👥 حالا آیدی‌های مخاطبان رو بفرست.\n"
        "هر آیدی در یه خط یا با کاما جدا کن:\n\n"
        "مثال:\n"
        "`@username1`\n"
        "`@username2`\n"
        "`123456789`\n\n"
        "💡 کاربر باید اول بات رو استارت کرده باشه تا پیام بتونه دریافت کنه.",
        parse_mode="Markdown",
    )


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """دریافت آیدی‌ها"""
    user_id = str(update.effective_user.id)
    state = context.user_data.get("state")

    if state != "waiting_for_ids":
        await update.message.reply_text(
            "📸 اول یه عکس برام بفرست!"
        )
        return

    # پردازش آیدی‌ها
    raw = update.message.text.replace("\n", ",")
    ids_raw = [i.strip() for i in raw.split(",") if i.strip()]

    if not ids_raw:
        await update.message.reply_text("❌ آیدی معتبری پیدا نکردم. دوباره تلاش کن.")
        return

    # ذخیره اطلاعات
    data = load_data()
    data[user_id] = {
        "photo_id": context.user_data["pending_photo"],
        "recipients": ids_raw,
        "active": True,
    }
    save_data(data)

    # پاک‌کردن state
    context.user_data.clear()

    keyboard = [[InlineKeyboardButton("🔴 توقف ارسال", callback_data="stop")]]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await update.message.reply_text(
        f"🎉 *تنظیمات ذخیره شد!*\n\n"
        f"📷 عکس: ✅\n"
        f"👥 مخاطبان: {len(ids_raw)} نفر\n"
        f"⏰ زمان ارسال: هر روز ساعت {SEND_HOUR:02d}:{SEND_MINUTE:02d}\n\n"
        f"آیدی‌ها:\n" + "\n".join(f"• `{i}`" for i in ids_raw),
        parse_mode="Markdown",
        reply_markup=reply_markup,
    )


async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = str(update.effective_user.id)
    data = load_data()

    if user_id not in data:
        await update.message.reply_text("❌ هنوز هیچ تنظیماتی نداری. یه عکس بفرست!")
        return

    info = data[user_id]
    status_text = "✅ فعال" if info.get("active") else "🔴 متوقف"
    recipients = info.get("recipients", [])

    await update.message.reply_text(
        f"📊 *وضعیت:* {status_text}\n"
        f"👥 تعداد مخاطبان: {len(recipients)}\n"
        f"⏰ زمان ارسال: هر روز {SEND_HOUR:02d}:{SEND_MINUTE:02d}",
        parse_mode="Markdown",
    )


async def list_recipients(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = str(update.effective_user.id)
    data = load_data()

    if user_id not in data:
        await update.message.reply_text("❌ هنوز مخاطبی ثبت نشده.")
        return

    recipients = data[user_id].get("recipients", [])
    if not recipients:
        await update.message.reply_text("لیست مخاطبان خالیه.")
        return

    await update.message.reply_text(
        "👥 *لیست مخاطبان:*\n" + "\n".join(f"• `{r}`" for r in recipients),
        parse_mode="Markdown",
    )


async def stop_sending(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = str(update.effective_user.id)
    data = load_data()

    if user_id in data:
        data[user_id]["active"] = False
        save_data(data)
        await update.message.reply_text("🔴 ارسال روزانه متوقف شد.")
    else:
        await update.message.reply_text("❌ تنظیماتی پیدا نشد.")


async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = str(query.from_user.id)

    if query.data == "stop":
        data = load_data()
        if user_id in data:
            data[user_id]["active"] = False
            save_data(data)
        await query.edit_message_text("🔴 ارسال روزانه متوقف شد.")


# ─── ارسال روزانه ──────────────────────────────────────────────────────────────
async def daily_send(context: ContextTypes.DEFAULT_TYPE):
    """این تابع هر روز اجرا می‌شه"""
    data = load_data()
    logger.info(f"Daily send started — {len(data)} user(s) in data")

    for user_id, info in data.items():
        if not info.get("active"):
            continue

        photo_id = info.get("photo_id")
        recipients = info.get("recipients", [])

        success, fail = 0, 0
        for recipient in recipients:
            try:
                # تبدیل آیدی عددی
                chat_id = int(recipient) if recipient.lstrip("-").isdigit() else recipient
                await context.bot.send_photo(
                    chat_id=chat_id,
                    photo=photo_id,
                    caption="📸 عکس روزانه شما!",
                )
                success += 1
            except Exception as e:
                logger.warning(f"Failed to send to {recipient}: {e}")
                fail += 1

        # اطلاع به صاحب بات
        try:
            await context.bot.send_message(
                chat_id=int(user_id),
                text=f"📬 ارسال روزانه انجام شد:\n✅ موفق: {success}\n❌ ناموفق: {fail}",
            )
        except Exception as e:
            logger.warning(f"Could not notify owner {user_id}: {e}")


# ─── اجرا ──────────────────────────────────────────────────────────────────────
def main():
    app = Application.builder().token(BOT_TOKEN).build()

    # هندلرها
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(CommandHandler("stop", stop_sending))
    app.add_handler(CommandHandler("list", list_recipients))
    app.add_handler(CallbackQueryHandler(button_callback))
    app.add_handler(MessageHandler(filters.PHOTO, handle_photo))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

    # زمان‌بندی ارسال روزانه
    job_queue = app.job_queue
    job_queue.run_daily(
        daily_send,
        time=time(hour=SEND_HOUR, minute=SEND_MINUTE),
    )

    logger.info(f"Bot started! Daily send at {SEND_HOUR:02d}:{SEND_MINUTE:02d}")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
