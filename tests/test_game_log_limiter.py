import os

from src.utils.logger import _GameLogLimiter


def _close_limiter(limiter):
    limiter.stop()
    limiter.start()
    limiter.join(timeout=2)


def test_limiter_keeps_tail_when_over_cap(tmp_path):
    path = tmp_path / "session.log"
    tail = b"B" * 600
    path.write_bytes(b"A" * 900 + tail)

    limiter = _GameLogLimiter(str(path), max_bytes=1000, keep_bytes=600)
    try:
        limiter.trim_if_needed()
        assert path.stat().st_size == 600
        assert path.read_bytes() == tail
    finally:
        _close_limiter(limiter)


def test_limiter_does_not_touch_small_log(tmp_path):
    path = tmp_path / "session.log"
    content = b"hola mundo\n" * 10
    path.write_bytes(content)

    limiter = _GameLogLimiter(str(path), max_bytes=1000, keep_bytes=600)
    try:
        limiter.trim_if_needed()
        assert path.read_bytes() == content
    finally:
        _close_limiter(limiter)


def test_limiter_preserves_append_after_trim(tmp_path):
    path = tmp_path / "session.log"
    path.write_bytes(b"A" * 1200)

    limiter = _GameLogLimiter(str(path), max_bytes=1000, keep_bytes=600)
    try:
        limiter.trim_if_needed()
        fd = os.open(str(path), os.O_WRONLY | os.O_APPEND)
        try:
            os.write(fd, b"NEW LINE")
        finally:
            os.close(fd)
        limiter.trim_if_needed()
        data = path.read_bytes()
        assert len(data) <= 1000
        assert data.endswith(b"NEW LINE")
    finally:
        _close_limiter(limiter)
