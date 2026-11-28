"""Version string helpers shared by the update checker and the main window."""
import re

_COMPONENT_RE = re.compile(r"^\d+")


def version_tuple(value):
    """Return ``(major, minor, patch)`` for a version string.

    Tolerates a leading ``v``, missing components and non-numeric suffixes so
    development builds (``0.0.0-dev``) and tags (``v4.0.0``) compare cleanly.
    Unparseable components count as 0.
    """
    parts = str(value or "").strip().lstrip("vV").split(".")
    result = []
    for part in (parts + ["0", "0"])[:3]:
        match = _COMPONENT_RE.match(part.strip())
        result.append(int(match.group()) if match else 0)
    return tuple(result)


def is_dev_build(value) -> bool:
    """Return True for local/dev builds (``0.0.0-dev``).

    Dev builds must not prompt for updates: their version sorts below every
    release, so the remote check would always report an "update available".
    """
    return str(value or "").strip().lower().endswith("-dev")

