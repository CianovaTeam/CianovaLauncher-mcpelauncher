"""Tests del helper de comparación de versiones (dev builds y tags)."""
import pytest

from src.utils.versions import version_tuple


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("4.0.0", (4, 0, 0)),
        ("v4.0.0", (4, 0, 0)),
        ("V4.1.2", (4, 1, 2)),
        ("0.0.0-dev", (0, 0, 0)),
        ("3.2", (3, 2, 0)),
        ("4", (4, 0, 0)),
        ("", (0, 0, 0)),
        (None, (0, 0, 0)),
        ("4.0.0-beta.2", (4, 0, 0)),
        ("  3.1.0  ", (3, 1, 0)),
    ],
)
def test_version_tuple_is_lenient(raw, expected):
    assert version_tuple(raw) == expected


def test_release_version_compares_greater_than_dev_build():
    assert version_tuple("v4.0.0") > version_tuple("0.0.0-dev")


def test_same_version_compares_equal():
    assert version_tuple("v4.0.0") == version_tuple("4.0.0")
