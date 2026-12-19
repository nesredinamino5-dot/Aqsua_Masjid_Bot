from datetime import datetime
from telegram import (
    Update,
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
from student import ETHIOPIAN_MONTHS, get_student_main_keyboard

SET_BANK_KEY, SET_BANK_VAL = range(10, 12)
REJECT_REASON = range(12, 13)


def check_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS


async def admin_panel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if not check_admin(user_id):
        await update.message.reply_text("⛔️ ይህን ትዕዛዝ ለመጠቀም የአድሚን ፈቃድ ያስፈልጎታል።")
        return

    stats = db.get_payment_stats()
    pending = db.get_pending_payments()
    total_students = db.count_students()

    msg = (
        "⚙️ **የአል-አቅሷ መስጂድ ቦት አድሚን ፓነል**\n\n"
        f"👥 **ተመዝጋቢ ተማሪዎች:** {total_students}\n"
        f"⌛ **ያልፀደቁ ክፍያዎች:** {len(pending)}\n"
        f"💰 **ጠቅላላ የተሰበሰበ:** {stats['total_collected']:.0f} ብር\n\n"
        "እባክዎ ከታች ካሉት አማራጮች ይምረጡ፦"
    )

    keyboard = [
        [
            InlineKeyboardButton(f"⌛ ያልፀደቁ ክፍያዎች ({len(pending)})", callback_data="adm_view_pending"),
            InlineKeyboardButton("📊 ስታቲስቲክስ", callback_data="adm_view_stats")
        ],
        [
            InlineKeyboardButton("👥 የተማሪዎች ዝርዝር", callback_data="adm_view_students"),
            InlineKeyboardButton("🔔 ክፍያ ላላጠናቀቁ ማስታወሻ ይላኩ", callback_data="adm_send_reminder")
        ],
        [
            InlineKeyboardButton("⚙️ የባንክ መረጃዎችን ቀይር", callback_data="adm_change_bank")
        ]
    ]

    await update.message.reply_text(
        msg,
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


REJECTION_REASONS = {
    "r1": "የስክሪንሾት ጥራት አይታይም",
    "r2": "የባንክ ሂሳብ አልደረሰም",
    "r3": "የተሳሳተ የብር መጠን",
    "r4": "የተሳሳተ የክፍያ ደረሰኝ"
}


async def admin_callback_router(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_id = query.from_user.id
    if not check_admin(user_id):
        await query.answer("⛔️ የአድሚን ፈቃድ የለዎትም።", show_alert=True)
        return

    data = query.data
    await query.answer()

    if data == "adm_view_pending":
        await view_pending_payments(query, context)
    elif data == "adm_view_stats":
        await view_stats_callback(query, context)
    elif data == "adm_view_students":
        await view_students_callback(query, context)
    elif data == "adm_send_reminder":
        await send_reminder_callback(query, context)
    elif data == "adm_change_bank":
        await query.message.reply_text(
            "⚙️ የባንክ መረጃዎችን ለመቀየር **/setbank** የሚለውን ትዕዛዝ ይጠቀሙ።",
            parse_mode="Markdown"
        )
    elif data.startswith("adm_approve_"):
        payment_id = int(data.replace("adm_approve_", ""))
        await approve_payment_handler(query, context, payment_id)
    elif data.startswith("adm_reject_"):
        payment_id = int(data.replace("adm_reject_", ""))
        await prompt_reject_handler(query, context, payment_id)
    elif data.startswith("adm_rej_"):
        parts = data.split("_")
        if len(parts) >= 4:
            payment_id = int(parts[2])
            reason_key = parts[3]
            reason = REJECTION_REASONS.get(reason_key, "የተሳሳተ ክፍያ")
            await execute_rejection(query, context, payment_id, reason)


async def view_pending_payments(query_or_update, context: ContextTypes.DEFAULT_TYPE):
    user_id = query_or_update.from_user.id if hasattr(query_or_update, "from_user") else query_or_update.effective_user.id
    if not check_admin(user_id):
        return

    pending = db.get_pending_payments()

    if not pending:
        msg = "✅ **ምንም ያልፀደቀ አዲስ ክፍያ የለም!**"
        if hasattr(query_or_update, "message"):
            await query_or_update.message.reply_text(msg, parse_mode="Markdown")
        else:
            await query_or_update.edit_message_text(msg, parse_mode="Markdown")
        return

    message_target = query_or_update.message if hasattr(query_or_update, "message") else query_or_update.message

    for p in pending:
        m_name = ETHIOPIAN_MONTHS[p['month'] - 1] if 1 <= p['month'] <= 12 else f"ወር {p['month']}"
        caption = (
            f"⌛ **ያልፀደቀ ክፍያ (ID #{p['id']})**\n\n"
            f"👤 **ተማሪ:** {p['full_name']}\n"
            f"📱 **ስልክ:** `{p['phone']}`\n"
            f"📚 **ዲፓርትመንት/ዓመት:** {p['department']} / {p['student_year']}\n"
            f"📅 **ወር:** {m_name} ({p['year']})\n"
            f"💵 **መጠን:** {p['amount']:.0f} ብር\n"
            f"⏱ **ቀን:** {p['submitted_at']}"
        )

        markup = InlineKeyboardMarkup([
            [
                InlineKeyboardButton("✅ አፅድቅ", callback_data=f"adm_approve_{p['id']}"),
                InlineKeyboardButton("❌ ውድቅ አድርግ", callback_data=f"adm_reject_{p['id']}")
            ]
        ])

        try:
            await context.bot.send_photo(
                chat_id=user_id,
                photo=p['screenshot_file_id'],
                caption=caption,
                parse_mode="Markdown",
                reply_markup=markup
            )
        except Exception as e:
            print(f"Error sending photo to admin: {e}")


async def pending_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not check_admin(update.effective_user.id):
        await update.message.reply_text("⛔️ የአድሚን ፈቃድ ያስፈልጎታል።")
        return
    await view_pending_payments(update, context)


async def approve_payment_handler(query, context: ContextTypes.DEFAULT_TYPE, payment_id: int):
    admin_id = query.from_user.id
    admin_name = query.from_user.first_name

    payment = db.get_payment_by_id(payment_id)
    if not payment:
        await query.answer("⚠️ ይህ ክፍያ አልተገኘም።", show_alert=True)
        return

    if payment['status'] == 'approved':
        await query.answer("✅ ይህ ክፍያ ቀድሞ ፀድቋል።", show_alert=True)
        return

    db.update_payment_status(payment_id, status="approved", reviewed_by=admin_id)

    m_name = ETHIOPIAN_MONTHS[payment['month'] - 1] if 1 <= payment['month'] <= 12 else f"ወር {payment['month']}"

    # Edit caption for admin
    new_caption = (
        f"✅ **ክፍያ # {payment_id} ተፀድቋል!**\n\n"
        f"👤 **ተማሪ:** {payment['full_name']}\n"
        f"📅 **ወር:** {m_name} ({payment['year']})\n"
        f"💵 **መጠን:** {payment['amount']:.0f} ብር\n"
        f"👮‍♂️ **ያፀደቀው አድሚን:** {admin_name}\n"
        f"⏱ **የፀደቀበት ሰዓት:** {db.get_ethiopia_now().strftime('%Y-%m-%d %H:%M')}"
    )

    try:
        await query.edit_message_caption(caption=new_caption, parse_mode="Markdown", reply_markup=None)
    except Exception as e:
        print(f"Error editing caption: {e}")

    # Send Notification to Student
    student_msg = (
        "🎉 **ደስ የሚስስ ዜና! የክፍያ ማረጋገጫዎ ፀድቋል!**\n\n"
        f"📅 **ወር:** {m_name} ({payment['year']})\n"
        f"💵 **መጠን:** {payment['amount']:.0f} ብር\n"
        f"✅ **ሁኔታ:** ፀድቋል\n\n"
        "አል-አቅሷ መስጂድን ስለደገፉ እናመሰግናለን! አላህ ይቀበልዎት! 🤲"
    )

    try:
        await context.bot.send_message(
            chat_id=payment['telegram_id'],
            text=student_msg,
            parse_mode="Markdown"
        )
    except Exception as e:
        print(f"Could not notify student {payment['telegram_id']}: {e}")

    await query.answer("✅ ክፍያው በተሳካ ሁኔታ ፀድቋል!")


async def prompt_reject_handler(query, context: ContextTypes.DEFAULT_TYPE, payment_id: int):
    keyboard = [
        [
            InlineKeyboardButton("1. የፎቶ ጥራት አይታይም", callback_data=f"adm_rej_{payment_id}_r1"),
            InlineKeyboardButton("2. የባንክ ሂሳብ አልደረሰም", callback_data=f"adm_rej_{payment_id}_r2")
        ],
        [
            InlineKeyboardButton("3. የተሳሳተ ብር መጠን", callback_data=f"adm_rej_{payment_id}_r3"),
            InlineKeyboardButton("4. የተሳሳተ ደረሰኝ", callback_data=f"adm_rej_{payment_id}_r4")
        ]
    ]

    try:
        await query.edit_message_caption(
            caption=f"❌ **ለክፍያ #{payment_id} ውድቅ ማድረጊያ ምክንያት ይምረጡ፦**",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
    except Exception as e:
        print(f"Error prompting rejection: {e}")


async def execute_rejection(query, context: ContextTypes.DEFAULT_TYPE, payment_id: int, reason: str):
    admin_id = query.from_user.id
    admin_name = query.from_user.first_name

    payment = db.get_payment_by_id(payment_id)
    if not payment:
        await query.answer("⚠️ ክፍያው አልተገኘም።", show_alert=True)
        return

    if payment['status'] == 'rejected':
        await query.answer("❌ ይህ ክፍያ ቀድሞ ውድቅ ተደርጓል።", show_alert=True)
        return

    db.update_payment_status(payment_id, status="rejected", reviewed_by=admin_id, rejection_reason=reason)

    m_name = ETHIOPIAN_MONTHS[payment['month'] - 1] if 1 <= payment['month'] <= 12 else f"ወር {payment['month']}"

    new_caption = (
        f"❌ **ክፍያ # {payment_id} ውድቅ ተደርጓል!**\n\n"
        f"👤 **ተማሪ:** {payment['full_name']}\n"
        f"📅 **ወር:** {m_name} ({payment['year']})\n"
        f"💵 **መጠን:** {payment['amount']:.0f} ብር\n"
        f"❌ **ምክንያት:** {reason}\n"
        f"👮‍♂️ **ውድቅ ያደረገው አድሚን:** {admin_name}"
    )

    try:
        await query.edit_message_caption(caption=new_caption, parse_mode="Markdown", reply_markup=None)
    except Exception as e:
        print(f"Error editing caption: {e}")

    student_msg = (
        "⚠️ **የክፍያ ማረጋገጫዎ ውድቅ ተደርጓል!**\n\n"
        f"📅 **ወር:** {m_name} ({payment['year']})\n"
        f"💵 **መጠን:** {payment['amount']:.0f} ብር\n"
        f"❌ **ምክንያት:** _{reason}_\n\n"
        "እባክዎ ትክክለኛውን የክፍያ ደረሰኝ በ **/pay** እንደገና ይላኩ።"
    )

    try:
        await context.bot.send_message(
            chat_id=payment['telegram_id'],
            text=student_msg,
            parse_mode="Markdown"
        )
    except Exception as e:
        print(f"Could not notify student {payment['telegram_id']}: {e}")

    await query.answer("❌ ክፍያው ውድቅ ተደርጓል።")


async def view_stats_callback(query, context: ContextTypes.DEFAULT_TYPE):
    stats = db.get_payment_stats()
    total_students = db.count_students()

    msg = (
        "📊 **የአል-አቅሷ መስጂድ ወርሃዊ ክፍያ ስታቲስቲክስ**\n\n"
        f"👥 **ጠቅላላ ተመዝጋቢ ተማሪዎች:** {total_students}\n"
        f"✅ **የፀደቁ ክፍያዎች ብዛት:** {stats['approved_count']}\n"
        f"⌛ **በግምገማ ላይ ያሉ ክፍያዎች:** {stats['pending_count']}\n"
        f"💰 **ጠቅላላ የተሰበሰበ ገቢ:** {stats['total_collected']:.0f} ብር\n"
    )
    await query.message.reply_text(msg, parse_mode="Markdown")


async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not check_admin(update.effective_user.id):
        await update.message.reply_text("⛔️ የአድሚን ፈቃድ ያስፈልጎታል።")
        return
    stats = db.get_payment_stats()
    total_students = db.count_students()

    msg = (
        "📊 **የአል-አቅሷ መስጂድ ወርሃዊ ክፍያ ስታቲስቲክስ**\n\n"
        f"👥 **ጠቅላላ ተመዝጋቢ ተማሪዎች:** {total_students}\n"
        f"✅ **የፀደቁ ክፍያዎች ብዛት:** {stats['approved_count']}\n"
        f"⌛ **በግምገማ ላይ ያሉ ክፍያዎች:** {stats['pending_count']}\n"
        f"💰 **ጠቅላላ የተሰበሰበ ገቢ:** {stats['total_collected']:.0f} ብር\n"
    )
    await update.message.reply_text(msg, parse_mode="Markdown")


async def view_students_callback(query, context: ContextTypes.DEFAULT_TYPE):
    students = db.get_all_students(active_only=True)
    if not students:
        await query.message.reply_text("👥 እስካሁን የተመዘገበ ተማሪ የለም።")
        return

    msg = f"👥 **የተመዘገቡ ተማሪዎች ዝርዝር ({len(students)}):**\n\n"
    for idx, s in enumerate(students, start=1):
        dept_str = f" ({s['department']})" if s['department'] else ""
        msg += f"**{idx}. {s['full_name']}** - `{s['phone']}`{dept_str}\n"

    await query.message.reply_text(msg, parse_mode="Markdown")


async def students_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not check_admin(update.effective_user.id):
        await update.message.reply_text("⛔️ የአድሚን ፈቃድ ያስፈልጎታል።")
        return
    students = db.get_all_students(active_only=True)
    if not students:
        await update.message.reply_text("👥 እስካሁን የተመዘገበ ተማሪ የለም።")
        return

    msg = f"👥 **የተመዘገቡ ተማሪዎች ዝርዝር ({len(students)}):**\n\n"
    for idx, s in enumerate(students, start=1):
        dept_str = f" ({s['department']})" if s['department'] else ""
        msg += f"**{idx}. {s['full_name']}** - `{s['phone']}`{dept_str}\n"

    await update.message.reply_text(msg, parse_mode="Markdown")


async def send_reminder_callback(query, context: ContextTypes.DEFAULT_TYPE):
    from reminders import trigger_manual_reminders
    sent_count = await trigger_manual_reminders(context.bot)
    await query.message.reply_text(
        f"🔔 ለክፍያ ላልፈፀሙ **{sent_count}** ተማሪዎች የማስታወሻ መልእክት ተልኳል!",
        parse_mode="Markdown"
    )


async def remind_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not check_admin(update.effective_user.id):
        await update.message.reply_text("⛔️ የአድሚን ፈቃድ ያስፈልጎታል።")
        return
    from reminders import trigger_manual_reminders
    sent_count = await trigger_manual_reminders(context.bot)
    await update.message.reply_text(
        f"🔔 ለክፍያ ላልፈፀሙ **{sent_count}** ተማሪዎች የማስታወሻ መልእክት ተልኳል!",
        parse_mode="Markdown"
    )


# --- Set Bank Details Conversation ---

async def setbank_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not check_admin(update.effective_user.id):
        await update.message.reply_text("⛔️ የአድሚን ፈቃድ ያስፈልጎታል።")
        return ConversationHandler.END

    keyboard = [
        [InlineKeyboardButton("ባንክ ስም (bank_name)", callback_data="set_bank_name")],
        [InlineKeyboardButton("የሂሳብ ስም (account_name)", callback_data="set_account_name")],
        [InlineKeyboardButton("የሂሳብ ቁጥር (account_number)", callback_data="set_account_number")],
        [InlineKeyboardButton("ቴሌብር ቁጥር (telebirr)", callback_data="set_telebirr")],
        [InlineKeyboardButton("ወርሃዊ ክፍያ መጠን (monthly_amount)", callback_data="set_monthly_amount")]
    ]

    await update.message.reply_text(
        "⚙️ **የባንክ መረጃዎችን ማስተካከያ**\n\n"
        "የትኛውን መረጃ መለወጥ ይፈልጋሉ?",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    return SET_BANK_KEY


async def setbank_key_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    key_map = {
        "set_bank_name": ("bank_name", "የባንክ ስም (ምሳሌ፦ የኢትዮጵያ ንግድ ባንክ)"),
        "set_account_name": ("account_name", "የባንክ ሂሳብ ስም (ምሳሌ፦ አል-አቅሷ መስጂድ)"),
        "set_account_number": ("account_number", "የባንክ ሂሳብ ቁጥር (ምሳሌ፦ 1000123456789)"),
        "set_telebirr": ("telebirr", "የቴሌብር ቁጥር (ምሳሌ፦ 0911223344)"),
        "set_monthly_amount": ("monthly_amount", "ወርሃዊ የክፍያ መጠን በብር (ምሳሌ፦ 100)")
    }

    setting_key, prompt_label = key_map.get(query.data, ("bank_name", "አዲስ እሴት"))
    context.user_data["setting_key"] = setting_key

    await query.edit_message_text(
        f"📝 እባክዎ አዲሱን **{prompt_label}** ይጻፉ፦",
        parse_mode="Markdown"
    )
    return SET_BANK_VAL


async def setbank_val_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    setting_key = context.user_data.get("setting_key")
    new_val = update.message.text.strip()

    if setting_key:
        db.set_setting(setting_key, new_val)
        await update.message.reply_text(
            f"✅ **{setting_key}** በተሳካ ሁኔታ ወደ **{new_val}** ተቀይሯል!",
            parse_mode="Markdown"
        )

    context.user_data.clear()
    return ConversationHandler.END


async def cancel_setbank(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text("❌ የቀየራ ሂደቱ ተቋርጧል።")
    return ConversationHandler.END
