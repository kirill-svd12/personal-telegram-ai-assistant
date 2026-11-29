"""Run one bounded assistant cycle in GitHub Actions with Cloudflare D1 state."""
import asyncio

from dotenv import load_dotenv

from assistant import main, required


def run() -> None:
    load_dotenv()
    for name in ("TG_STRING_SESSION", "CF_GATEWAY_URL", "CF_GATEWAY_SECRET"):
        required(name)
    asyncio.run(main(once=True))


if __name__ == "__main__":
    run()
