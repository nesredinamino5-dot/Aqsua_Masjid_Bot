import os
import asyncio
import httpx
from telegram import Bot
from telegram.request import HTTPXRequest

BOT_TOKEN = "9259935584:AAG5_tBfxoDFd4dvYJm9U_0jei6RC4qK0-0"

async def test_proxy_1():
    print("Testing Method 1: HTTPXRequest with proxy='http://proxy.server:3128' & http_version='1.1'...")
    try:
        req = HTTPXRequest(proxy="http://proxy.server:3128", http_version="1.1")
        async with Bot(token=BOT_TOKEN, request=req) as bot:
            me = await bot.get_me()
            print("✅ Method 1 SUCCESS! Bot name:", me.first_name)
            return True
    except Exception as e:
        print("❌ Method 1 Failed:", type(e).__name__, e)
        return False

async def test_proxy_2():
    print("Testing Method 2: httpx.AsyncClient with proxy='http://proxy.server:3128'...")
    try:
        async with httpx.AsyncClient(proxy="http://proxy.server:3128") as client:
            resp = await client.get(f"https://api.telegram.org/bot{BOT_TOKEN}/getMe")
            print("✅ Method 2 SUCCESS! Status:", resp.status_code, resp.json())
            return True
    except Exception as e:
        print("❌ Method 2 Failed:", type(e).__name__, e)
        return False

async def main():
    res1 = await test_proxy_1()
    res2 = await test_proxy_2()

if __name__ == "__main__":
    asyncio.run(main())
