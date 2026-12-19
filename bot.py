import logging
from datetime import time
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ConversationHandler,
    CallbackQueryHandler,
    filters
)

from config import BOT_TOKEN
import database as db
import student
import admin
import reminders

import os
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler

# Enable logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)


class HealthCheckHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = b"Aqsua Masjid Bot is active!"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_HEAD(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", "27")
        self.end_headers()

    def log_message(self, format, *args):
        pass  # Disable verbose HTTP logging


def start_health_check_server():
    port = int(os.environ.get("PORT", 8080))
    try:
        server = HTTPServer(("0.0.0.0", port), HealthCheckHandler)
        logger.info(f"Health check HTTP server started on port {port}")
        server.serve_forever()
    except Exception as e:
        logger.warning(f"Could not start health check server: {e}")


def main():
    # 0. Start Health Check HTTP Server for Cloud Hosting (Render/Koyeb)
    threading.Thread(target=start_health_check_server, daemon=True).start()

    # 1. Initialize SQLite Database
    db.initialize_database()

    # 2. Configure Proxy (Required for PythonAnywhere free tier)
    is_pa = os.path.exists("/etc/pythonanywhere") or "PYTHONANYWHERE_SITE" in os.environ or os.path.exists("/home/Nesredin")

    if is_pa:
        from telegram.request import HTTPXRequest
        logger.info("PythonAnywhere environment detected. Using proxy http://proxy.server:3128")
        req_adapter = HTTPXRequest(proxy="http://proxy.server:3128", http_version="1.1")
        app = Application.builder().token(BOT_TOKEN).request(req_adapter).build()
    else:
        proxy_url = os.environ.get("HTTP_PROXY") or os.environ.get("http_proxy")
        if proxy_url:
            from telegram.request import HTTPXRequest
            logger.info(f"Using environment proxy: {proxy_url}")
            req_adapter = HTTPXRequest(proxy=proxy_url, http_version="1.1")
            app = Application.builder().token(BOT_TOKEN).request(req_adapter).build()
        else:
            app = Application.builder().token(BOT_TOKEN).build()

    # 3. Registration Conversation Handler
    reg_handler = ConversationHandler(
        entry_points=[
            CommandHandler("register", student.register_start),
            MessageHandler(filters.Regex("ተመዝገብ|ምዝገባ"), student.register_start)
        ],
        states={
            student.REG_FULL_NAME: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, student.reg_get_full_name)
            ],
            student.REG_PHONE: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, student.reg_get_phone)
            ],
            student.REG_DEPT: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, student.reg_get_dept)
            ],
            student.REG_YEAR: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, student.reg_get_year)
            ],
        },
        fallbacks=[CommandHandler("cancel", student.cancel_registration)],
        allow_reentry=True
    )

    # 4. Payment Submission Conversation Handler
    pay_handler = ConversationHandler(
        entry_points=[
            CommandHandler("pay", student.pay_start),
            MessageHandler(filters.Regex("ድጋፍ ለመክፈል"), student.pay_start)
        ],
        states={
            student.PAY_MONTH: [
                CallbackQueryHandler(student.pay_month_callback, pattern=r"^select_month_\d+$")
            ],
            student.PAY_AMOUNT: [
                CallbackQueryHandler(student.pay_amount_callback, pattern=r"^amt_\d+$"),
                MessageHandler(filters.TEXT & ~filters.COMMAND, student.pay_amount_text)
            ],
            student.PAY_SCREENSHOT: [
                MessageHandler(filters.PHOTO, student.pay_get_screenshot),
                MessageHandler(filters.TEXT & ~filters.COMMAND, student.pay_get_screenshot)
            ],
        },
        fallbacks=[CommandHandler("cancel", student.cancel_payment)],
        allow_reentry=True,
        per_message=False
    )

    # 5. Admin Set Bank Conversation Handler
    setbank_handler = ConversationHandler(
        entry_points=[CommandHandler("setbank", admin.setbank_start)],
        states={
            admin.SET_BANK_KEY: [
                CallbackQueryHandler(admin.setbank_key_callback, pattern=r"^set_bank_")
            ],
            admin.SET_BANK_VAL: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, admin.setbank_val_text)
            ],
        },
        fallbacks=[CommandHandler("cancel", admin.cancel_setbank)],
        allow_reentry=True,
        per_message=False
    )

    # Logger for incoming messages
    async def log_incoming_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
        if update.message and update.message.text:
            logger.info(f"Incoming message from {update.effective_user.id}: '{update.message.text}'")

    app.add_handler(MessageHandler(filters.ALL, log_incoming_message), group=-1)

    # 6. Add Handlers to Application
    app.add_handler(reg_handler)
    app.add_handler(pay_handler)
    app.add_handler(setbank_handler)

    # Standard Commands
    app.add_handler(CommandHandler("start", student.start_command))
    app.add_handler(CommandHandler("help", student.help_command))
    app.add_handler(CommandHandler("history", student.view_history))
    app.add_handler(CommandHandler("bank", student.view_bank_info))
    app.add_handler(CommandHandler("profile", student.view_profile))
    app.add_handler(CommandHandler("channels", student.view_channels))

    # Admin Commands
    app.add_handler(CommandHandler("admin", admin.admin_panel))
    app.add_handler(CommandHandler("pending", admin.pending_command))
    app.add_handler(CommandHandler("stats", admin.stats_command))
    app.add_handler(CommandHandler("students", admin.students_command))
    app.add_handler(CommandHandler("remind", admin.remind_command))

    # Text Button Handlers
    app.add_handler(MessageHandler(filters.Regex("የክፍያ ታሪክ"), student.view_history))
    app.add_handler(MessageHandler(filters.Regex("ባንክ ሂሳብ"), student.view_bank_info))
    app.add_handler(MessageHandler(filters.Regex("መገለጫ"), student.view_profile))
    app.add_handler(MessageHandler(filters.Regex("እገዛ"), student.help_command))
    app.add_handler(MessageHandler(filters.Regex("ቻናል|ግሩፕ|ጀመዓ"), student.view_channels))
    app.add_handler(MessageHandler(filters.Regex("የአድሚን ፓነል"), admin.admin_panel))

    # Admin Callbacks Handler
    app.add_handler(CallbackQueryHandler(admin.admin_callback_router, pattern=r"^adm_"))

    # 7. Schedule Monthly Reminders if job_queue is available
    if app.job_queue:
        # Schedule on day 25 of every month at 10:00 AM
        app.job_queue.run_monthly(
            reminders.scheduled_monthly_reminder_job,
            when=time(hour=10, minute=0),
            day=25
        )
        logger.info("Monthly reminder job scheduled for day 25 at 10:00 AM.")

    logger.info("Aqsua Masjid Bot starting polling...")
    print("🕌 Aqsua Masjid Bot is running successfully!")

    # Short polling timeout (5s) for PythonAnywhere proxy compatibility
    app.run_polling(
        timeout=5,
        poll_interval=1.0
    )


if __name__ == "__main__":
    main()
