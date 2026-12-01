"""One-time Telegram login through an already signed-in mobile app."""
import asyncio
import getpass
import os
import webbrowser
from pathlib import Path

import qrcode
from dotenv import load_dotenv
from telethon import TelegramClient, errors
from telethon.sessions import StringSession


ROOT = Path(__file__).resolve().parent
PNG = ROOT / "telegram-login-qr.png"
HTML = ROOT / "telegram-login-qr.html"


async def main():
    load_dotenv(ROOT / ".env")
    client = TelegramClient(str(ROOT / "telegram"), int(os.environ["TG_API_ID"]), os.environ["TG_API_HASH"])
    await client.connect()
    try:
        if not await client.is_user_authorized():
            HTML.write_text("""<!doctype html><meta charset=\"utf-8\"><title>Вход в Telegram</title>
<style>body{font:18px system-ui;text-align:center;margin:3rem}img{width:360px;max-width:90vw;image-rendering:pixelated}</style>
<h1>Вход в Telegram</h1><p>На телефоне нужного аккаунта откройте Настройки → Устройства → Подключить устройство и отсканируйте QR-код.</p>
<img id=\"qr\" src=\"telegram-login-qr.png\" alt=\"QR-код входа\">
<p>Код обновляется автоматически. Не отправляйте его другим людям.</p>
<script>setInterval(()=>document.getElementById('qr').src='telegram-login-qr.png?'+Date.now(),2000)</script>
""", encoding="utf-8")
            qr = await client.qr_login()
            qrcode.make(qr.url).save(PNG)
            print(f"Откройте {HTML} и отсканируйте код в Telegram нужного аккаунта: Настройки → Устройства → Подключить устройство.")
            webbrowser.open(HTML.as_uri())
            while True:
                try:
                    await qr.wait()
                    break
                except asyncio.TimeoutError:
                    await qr.recreate()
                    qrcode.make(qr.url).save(PNG)
                except errors.SessionPasswordNeededError:
                    await client.sign_in(password=getpass.getpass("Пароль двухэтапной проверки Telegram: "))
                    break
        me = await client.get_me()
        (ROOT / "telegram.string-session").write_text(StringSession.save(client.session), encoding="utf-8")
        print(f"Вход выполнен для Telegram ID {me.id}. Сессия сохранена локально.")
    finally:
        await client.disconnect()
        PNG.unlink(missing_ok=True)
        HTML.unlink(missing_ok=True)


if __name__ == "__main__":
    asyncio.run(main())
