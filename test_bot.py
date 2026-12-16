import asyncio
from telegram import Bot
from config import BOT_TOKEN
import database as db


async def main():
    print("Testing Aqsua Masjid Bot Setup...")

    # 1. Test Database
    db.initialize_database()
    student_count = db.count_students()
    print(f"✅ Database initialized. Active registered students: {student_count}")

    # 2. Test Bot Token Connection
    async with Bot(token=BOT_TOKEN) as bot:
        info = await bot.get_me()
        print("✅ Telegram API Connection successful!")
        print(f"🤖 Bot Name: {info.first_name}")
        print(f"🤖 Bot Username: @{info.username}")


if __name__ == "__main__":
    asyncio.run(main())
