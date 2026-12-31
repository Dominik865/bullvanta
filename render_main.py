"""Render entrypoint for the existing BullVanta Telegram bot.

Adapts the existing Colab Secrets lookup to Render environment variables
without changing the established bot module or database.
"""
import asyncio
import os
import runpy
import signal
import sys
import types

REQUIRED_ENV = ("BULLVANTA_TOKEN", "SUPABASE_URL", "SUPABASE_SECRET_KEY")
missing = [name for name in REQUIRED_ENV if not os.environ.get(name)]
if missing:
    raise RuntimeError("Missing required Render environment variables: " + ", ".join(missing))

# The current bot imports google.colab.userdata only to read secrets.
# Provide a tiny compatibility shim backed by Render's environment variables.
google_module = types.ModuleType("google")
colab_module = types.ModuleType("google.colab")
userdata_module = types.ModuleType("google.colab.userdata")
userdata_module.get = lambda key: os.environ.get(key)
colab_module.userdata = userdata_module
google_module.colab = colab_module
sys.modules.setdefault("google", google_module)
sys.modules["google.colab"] = colab_module
sys.modules["google.colab.userdata"] = userdata_module

# Dependencies are installed in the Docker image, not at application startup.
# Skip only the two Colab bootstrap installer commands in bullvanta.py.
import subprocess
_real_run = subprocess.run

def _render_safe_run(args, *pargs, **kwargs):
    if isinstance(args, (list, tuple)) and args:
        command = str(args[0])
        if command in ("apt-get",) or (len(args) >= 3 and str(args[1:3]) == "['-m', 'pip']"):
            class Completed:
                returncode = 0
                stdout = ""
                stderr = ""
            return Completed()
    return _real_run(args, *pargs, **kwargs)

subprocess.run = _render_safe_run

async def main():
    namespace = runpy.run_path("/app/bullvanta.py", run_name="bullvanta_render_runtime")
    await namespace["start_bot"]()
    print("BULLVANTA_RENDER_STARTED", flush=True)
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
