import shutil
import uuid
from pathlib import Path

import pytest

from app.services.runtime.process_guard import InstanceLock


@pytest.fixture
def runtime_dir() -> Path:
    path = Path("data") / "test_runtime_locks" / str(uuid.uuid4())
    path.mkdir(parents=True, exist_ok=True)
    try:
        yield path
    finally:
        shutil.rmtree(path.parent, ignore_errors=True)


def test_instance_lock_blocks_second_instance(runtime_dir: Path):
    lock1 = InstanceLock(name="jarvis_stack_test", runtime_dir=runtime_dir)
    acquired1, message1 = lock1.acquire()
    assert acquired1 is True
    assert message1 is None

    lock2 = InstanceLock(name="jarvis_stack_test", runtime_dir=runtime_dir)
    acquired2, message2 = lock2.acquire()
    assert acquired2 is False
    assert message2 is not None
    assert "already running" in message2

    lock1.release()

    acquired2b, message2b = lock2.acquire()
    assert acquired2b is True
    assert message2b is None
    lock2.release()


def test_instance_lock_replaces_stale_lock(runtime_dir: Path):
    stale = runtime_dir / "jarvis_discord_bot.lock.json"
    stale.write_text('{"pid": -1, "name": "jarvis_discord_bot"}', encoding="utf-8")

    lock = InstanceLock(name="jarvis_discord_bot", runtime_dir=runtime_dir)
    acquired, message = lock.acquire()
    assert acquired is True
    assert message is None
    lock.release()
