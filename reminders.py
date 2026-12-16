from datetime import datetime
from telegram import Bot, InlineKeyboardMarkup, InlineKeyboardButton
import database as db
from student import ETHIOPIAN_MONTHS


def get_ethiopian_date(g_date=None):
    """Convert Gregorian datetime to exact Ethiopian (day, month, year, month_name)."""
    if g_date is None:
        g_date = datetime.now()

    g_year, g_month, g_day = g_date.year, g_date.month, g_date.day
    new_year_day = 12 if ((g_year + 1) % 4 == 0) else 11

    if g_month < 9 or (g_month == 9 and g_day < new_year_day):
        eth_year = g_year - 8
        prev_new_year_day = 12 if (g_year % 4 == 0) else 11
        start_date = datetime(g_year - 1, 9, prev_new_year_day)
    else:
        eth_year = g_year - 7
        start_date = datetime(g_year, 9, new_year_day)

    days_diff = (datetime(g_year, g_month, g_day) - start_date).days
    eth_month = min((days_diff // 30) + 1, 13)
    eth_day = (days_diff % 30) + 1
    month_name = ETHIOPIAN_MONTHS[eth_month - 1] if eth_month <= 12 else "ጳጉሜ"

    return eth_day, eth_month, eth_year, month_name


def get_current_ethiopian_month_and_year():
    """Returns current Ethiopian month index (1-12) and Ethiopian year."""
    day, month, year, name = get_ethiopian_date()
    # If in Pagume (13), map to Nehase (12) for monthly payments
    month = min(month, 12)
    return month, year

    return eth_month, eth_year


async def trigger_manual_reminders(bot: Bot) -> int:
    eth_month, eth_year = get_current_ethiopian_month_and_year()
    month_name = ETHIOPIAN_MONTHS[eth_month - 1]

    unpaid_students = db.get_unpaid_students_for_month(eth_month, eth_year)
    sent_count = 0

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("💰 አሁኑኑ ክፍያ ለመፈጸም", callback_data=f"select_month_{eth_month}")]
    ])

    for s in unpaid_students:
        msg = (
            f"🕌 **አሰላሙ ዓለይኩም {s['full_name']}!**\n\n"
            "ይህ ከ**አል-አቅሷ መስጂድ** ወርሃዊ የድጋፍ ማሰባሰቢያ ቦት የተላከ ወርሃዊ ማስታወሻ ነው።\n\n"
            f"የ **{month_name} ({eth_year})** ወር የመስጂድ ድጋፍ ክፍያዎን እስካሁን ስላላጠናቀቁ እባክዎ በ **/pay** ወይም ከታች ያለውን ቁልፍ በመጫን ክፍያዎን ይላኩ።\n\n"
            "አላህ መልካም ምንዳችሁን ይክፈላችሁ! 🤲"
        )
        try:
            await bot.send_message(
                chat_id=s['telegram_id'],
                text=msg,
                parse_mode="Markdown",
                reply_markup=keyboard
            )
            sent_count += 1
        except Exception as e:
            print(f"Could not send reminder to student {s['telegram_id']}: {e}")

    return sent_count


async def scheduled_monthly_reminder_job(context):
    """Callback function for JobQueue monthly execution."""
    print("Executing scheduled monthly payment reminder job...")
    sent = await trigger_manual_reminders(context.bot)
    print(f"Scheduled reminder completed. Total reminders sent: {sent}")
