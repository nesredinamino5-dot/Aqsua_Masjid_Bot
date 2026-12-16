import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "9259935584:AAG5_tBfxoDFd4dvYJm9U_0jei6RC4qK0-0").strip()

raw_admin_ids = os.getenv("ADMIN_IDS", "665168930")
ADMIN_IDS = [
    int(admin_id.strip())
    for admin_id in raw_admin_ids.split(",")
    if admin_id.strip().isdigit()
]

if not ADMIN_IDS:
    ADMIN_IDS = [665168930]
