from __future__ import annotations

import os
import shlex
import subprocess
from pathlib import Path

import httpx


def ollama_health_url(base_url: str) -> str:
    return base_url.rstrip("/") + "/api/tags"


def is_ollama_healthy(base_url: str, timeout_seconds: float = 2.0) -> bool:
    url = ollama_health_url(base_url)
    try:
        response = httpx.get(url, timeout=timeout_seconds)
        return response.status_code == 200
    except Exception:
        return False


def parse_command(command: str) -> list[str]:
    command = command.strip()
    if not command:
        return []
    return shlex.split(command, posix=(os.name != "nt"))


def start_ollama_process(
    command: str,
    workdir: Path,
) -> subprocess.Popen | None:
    args = parse_command(command)
    if not args:
        return None

    creationflags = 0
    if os.name == "nt" and hasattr(subprocess, "CREATE_NEW_PROCESS_GROUP"):
        creationflags = subprocess.CREATE_NEW_PROCESS_GROUP

    return subprocess.Popen(
        args,
        cwd=str(workdir),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=creationflags,
    )

