"""Container entry point for BullVanta's Python Telegram bot.

Install dependencies in the image at build time. Supply credentials through
runtime environment variables; never commit secrets to the repository.
"""
import asyncio
import os
import runpy
import signal


REQUIRED_ENV = ("BULLVANTA_TOKEN", "SUPABASE_URL")
SECRET_KEYS = ("SUPABASE_SECRET_KEY", "SUPABASE_SERVICE_ROLE_KEY")

missing = [key for key in REQUIRED_ENV if not os.environ.get(key)]
if not any(os.environ.get(key) for key in SECRET_KEYS):
    missing.append("SUPABASE_SECRET_KEY (or SUPABASE_SERVICE_ROLE_KEY)")

if missing:
    raise RuntimeError("Missing required environment variables: " + ", ".join(missing))


async def main():
    namespace = runpy.run_path("/app/bullvanta.py", run_name="bullvanta_runtime")
    await namespace["start_bot"]()

    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        try:
            loop.add_signal_handler(sig, stop_event.set)
        except NotImplementedError:
            pass

    await stop_event.wait()
    await namespace["stop_bot"]()


if __name__ == "__main__":
    asyncio.run(main())
