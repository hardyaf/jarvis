from __future__ import annotations

import atexit
import errno
import json
import os
import time
from pathlib import Path

if os.name == "nt":
    import msvcrt
else:
    import fcntl

def is_process_alive(pid: int | None) -> bool:
    if pid is None:
        return False
    try:
        value = int(pid)
    except (TypeError, ValueError):
        return False
    if value <= 0:
        return False

    try:
        os.kill(value, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError as exc:
        if exc.errno == errno.ESRCH:
            return False
        return True
    return True


class InstanceLock:
    def __init__(self, name: str, runtime_dir: Path):
        self.name = name.strip()
        self.runtime_dir = Path(runtime_dir)
        self.path = self.runtime_dir / f"{self.name}.lock.json"
        self._acquired = False
        self._pid = os.getpid()
        self._fd: int | None = None

    def acquire(self) -> tuple[bool, str | None]:
        self.runtime_dir.mkdir(parents=True, exist_ok=True)

        fd = os.open(self.path, os.O_RDWR | os.O_CREAT)
        if not _try_file_lock(fd):
            os.close(fd)
            existing = self._read_payload()
            existing_pid = self._extract_pid(existing)
            if existing_pid is not None:
                return False, (
                    f"{self.name} already running (pid {existing_pid}). "
                    "Stop the existing process before starting another."
                )
            return False, f"{self.name} already running. Stop the existing process before starting another."

        payload = {
            "name": self.name,
            "pid": self._pid,
            "started_at": int(time.time()),
            "cwd": str(Path.cwd()),
        }
        os.ftruncate(fd, 0)
        os.lseek(fd, 0, os.SEEK_SET)
        os.write(fd, json.dumps(payload).encode("utf-8"))
        os.fsync(fd)

        self._acquired = True
        self._fd = fd
        atexit.register(self.release)
        return True, None

    def release(self) -> None:
        if not self._acquired:
            return
        fd = self._fd
        self._fd = None
        if fd is not None:
            try:
                _unlock_file(fd)
            finally:
                os.close(fd)
        self._acquired = False

    def _read_payload(self) -> dict:
        try:
            raw = self.path.read_text(encoding="utf-8").strip()
        except FileNotFoundError:
            return {}
        except Exception:
            return {}

        if not raw:
            return {}
        try:
            parsed = json.loads(raw)
        except Exception:
            return {}
        return parsed if isinstance(parsed, dict) else {}

    @staticmethod
    def _extract_pid(payload: dict) -> int | None:
        raw_pid = payload.get("pid") if isinstance(payload, dict) else None
        try:
            return int(raw_pid)
        except (TypeError, ValueError):
            return None


def _try_file_lock(fd: int) -> bool:
    try:
        if os.name == "nt":
            os.lseek(fd, 0, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        else:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError:
        return False


def _unlock_file(fd: int) -> None:
    if os.name == "nt":
        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
    else:
        fcntl.flock(fd, fcntl.LOCK_UN)
