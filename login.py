"""One-time interactive MTProto login, run locally before starting the service."""
import asyncio
import os

from dotenv import load_dotenv
from telethon import TelegramClient
from telethon.sessions import StringSession


async def main():
    load_dotenv()
    client = TelegramClient(os.getenv("SESSION_PATH", "telegram.session"),
                            int(os.environ["TG_API_ID"]), os.environ["TG_API_HASH"])
    await client.start(phone=os.environ["TG_PHONE"])
    me = await client.get_me()
    with open("telegram.string-session", "w", encoding="utf-8") as secret_file:
        secret_file.write(StringSession.save(client.session))
    print(f"Session saved for user ID {me.id}. Protect the session file like a password.")
    print("String session saved to telegram.string-session for the TG_STRING_SESSION GitHub secret.")
    await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
