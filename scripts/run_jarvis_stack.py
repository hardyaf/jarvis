from __future__ import annotations

import argparse
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.config import settings
from app.services.runtime.ollama_runtime import is_ollama_healthy, start_ollama_process


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run Jarvis API/Discord stack and optionally auto-start Ollama."
    )
    parser.add_argument("--api", action="store_true", help="Run FastAPI server.")
    parser.add_argument("--discord", action="store_true", help="Run Discord bot.")
    parser.add_argument(
        "--skip-seed",
        action="store_true",
        help="Skip optional seed_data execution.",
    )
    parser.add_argument(
        "--no-ollama-autostart",
        action="store_true",
        help="Do not auto-start Ollama if health check fails.",
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="API host (when --api enabled). Default: 127.0.0.1",
    )
    parser.add_argument(
        "--port",
        default="8000",
        help="API port (when --api enabled). Default: 8000",
    )
    return parser.parse_args()


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _run_seed_if_enabled(skip_seed: bool) -> None:
    if skip_seed:
        return
    try:
        subprocess.run([sys.executable, "scripts/seed_data.py"], cwd=str(ROOT), check=False)
    except Exception:
        pass


def _terminate_process(proc: subprocess.Popen, timeout: float = 10.0) -> None:
    if proc.poll() is not None:
        return
    proc.terminate()
    start = time.time()
    while proc.poll() is None and time.time() - start < timeout:
        time.sleep(0.2)
    if proc.poll() is None:
        proc.kill()


def main() -> int:
    args = parse_args()
    explicit_process_selection = args.api or args.discord
    if explicit_process_selection:
        run_api = args.api
        run_discord = args.discord
    else:
        # Default stack behavior: always run API; run Discord only when enabled in config.
        run_api = True
        run_discord = settings.discord_enabled

    health_seconds = float(os.getenv("OLLAMA_HEALTH_SECONDS", "2"))
    auto_start_ollama = _env_bool("OLLAMA_AUTO_START", True) and not args.no_ollama_autostart
    ollama_command = os.getenv("OLLAMA_START_COMMAND", "ollama serve")

    started_ollama: subprocess.Popen | None = None
    if not is_ollama_healthy(settings.local_model_url, timeout_seconds=health_seconds):
        if auto_start_ollama:
            started_ollama = start_ollama_process(ollama_command, ROOT)
            if started_ollama is not None:
                for _ in range(15):
                    if is_ollama_healthy(settings.local_model_url, timeout_seconds=health_seconds):
                        break
                    time.sleep(1)
        else:
            print("Ollama is not healthy and auto-start is disabled.")

    _run_seed_if_enabled(skip_seed=args.skip_seed)

    children: list[subprocess.Popen] = []
    creationflags = 0
    if os.name == "nt" and hasattr(subprocess, "CREATE_NEW_PROCESS_GROUP"):
        creationflags = subprocess.CREATE_NEW_PROCESS_GROUP

    if run_api:
        children.append(
            subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "uvicorn",
                    "app.main:app",
                    "--host",
                    str(args.host),
                    "--port",
                    str(args.port),
                ],
                cwd=str(ROOT),
                creationflags=creationflags,
            )
        )

    if run_discord:
        children.append(
            subprocess.Popen(
                [sys.executable, "scripts/run_discord_bot.py"],
                cwd=str(ROOT),
                creationflags=creationflags,
            )
        )

    if not children:
        print("Nothing to run. Use --api and/or --discord.")
        if started_ollama is not None:
            _terminate_process(started_ollama)
        return 1

    print(
        "Jarvis stack started. "
        f"API={'on' if run_api else 'off'} Discord={'on' if run_discord else 'off'} "
        f"Ollama={'ok' if is_ollama_healthy(settings.local_model_url, timeout_seconds=health_seconds) else 'down'}"
    )

    try:
        while True:
            for child in children:
                code = child.poll()
                if code is not None:
                    print(f"Child process exited with code {code}. Shutting down stack.")
                    raise RuntimeError("Child process exited.")
            time.sleep(1)
    except KeyboardInterrupt:
        print("Stopping Jarvis stack...")
    except RuntimeError:
        pass
    finally:
        for child in children:
            _terminate_process(child)
        if started_ollama is not None:
            _terminate_process(started_ollama)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
