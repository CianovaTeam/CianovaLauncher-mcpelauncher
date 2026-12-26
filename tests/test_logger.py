import gzip
import json
import logging
import os
import re
import zipfile

import pytest

from src.utils.logger import (
    LOG_FORMAT,
    LOG_DATE_FORMAT,
    LOG_LEVEL_ENV,
    Logger,
    RedactingFormatter,
    logger,
    redact,
    resolve_log_level,
    sanitize_config,
)


def _log_text():
    with open(logger.log_file, encoding="utf-8", errors="replace") as f:
        return f.read()


@pytest.mark.parametrize("raw,secret", [
    ("user_email = john.doe@example.com", "john.doe@example.com"),
    ("Token=abc123&x=1", "abc123"),
    ("Authorization: Bearer supersecret", "supersecret"),
    ("Cookie: sessionid=xyz; theme=dark", "xyz"),
    ("gplaydl -t supertoken -a com.mojang.minecraftpe", "supertoken"),
    ("{'user_token': 'tok123', 'email': 'a@b.com'}", "tok123"),
    ('"access_token": "json-secret"', "json-secret"),
])
def test_redact_hides_secrets(raw, secret):
    out = redact(raw)
    assert secret not in out
    assert ("<redacted>" in out) or ("<email>" in out)


def test_redact_keeps_normal_text():
    text = "2026-12-25 INFO [game] Launching version 1.21.130"
    assert redact(text) == text


def test_sanitize_config_redacts_sensitive_keys_recursively():
    config = {
        "language": "es",
        "user_email": "a@b.com",
        "user_token": "tok",
        "nested": {"password": "pw", "safe": "ok", "notes": "mail me a@b.com"},
        "custom_env_vars": "FOO=bar",
        "list": ["token=abc", "normal"],
    }
    out = sanitize_config(config)
    assert out["language"] == "es"
    assert out["user_email"] == "<redacted>"
    assert out["user_token"] == "<redacted>"
    assert out["nested"]["password"] == "<redacted>"
    assert out["nested"]["safe"] == "ok"
    assert "a@b.com" not in out["nested"]["notes"]
    assert out["custom_env_vars"] == "<redacted>"
    assert out["list"][0] == "token=<redacted>"
    assert out["list"][1] == "normal"


def test_redacting_formatter_masks_message_and_trace():
    formatter = RedactingFormatter(LOG_FORMAT, datefmt=LOG_DATE_FORMAT)
    record = logging.LogRecord(
        "CianovaLauncher", logging.ERROR, __file__, 1,
        "failed with Token=topsecret for user@example.com", (), None,
    )
    out = formatter.format(record)
    assert "topsecret" not in out
    assert "user@example.com" not in out
    assert "<redacted>" in out
    assert "<email>" in out


def test_logger_writes_redacted_lines_with_new_format():
    logger.info("Token=filesecret email=hidden@example.com")
    logger.log_helper_result("demo", 1, "stderr Token=stderrsecret")
    content = _log_text()
    assert "filesecret" not in content
    assert "hidden@example.com" not in content
    assert "stderrsecret" not in content
    assert "Helper demo failed code=1" in content
    assert re.search(
        r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d{3} INFO \[test_logger\]",
        content,
        re.MULTILINE,
    )


def test_log_dir_property_returns_actual_dir(monkeypatch, tmp_path):
    monkeypatch.setattr(logger, "_log_dir", str(tmp_path))
    assert logger.log_dir == str(tmp_path)


def test_prune_logs_cleans_legacy_compresses_and_caps(tmp_path, monkeypatch):
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    monkeypatch.setattr(logger, "_log_dir", str(log_dir))
    monkeypatch.setattr(logger, "_log_file", str(tmp_path / "not-in-dir.log"))

    legacy = log_dir / "cianovalauncher-20240101000000.log.1"
    legacy.write_text("old rotated", encoding="utf-8")

    for i in range(6):
        name = f"cianovalauncher-2026010100000{i}.log"
        (log_dir / name).write_text(f"session {i}\n" * 10, encoding="utf-8")

    logger.prune_logs(max_files=4, max_uncompressed=2, max_total_bytes=10_000)

    assert not legacy.exists()
    plain = sorted(p.name for p in log_dir.glob("cianovalauncher-*.log"))
    gz = sorted(p.name for p in log_dir.glob("cianovalauncher-*.log.gz"))
    assert len(plain) == 2
    assert plain == [
        "cianovalauncher-20260101000004.log",
        "cianovalauncher-20260101000005.log",
    ]
    assert len(gz) == 2
    assert gz == [
        "cianovalauncher-20260101000002.log.gz",
        "cianovalauncher-20260101000003.log.gz",
    ]
    with gzip.open(log_dir / gz[0], "rt", encoding="utf-8") as f:
        assert f.read() == "session 2\n" * 10


def test_prune_logs_total_size_cap_deletes_oldest(tmp_path, monkeypatch):
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    monkeypatch.setattr(logger, "_log_dir", str(log_dir))
    monkeypatch.setattr(logger, "_log_file", str(tmp_path / "current.log"))

    for i in range(3):
        (log_dir / f"cianovalauncher-2026010100000{i}.log").write_bytes(b"x" * 1000)

    logger.prune_logs(max_files=10, max_uncompressed=10, max_total_bytes=1500)

    remaining = sorted(p.name for p in log_dir.glob("cianovalauncher-*.log"))
    assert remaining == ["cianovalauncher-20260101000002.log"]


@pytest.mark.parametrize("raw,expected", [
    (None, logging.DEBUG),
    ("", logging.DEBUG),
    ("WARNING", logging.WARNING),
    ("debug", logging.DEBUG),
    ("ERROR", logging.ERROR),
    ("20", 20),
    ("bogus", logging.DEBUG),
])
def test_resolve_log_level(monkeypatch, raw, expected):
    if raw is None:
        monkeypatch.delenv(LOG_LEVEL_ENV, raising=False)
    else:
        monkeypatch.setenv(LOG_LEVEL_ENV, raw)
    assert resolve_log_level() == expected


def test_system_info_has_environment_fields():
    info = logger.get_system_info()
    for key in (
        "launcher_version", "install_kind", "os", "architecture",
        "python", "pyside6", "qt", "session_type", "config_path", "log_dir",
    ):
        assert key in info
    content = _log_text()
    assert "Install:" in content
    assert "Python:" in content
    assert "Session:" in content


def test_log_exception_records_traceback():
    try:
        raise RuntimeError("boom-test")
    except RuntimeError as exc:
        logger.log_exception(type(exc), exc, exc.__traceback__)
    content = _log_text()
    assert "Unhandled exception" in content
    assert "RuntimeError: boom-test" in content


def test_build_diagnostics_zip_with_gz_and_sanitized_config(tmp_path):
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    gz_log = log_dir / "cianovalauncher-20260101000000.log.gz"
    with gzip.open(gz_log, "wt", encoding="utf-8") as f:
        f.write("compressed session\n")

    cfg = tmp_path / "config.json"
    cfg.write_text(json.dumps({"token": "shh", "lang": "en"}), encoding="utf-8")
    dst = tmp_path / "diag.zip"

    logger.build_diagnostics_zip(str(dst), log_path=str(gz_log), config_path=str(cfg))

    with zipfile.ZipFile(dst) as zf:
        names = set(zf.namelist())
        assert "logs/cianovalauncher-20260101000000.log" in names
        assert "config.json" in names
        assert "system.txt" in names
        assert "versions.json" in names
        assert zf.read("logs/cianovalauncher-20260101000000.log").decode() == "compressed session\n"
        assert "shh" not in zf.read("config.json").decode()
