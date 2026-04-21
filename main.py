import asyncio

from bot.app import run_polling


if __name__ == "__main__":
    try:
        asyncio.run(run_polling())
    except KeyboardInterrupt:
        pass
