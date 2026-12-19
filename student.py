import re
from datetime import datetime
from telegram import (
    Update,
    ReplyKeyboardMarkup,
    KeyboardButton,
    InlineKeyboardMarkup,
    InlineKeyboardButton
)
from telegram.ext import (
    ContextTypes,
    ConversationHandler,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    filters
)

from config import ADMIN_IDS
import database as db

# Registration states
REG_FULL_NAME, REG_PHONE, REG_DEPT, REG_YEAR = range(4)

# Payment states
PAY_MONTH, PAY_AMOUNT, PAY_SCREENSHOT = range(4, 7)

ETHIOPIAN_MONTHS = [
    "መስከረም", "ጥቅምት", "ህዳር", "ታህሳስ", "ጥር", "የካቲት",
    "መጋቢት", "ሚያዝያ", "ግንቦት", "ሰኔ", "ሐምሌ", "ነሐሴ"
]


def get_student_main_keyboard(student_registered: bool = False, is_admin: bool = False):
    if is_admin:
        keyboard = [
            [KeyboardButton("💰 ድጋፍ ለመክፈል"), KeyboardButton("📋 የክፍያ ታሪክ")],
            [KeyboardButton("🏦 የባንክ ሂሳብ"), KeyboardButton("👤 የኔ መገለጫ")],
            [KeyboardButton("📢 የጀመዓችን ቻናሎች"), KeyboardButton("❓ እገዛ")],
            [KeyboardButton("⚙️ የአድሚን ፓነል")]
        ]
        return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

    if not student_registered:
        keyboard = [
            [KeyboardButton("📝 ተመዝገብ"), KeyboardButton("📢 የጀመዓችን ቻናሎች")],
            [KeyboardButton("❓ እገዛ")]
        ]
        return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

    keyboard = [
        [KeyboardButton("💰 ድጋፍ ለመክፈል"), KeyboardButton("📋 የክፍያ ታሪክ")],
        [KeyboardButton("🏦 የባንክ ሂሳብ"), KeyboardButton("👤 የኔ መገለጫ")],
        [KeyboardButton("📢 የጀመዓችን ቻናሎች"), KeyboardButton("❓ እገዛ")]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    user_id = update.effective_user.id
    is_admin = user_id in ADMIN_IDS
    student = db.get_student_by_telegram_id(user_id)
    is_registered = student is not None

    welcome_msg = (
        "🕌 **አሰላሙ ዓለይኩም ወራሕመቱልላሂ ወበረካቱህ!**\n\n"
        "ወደ **አል-አቅሷ መስጂድ** ወርሃዊ የድጋፍ ማሰባሰቢያ ቦት በሰላም መጡ።\n\n"
        "በዚህ ቦት የሚከተሉትን አገልግሎቶች ማግኘት ይችላሉ፦\n"
        "• 📝 የተማሪነት ምዝገባ\n"
        "• 💰 ወርሃዊ የመስጂድ ድጋፍ ክፍያ መላክ\n"
        "• 📸 የክፍያ ማረጋገጫ (ስክሪንሾት) መስቀል\n"
        "• 📋 የክፍያ ታሪክ መከታተል\n"
        "• 🏦 የባንክ ሂሳብ መረጃዎችን ማየት\n\n"
    )

    if is_registered:
        welcome_msg += f"እንኳን ደህና መጡ **{student['full_name']}**! እባክዎ ከታች ያሉትን ቁልፎች በመጠቀም አገልግሎቱን ያግኙ።"
    else:
        welcome_msg += "ለመመዝገብ እባክዎ ከታች የሚገኘውን **📝 ተመዝገብ** የሚለውን ቁልፍ ወይም **/register** ይጫኑ።"

    await update.message.reply_text(
        welcome_msg,
        parse_mode="Markdown",
        reply_markup=get_student_main_keyboard(student_registered=is_registered, is_admin=is_admin)
    )


async def register_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    telegram_id = update.effective_user.id
    student = db.get_student_by_telegram_id(telegram_id)

    if student:
        await update.message.reply_text(
            f"✅ **እርስዎ ቀድመው ተመዝግበዋል።**\n\n"
            f"👤 **ስም:** {student['full_name']}\n"
            f"📱 **ስልክ:** {student['phone']}\n\n"
            "መረጃዎን መቀየር ከፈለጉ እንደገና ለመመዝገብ ሙሉ ስምዎን ያስገቡ ወይም ለማቋረጥ /cancel ይጫኑ።",
            parse_mode="Markdown"
        )

    await update.message.reply_text(
        "📝 **የተማሪ ምዝገባ** (ደረጃ 1/4)\n\n"
        "እባክዎ ሙሉ ስምዎን (ሦስት ስም) ያስገቡ፦",
        parse_mode="Markdown"
    )

    return REG_FULL_NAME


async def reg_get_full_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    full_name = update.message.text.strip()

    if len(full_name.split()) < 2:
        await update.message.reply_text(
            "⚠️ እባክዎ ቢያንስ የአባት ስም ጨምረው ሙሉ ስምዎን ያስገቡ።"
        )
        return REG_FULL_NAME

    context.user_data["reg_full_name"] = full_name

    await update.message.reply_text(
        "📱 **የተማሪ ምዝገባ** (ደረጃ 2/4)\n\n"
        "እባክዎ ስልክ ቁጥርዎን ያስገቡ (ምሳሌ፦ `0911223344`):",
        parse_mode="Markdown"
    )

    return REG_PHONE


async def reg_get_phone(update: Update, context: ContextTypes.DEFAULT_TYPE):
    phone = update.message.text.strip()
    digits = re.sub(r"\D", "", phone)

    if not (9 <= len(digits) <= 13):
        await update.message.reply_text(
            "⚠️ እባክዎ ትክክለኛ የኢትዮጵያ ስልክ ቁጥር ያስገቡ (ምሳሌ፦ `0911223344`):",
            parse_mode="Markdown"
        )
        return REG_PHONE

    context.user_data["reg_phone"] = phone

    await update.message.reply_text(
        "📚 **የተማሪ ምዝገባ** (ደረጃ 3/4)\n\n"
        "እባክዎ የትምህርት ክፍልዎን/ዲፓርትመንትዎን ያስገቡ (ለመተው **pass** ወይም **-** ይበሉ)፦",
        parse_mode="Markdown"
    )

    return REG_DEPT


async def reg_get_dept(update: Update, context: ContextTypes.DEFAULT_TYPE):
    dept = update.message.text.strip()
    if dept.lower() in ["pass", "-", "skip", "የለም"]:
        dept = ""
    context.user_data["reg_dept"] = dept

    await update.message.reply_text(
        "🎓 **የተማሪ ምዝገባ** (ደረጃ 4/4)\n\n"
        "እባክዎ የትምህርት ዓመትዎን ያስገቡ (ምሳሌ፦ `1ኛ ዓመት`፣ `2ኛ ዓመት`፣ ወይም ለመተው **pass** ይበሉ)፦",
        parse_mode="Markdown"
    )

    return REG_YEAR


async def reg_get_year(update: Update, context: ContextTypes.DEFAULT_TYPE):
    year_val = update.message.text.strip()
    if year_val.lower() in ["pass", "-", "skip", "የለም"]:
        year_val = ""

    telegram_id = update.effective_user.id
    full_name = context.user_data.get("reg_full_name")
    phone = context.user_data.get("reg_phone")
    dept = context.user_data.get("reg_dept", "")

    db.add_student(
        telegram_id=telegram_id,
        full_name=full_name,
        phone=phone,
        department=dept,
        year=year_val
    )

    is_admin = telegram_id in ADMIN_IDS
    await update.message.reply_text(
        "🎉 **ምዝገባዎ በተሳካ ሁኔታ ተጠናቋል!**\n\n"
        f"👤 **ሙሉ ስም:** {full_name}\n"
        f"📱 **ስልክ ቁጥር:** {phone}\n"
        f"📚 **ዲፓርትመንት:** {dept if dept else 'አልተገለጸም'}\n"
        f"🎓 **ዓመት:** {year_val if year_val else 'አልተገለጸም'}\n\n"
        "በአል-አቅሷ መስጂድ የድጋፍ ስርዓት ስለተመዘገቡ እናመሰግናለን።\n"
        "አላህ መልካም ምንዳችሁን ይክፈላችሁ! 🤲",
        parse_mode="Markdown",
        reply_markup=get_student_main_keyboard(student_registered=True, is_admin=is_admin)
    )

    # Notify Admins about new student registration
    admin_notice = (
        "👤 **አዲስ ተማሪ ተመዝግቧል!**\n\n"
        f"• **ስም:** {full_name}\n"
        f"• **ስልክ:** `{phone}`\n"
        f"• **ዲፓርትመንት:** {dept if dept else 'አልተገለጸም'}\n"
        f"• **ዓመት:** {year_val if year_val else 'አልተገለጸም'}\n"
        f"• **ቀን:** {db.get_ethiopia_now().strftime('%Y-%m-%d %H:%M')}"
    )

    for admin_id in ADMIN_IDS:
        try:
            await context.bot.send_message(
                chat_id=admin_id,
                text=admin_notice,
                parse_mode="Markdown"
            )
        except Exception as e:
            print(f"Failed to notify admin {admin_id} about new registration: {e}")

    context.user_data.clear()
    return ConversationHandler.END


async def cancel_registration(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    user_id = update.effective_user.id
    is_admin = user_id in ADMIN_IDS
    student = db.get_student_by_telegram_id(user_id)
    is_registered = student is not None
    await update.message.reply_text(
        "❌ ምዝገባው ተቋርጧል።\nእንደገና ለመመዝገብ /register ወይም 📝 ተመዝገብ የሚለውን ይጫኑ።",
        reply_markup=get_student_main_keyboard(student_registered=is_registered, is_admin=is_admin)
    )
    return ConversationHandler.END


# --- Payment Flow ---

async def pay_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    telegram_id = update.effective_user.id
    student = db.get_student_by_telegram_id(telegram_id)
    is_admin = telegram_id in ADMIN_IDS

    if not student:
        await update.message.reply_text(
            "⚠️ **ክፍያ ለመክፈል አስቀድመው መመዝገብ አለብዎት!**\n\n"
            "እባክዎ መጀመሪያ **📝 ተመዝገብ** የሚለውን ቁልፍ በመጫን ወይም በ **/register** ይመዝገቡ።",
            parse_mode="Markdown",
            reply_markup=get_student_main_keyboard(student_registered=False, is_admin=is_admin)
        )
        return ConversationHandler.END

    from reminders import get_ethiopian_date
    curr_day, curr_month, curr_year, curr_month_name = get_ethiopian_date()

    context.user_data["pay_year"] = curr_year

    # Build inline keyboard for Ethiopian months, highlighting current month with star
    keyboard = []
    row = []
    for idx, month_name in enumerate(ETHIOPIAN_MONTHS, start=1):
        label = f"⭐ {idx}. {month_name}" if idx == curr_month else f"{idx}. {month_name}"
        row.append(InlineKeyboardButton(label, callback_data=f"select_month_{idx}"))
        if len(row) == 3:
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)

    await update.message.reply_text(
        "💰 **ወርሃዊ የመስጂድ ድጋፍ ክፍያ**\n\n"
        f"📅 **የዛሬ ቀን፦** {curr_month_name} {curr_day} ቀን {curr_year} ዓ.ም.\n\n"
        "እባክዎ ክፍያ የሚፈጽሙበትን ወር ይምረጡ፦",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

    return PAY_MONTH


async def pay_month_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    month_str = query.data.replace("select_month_", "")
    month_idx = int(month_str)
    month_name = ETHIOPIAN_MONTHS[month_idx - 1]

    context.user_data["pay_month"] = month_idx
    context.user_data["pay_month_name"] = month_name

    default_amount = db.get_setting("monthly_amount", "100")

    keyboard = [
        [
            InlineKeyboardButton(f"50 ብር", callback_data="amt_50"),
            InlineKeyboardButton(f"100 ብር", callback_data="amt_100"),
            InlineKeyboardButton(f"200 ብር", callback_data="amt_200")
        ],
        [
            InlineKeyboardButton(f"500 ብር", callback_data="amt_500"),
            InlineKeyboardButton(f"1000 ብር", callback_data="amt_1000")
        ]
    ]

    await query.edit_message_text(
        f"📅 **የተመረጠው ወር:** {month_name}\n\n"
        f"እባክዎ የክፍያውን መጠን በብር ይምረጡ ወይም በመልእክት ይጻፉ (ነባሪ፡ {default_amount} ብር)፦",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

    return PAY_AMOUNT


async def pay_amount_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    amount_val = float(query.data.replace("amt_", ""))
    context.user_data["pay_amount"] = amount_val

    account_name = db.get_setting("account_name", "ጀሚል ሮባ እና አብዱልሀሚድ ሁሴን")
    cbe_account = db.get_setting("cbe_account", "1000626029373")
    boa_account = db.get_setting("boa_account", "187945704")

    month_name = context.user_data.get("pay_month_name", "")

    await query.edit_message_text(
        f"💵 **የክፍያ መጠን:** {amount_val:.0f} ብር\n"
        f"📅 **ወር:** {month_name}\n\n"
        "🏦 **የባንክ መረጃዎች፦**\n"
        f"👤 **የሂሳብ ስም:** {account_name}\n"
        f"• **CBE (ንግድ ባንክ):** `{cbe_account}`\n"
        f"• **BOA (አቢሲኒያ):** `{boa_account}`\n\n"
        "📸 **እባክዎ የክፍያውን ደረሰኝ/ስክሪንሾት (Photo) አሁን ይላኩ።**",
        parse_mode="Markdown"
    )

    return PAY_SCREENSHOT


async def pay_amount_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    try:
        amount_val = float(re.sub(r"[^\d.]", "", text))
        if amount_val <= 0:
            raise ValueError()
    except ValueError:
        await update.message.reply_text("⚠️ እባክዎ ትክክለኛ የብር መጠን በቁጥር ያስገቡ (ምሳሌ፦ `100`):")
        return PAY_AMOUNT

    context.user_data["pay_amount"] = amount_val

    account_name = db.get_setting("account_name", "ጀሚል ሮባ እና አብዱልሀሚድ ሁሴን")
    cbe_account = db.get_setting("cbe_account", "1000626029373")
    boa_account = db.get_setting("boa_account", "187945704")

    month_name = context.user_data.get("pay_month_name", "")

    await update.message.reply_text(
        f"💵 **የክፍያ መጠን:** {amount_val:.0f} ብር\n"
        f"📅 **ወር:** {month_name}\n\n"
        "🏦 **የባንክ መረጃዎች፦**\n"
        f"👤 **የሂሳብ ስም:** {account_name}\n"
        f"• **CBE (ንግድ ባንክ):** `{cbe_account}`\n"
        f"• **BOA (አቢሲኒያ):** `{boa_account}`\n\n"
        "📸 **እባክዎ የክፍያውን ደረሰኝ/ስክሪንሾት (Photo) አሁን ይላኩ።**",
        parse_mode="Markdown"
    )

    return PAY_SCREENSHOT


async def pay_get_screenshot(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message.photo:
        await update.message.reply_text(
            "⚠️ **እባክዎ ምስል (Photo) ብቻ ይላኩ!**\n\n"
            "የክፍያ ማረጋገጫውን ደረሰኝ ፎቶ አንስተው ወይም ስክሪንሾት አድርገው ይላኩ።"
        )
        return PAY_SCREENSHOT

    photo = update.message.photo[-1]
    file_id = photo.file_id

    telegram_id = update.effective_user.id
    student = db.get_student_by_telegram_id(telegram_id)

    month = context.user_data.get("pay_month")
    month_name = context.user_data.get("pay_month_name")
    year = context.user_data.get("pay_year", datetime.now().year)
    amount = context.user_data.get("pay_amount", 100.0)

    payment_id = db.submit_payment(
        student_id=student["id"],
        month=month,
        year=year,
        amount=amount,
        screenshot_file_id=file_id
    )

    is_admin = telegram_id in ADMIN_IDS

    await update.message.reply_text(
        "✅ **የክፍያ ማረጋገጫዎ በተሳካ ሁኔታ ደርሶናል!**\n\n"
        f"👤 **ተማሪ:** {student['full_name']}\n"
        f"📅 **ወር:** {month_name} ({year})\n"
        f"💵 **መጠን:** {amount:.0f} ብር\n\n"
        "አድሚኖች መርምረው ሲያፀድቁት መልእክት ይደርስዎታል።\n"
        "አላህ መልካም ስራዎን ይቀበልዎ! 🤲",
        parse_mode="Markdown",
        reply_markup=get_student_main_keyboard(is_admin)
    )

    # Notify Admins about new payment screenshot
    admin_markup = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("✅ አፅድቅ", callback_data=f"adm_approve_{payment_id}"),
            InlineKeyboardButton("❌ ውድቅ አድርግ", callback_data=f"adm_reject_{payment_id}")
        ]
    ])

    admin_text = (
        "🔔 **አዲስ የክፍያ ማረጋገጫ ገብቷል!**\n\n"
        f"🆔 **የክፍያ መለያ:** #{payment_id}\n"
        f"👤 **ተማሪ:** {student['full_name']}\n"
        f"📱 **ስልክ:** `{student['phone']}`\n"
        f"📅 **ወር:** {month_name} ({year})\n"
        f"💵 **መጠን:** {amount:.0f} ብር\n"
        f"⏱ **ሰዓት:** {db.get_ethiopia_now().strftime('%Y-%m-%d %H:%M')}"
    )

    for admin_id in ADMIN_IDS:
        try:
            await context.bot.send_photo(
                chat_id=admin_id,
                photo=file_id,
                caption=admin_text,
                parse_mode="Markdown",
                reply_markup=admin_markup
            )
        except Exception as e:
            print(f"Failed to send payment alert to admin {admin_id}: {e}")

    context.user_data.clear()
    return ConversationHandler.END


async def cancel_payment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    user_id = update.effective_user.id
    is_admin = user_id in ADMIN_IDS
    student = db.get_student_by_telegram_id(user_id)
    is_registered = student is not None
    await update.message.reply_text(
        "❌ ክፍያው ተቋርጧል።",
        reply_markup=get_student_main_keyboard(student_registered=is_registered, is_admin=is_admin)
    )
    return ConversationHandler.END


# --- Queries & Views ---

async def view_history(update: Update, context: ContextTypes.DEFAULT_TYPE):
    telegram_id = update.effective_user.id
    is_admin = telegram_id in ADMIN_IDS
    student = db.get_student_by_telegram_id(telegram_id)

    if not student:
        await update.message.reply_text(
            "⚠️ **ይህን አገልግሎት ለመጠቀም አስቀድመው መመዝገብ አለብዎት!**\n\n"
            "እባክዎ መጀመሪያ **📝 ተመዝገብ** የሚለውን ቁልፍ በመጫን ወይም በ **/register** ይመዝገቡ።",
            parse_mode="Markdown",
            reply_markup=get_student_main_keyboard(student_registered=False, is_admin=is_admin)
        )
        return

    payments = db.get_student_payments(student["id"])

    if not payments:
        await update.message.reply_text(
            "📋 **የክፍያ ታሪክ**\n\n"
            "እስካሁን ምንም የተመዘገበ ክፍያ የለም።\n"
            "ድጋፍ ለመክፈል **/pay** ይጫኑ።",
            parse_mode="Markdown"
        )
        return

    msg = f"📋 **የ {student['full_name']} የክፍያ ታሪክ**\n\n"

    status_icons = {
        "approved": "✅ ፀድቋል",
        "pending": "⌛ በግምገማ ላይ",
        "rejected": "❌ ውድቅ ተደርጓል"
    }

    for idx, p in enumerate(payments, start=1):
        m_name = ETHIOPIAN_MONTHS[p['month'] - 1] if 1 <= p['month'] <= 12 else f"ወር {p['month']}"
        status_str = status_icons.get(p['status'], p['status'])
        msg += (
            f"**{idx}. {m_name} ({p['year']})**\n"
            f"   • መጠን: {p['amount']:.0f} ብር\n"
            f"   • ሁኔታ: {status_str}\n"
        )
        if p['status'] == 'rejected' and p.get('rejection_reason'):
            msg += f"   • ምክንያት: _{p['rejection_reason']}_\n"
        msg += "\n"

    await update.message.reply_text(msg, parse_mode="Markdown")


async def view_bank_info(update: Update, context: ContextTypes.DEFAULT_TYPE):
    telegram_id = update.effective_user.id
    is_admin = telegram_id in ADMIN_IDS
    student = db.get_student_by_telegram_id(telegram_id)

    if not student:
        await update.message.reply_text(
            "⚠️ **ይህን አገልግሎት ለመጠቀም አስቀድመው መመዝገብ አለብዎት!**\n\n"
            "እባክዎ መጀመሪያ **📝 ተመዝገብ** የሚለውን ቁልፍ በመጫን ወይም በ **/register** ይመዝገቡ።",
            parse_mode="Markdown",
            reply_markup=get_student_main_keyboard(student_registered=False, is_admin=is_admin)
        )
        return

    account_name = db.get_setting("account_name", "ጀሚል ሮባ እና አብዱልሀሚድ ሁሴን")
    cbe_account = db.get_setting("cbe_account", "1000626029373")
    boa_account = db.get_setting("boa_account", "187945704")
    instructions = db.get_setting("instructions", "እባክዎ ክፍያ ሲፈጽሙ በምክንያት ቦታ ስምዎን ይፃፉ እና ደረሰኙን ወይም ስክሪንሾቱን በቦቱ ይላኩ።")

    msg = (
        "🏦 **የአል-አቅሷ መስጂድ የባንክ ሂሳብ መረጃዎች**\n\n"
        f"👤 **የሂሳብ ስም:** {account_name}\n\n"
        "🏛 **የባንክ ሂሳብ ቁጥሮች፦**\n"
        f"• **CBE (የኢትዮጵያ ንግድ ባንክ):** `{cbe_account}`\n"
        f"• **BOA (አቢሲኒያ ባንክ):** `{boa_account}`\n\n"
        f"ℹ️ **መመሪያ፦**\n{instructions}\n\n"
        "ክፍያ ከፈፀሙ በኋላ ደረሰኙን ለመላክ **/pay** ይጫኑ።"
    )
    await update.message.reply_text(msg, parse_mode="Markdown")


async def view_profile(update: Update, context: ContextTypes.DEFAULT_TYPE):
    telegram_id = update.effective_user.id
    is_admin = telegram_id in ADMIN_IDS
    student = db.get_student_by_telegram_id(telegram_id)

    if not student:
        await update.message.reply_text(
            "⚠️ **ይህን አገልግሎት ለመጠቀም አስቀድመው መመዝገብ አለብዎት!**\n\n"
            "እባክዎ መጀመሪያ **📝 ተመዝገብ** የሚለውን ቁልፍ በመጫን ወይም በ **/register** ይመዝገቡ።",
            parse_mode="Markdown",
            reply_markup=get_student_main_keyboard(student_registered=False, is_admin=is_admin)
        )
        return

    msg = (
        "👤 **የተማሪ መገለጫ (Profile)**\n\n"
        f"• **ሙሉ ስም:** {student['full_name']}\n"
        f"• **ስልክ ቁጥር:** {student['phone']}\n"
        f"• **ዲፓርትመንት:** {student['department'] if student['department'] else 'አልተገለጸም'}\n"
        f"• **ዓመት:** {student['year'] if student['year'] else 'አልተገለጸም'}\n"
        f"• **የተመዘገበበት ቀን:** {student['registered_at'][:10]}\n\n"
        "መረጃዎን ለማስተካከል እንደገና **/register** ማድረግ ይችላሉ።"
    )
    await update.message.reply_text(msg, parse_mode="Markdown")


async def view_channels(update: Update, context: ContextTypes.DEFAULT_TYPE):
    main_channel = db.get_setting("main_channel_link", "https://t.me/wru_selefy_official_chanel")
    donation_group = db.get_setting("donation_group_link", "https://t.me/WRU_Selefy_Students")
    market_group = db.get_setting("market_group_link", "https://t.me/Alaqsoawrustudentsmarketcenter")
    academic_group = db.get_setting("academic_group_link", "https://t.me/wruacademic")

    keyboard = [
        [InlineKeyboardButton("📢 የጀመዓችን ዋና ቻናል", url=main_channel)],
        [InlineKeyboardButton("💰 የገቢ ማሰባሰቢያ ግሩፕ", url=donation_group)],
        [InlineKeyboardButton("🛒 የገበያ ማዕከል ግሩፕ", url=market_group)],
        [InlineKeyboardButton("📚 Academic ግሩፕ", url=academic_group)]
    ]

    msg = (
        "📢 **የአል-አቅሷ መስጂድ ይፋዊ ቻናሎች እና ግሩፖች**\n\n"
        "ወቅታዊ መረጃዎችን፣ ትምህርቶችን እና ማስታወቂያዎችን ለማግኘት እባክዎ ከታች ያሉትን ቁልፎች በመጫን **Join** ያድርጉ፦"
    )

    await update.message.reply_text(
        msg,
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    msg = (
        "❓ **እገዛ እና ትዕዛዞች**\n\n"
        "/start - ቦቱን ለመጀመር\n"
        "/register - ለመመዝገብ ወይም መረጃ ለማስተካከል\n"
        "/pay - ወርሃዊ ክፍያ ደረሰኝ ለመላክ\n"
        "/history - የክፍያ ታሪክዎን ለማየት\n"
        "/bank - የባንክ ሂሳብ መረጃዎችን ለማየት\n"
        "/profile - መገለጫዎን ለማየት\n"
        "/cancel - ማንኛውንም ሂደት ለማቋረጥ\n"
    )
    if user_id in ADMIN_IDS:
        msg += (
            "\n⚙️ **የአድሚን ትዕዛዞች፦**\n"
            "/admin - የአድሚን ፓነል\n"
            "/pending - ያልፀደቁ ክፍያዎች\n"
            "/stats - የክፍያ ስታቲስቲክስ\n"
            "/students - የተማሪዎች ዝርዝር\n"
            "/setbank - የባንክ መረጃ መቀየሪያ\n"
            "/remind - ለተማሪዎች ማስታወሻ መላኪያ\n"
        )
    await update.message.reply_text(msg, parse_mode="Markdown")
