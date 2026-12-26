import faulthandler
import glob
import gzip
import json
import logging
import os
import platform
import re
import shlex
import shutil
import sys
import threading
import traceback
import zipfile
from datetime import datetime
from src import constants as c
from src.utils.process_utils import is_running_in_flatpak, get_flatpak_app_id


MAX_LOG_BYTES = 5 * 1024 * 1024  # legacy reference (rotation no longer used)
MAX_LOG_FILES = 30  # keep at most this many session logs
MAX_UNCOMPRESSED_LOGS = 5  # newest logs stay plain; older ones get gzipped
MAX_TOTAL_LOG_BYTES = 250 * 1024 * 1024  # total retention cap across logs
MAX_GAME_LOG_BYTES = 50 * 1024 * 1024  # 50 MB cap for game stdout/stderr in the session log
GAME_LOG_KEEP_BYTES = 45 * 1024 * 1024  # keep newest ~45 MB when trimming
GAME_LOG_TRIM_INTERVAL = 2.0  # seconds between size checks while the game runs
LOG_LEVEL_ENV = "CIANOVA_LOG_LEVEL"
LOG_FORMAT = "%(asctime)s,%(msecs)03d %(levelname)s [%(module)s] %(message)s"
LOG_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

_REDACTED = "<redacted>"
_SECRET_KEY_FRAGMENTS = (
    "token", "secret", "password", "passwd", "pwd", "cookie", "authorization",
    "credential", "email", "api_key", "apikey", "signature",
)
_PRIVATE_CONFIG_KEYS = {"custom_env_vars"}
_EMAIL_RE = re.compile(r"(?<![\w.+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_HEADER_RE = re.compile(
    r"(?im)\b(Authorization|Proxy-Authorization|Cookie|Set-Cookie)\s*:\s*[^\r\n]*"
)
_KV_RE = re.compile(
    r"(?i)(\b[A-Za-z0-9_.-]*(?:token|secret|password|passwd|pwd|authorization|"
    r"cookie|email|credential|api[_-]?key|signature)[A-Za-z0-9_.-]*\b)"
    r"(\s*['\"]?\s*[:=]\s*)(['\"]?)([^'\"\s,;&}\]]+)\3"
)
_CLI_TOKEN_RE = re.compile(r"(?<!\S)(-t)\s+(\S+)")


def redact(value):
    """Return *value* as text with emails, tokens, cookies and secrets masked."""
    if value is None:
        return value
    try:
        text = value if isinstance(value, str) else str(value)
    except Exception:
        return _REDACTED
    text = _HEADER_RE.sub(lambda m: f"{m.group(1)}: {_REDACTED}", text)
    text = _CLI_TOKEN_RE.sub(lambda m: f"{m.group(1)} {_REDACTED}", text)
    text = _KV_RE.sub(
        lambda m: f"{m.group(1)}{m.group(2)}{m.group(3)}{_REDACTED}{m.group(3)}",
        text,
    )
    text = _EMAIL_RE.sub("<email>", text)
    return text


def _is_secret_key(key):
    lower = str(key or "").lower()
    if lower in _PRIVATE_CONFIG_KEYS:
        return True
    return any(frag in lower for frag in _SECRET_KEY_FRAGMENTS)


def sanitize_config(value, key=""):
    """Recursively redact sensitive values from a config structure."""
    if key and _is_secret_key(key):
        return _REDACTED
    if isinstance(value, dict):
        return {k: sanitize_config(v, k) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [sanitize_config(v, key) for v in value]
    if isinstance(value, str):
        return redact(value)
    return value


class RedactingFormatter(logging.Formatter):
    """Formatter that applies :func:`redact` to every emitted record."""

    def format(self, record):
        return redact(super().format(record))


def resolve_log_level(default=logging.DEBUG):
    """Return the level configured through ``CIANOVA_LOG_LEVEL``."""
    raw = os.environ.get(LOG_LEVEL_ENV, "").strip()
    if not raw:
        return default
    if raw.isdigit():
        try:
            return int(raw)
        except ValueError:
            return default
    level = getattr(logging, raw.upper(), None)
    if isinstance(level, int):
        return level
    return default


def default_config_path():
    """Return the launcher config path for the current install format."""
    home = os.path.expanduser("~")
    if is_running_in_flatpak():
        fid = get_flatpak_app_id() or c.DEFAULT_FLATPAK_ID
        return os.path.join(home, c.FLATPAK_DATA_DIR, fid, "data", c.CONFIG_FILE_NAME)
    return os.path.join(home, c.LOCAL_SHARE_DIR, c.CONFIG_FILE_NAME)


def detect_install_kind():
    """Return ``flatpak``, ``appimage``, ``portable`` or ``source``."""
    if is_running_in_flatpak():
        return "flatpak"
    if os.environ.get("APPIMAGE"):
        return "appimage"
    if getattr(sys, "frozen", False):
        return "portable"
    return "source"


def _read_text_file(path):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return f.read().strip()
    except OSError:
        return ""


class _GameLogLimiter(threading.Thread):
    """Bounds the session log while the game appends verbose output to it.

    The game inherits an append fd to the log file. Once the file exceeds
    MAX_GAME_LOG_BYTES this thread shifts the newest GAME_LOG_KEEP_BYTES to
    the front of the same inode, so verbose WebRTC debug logs
    (MCPELAUNCHER_WEBRTC_DEBUG=1) can never grow without bound.
    """

    def __init__(self, path, process=None, max_bytes=MAX_GAME_LOG_BYTES,
                 keep_bytes=GAME_LOG_KEEP_BYTES, interval=GAME_LOG_TRIM_INTERVAL):
        super().__init__(daemon=True, name="GameLogLimiter")
        self._max_bytes = max_bytes
        self._keep_bytes = keep_bytes
        self._interval = interval
        self._process = process
        self._stop_event = threading.Event()
        self._fd = None
        try:
            # Deliberately opened without O_APPEND so os.pwrite() honours offsets.
            self._fd = os.open(path, os.O_RDWR)
        except OSError:
            pass

    def stop(self):
        self._stop_event.set()

    def run(self):
        if self._fd is None:
            return
        try:
            while not self._stop_event.is_set():
                self.trim_if_needed()
                proc = self._process
                if proc is not None and proc.poll() is not None:
                    self.trim_if_needed()
                    break
                if self._stop_event.wait(self._interval):
                    break
        finally:
            try:
                os.close(self._fd)
            except OSError:
                pass
            self._fd = None

    def _pwrite_all(self, data, offset):
        written = 0
        while written < len(data):
            written += os.pwrite(self._fd, data[written:], offset + written)

    def trim_if_needed(self):
        if self._fd is None:
            return
        try:
            size = os.fstat(self._fd).st_size
            if size <= self._max_bytes:
                return
            keep = min(self._keep_bytes, size)
            start = size - keep
            chunk_size = 1024 * 1024
            read_pos = start
            write_pos = 0
            while read_pos < size:
                data = os.pread(self._fd, min(chunk_size, size - read_pos), read_pos)
                if not data:
                    break
                self._pwrite_all(data, write_pos)
                read_pos += len(data)
                write_pos += len(data)
            # Preserve anything the game appended while we were copying.
            new_size = os.fstat(self._fd).st_size
            if new_size > size:
                read_pos = size
                while read_pos < new_size:
                    data = os.pread(self._fd, min(chunk_size, new_size - read_pos), read_pos)
                    if not data:
                        break
                    self._pwrite_all(data, write_pos)
                    read_pos += len(data)
                    write_pos += len(data)
            os.ftruncate(self._fd, write_pos)
        except OSError:
            pass


class Logger:
    _instance = None
    _initialized = False

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(Logger, cls).__new__(cls)
            cls._instance.logger = logging.getLogger("CianovaLauncher")
        return cls._instance

    @staticmethod
    def default_log_dir():
        """Return the Flatpak-aware directory where launcher logs live."""
        if is_running_in_flatpak():
            fid = get_flatpak_app_id() or c.DEFAULT_FLATPAK_ID
            return os.path.join(
                os.path.expanduser("~"), c.FLATPAK_DATA_DIR, fid,
                c.MCPELAUNCHER_DATA_SUBDIR, "logs",
            )
        return os.path.join(os.path.expanduser("~"), c.LOCAL_SHARE_DIR, "logs")

    @property
    def log_dir(self):
        """Actual directory in use (including fallback), or the default one."""
        actual = getattr(self, "_log_dir", None)
        return actual if actual else self.default_log_dir()

    def init(self, log_dir=None):
        if self._initialized:
            return

        if log_dir is None:
            log_dir = self.default_log_dir()
        if not os.path.exists(log_dir):
            try:
                os.makedirs(log_dir, exist_ok=True)
            except Exception:
                log_dir = "."  # Fallback

        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        log_file = os.path.join(log_dir, f"cianovalauncher-{timestamp}.log")

        self.logger = logging.getLogger("CianovaLauncher")
        self.logger.setLevel(logging.DEBUG)
        self.logger.propagate = False
        # Avoid duplicate handlers if init() is retried after a failed attempt.
        for old_handler in list(self.logger.handlers):
            self.logger.removeHandler(old_handler)
            try:
                old_handler.close()
            except Exception:
                pass

        env_level = resolve_log_level(default=None)

        # Plain FileHandler: never rotate the session inode, because the game
        # inherits an append fd to it (rotation would detach game output).
        file_handler = None
        try:
            file_handler = logging.FileHandler(
                log_file, mode="a", encoding="utf-8", delay=False,
            )
        except Exception as exc:
            # Directory may exist but not be writable: try current directory.
            fallback_dir = "."
            fallback_file = os.path.join(
                fallback_dir, f"cianovalauncher-{timestamp}.log"
            )
            try:
                file_handler = logging.FileHandler(
                    fallback_file, mode="a", encoding="utf-8", delay=False,
                )
                log_dir = fallback_dir
                log_file = fallback_file
            except Exception as exc2:
                print(f"Error creating log file: {exc} / fallback: {exc2}")

        if file_handler is not None:
            file_handler.setLevel(env_level if env_level is not None else logging.DEBUG)
            file_handler.setFormatter(RedactingFormatter(LOG_FORMAT, datefmt=LOG_DATE_FORMAT))
            self.logger.addHandler(file_handler)
            self._file_handler = file_handler

        # Console handler
        console_handler = logging.StreamHandler()
        console_handler.setLevel(env_level if env_level is not None else logging.INFO)
        console_handler.setFormatter(RedactingFormatter("%(levelname)s: %(message)s"))
        self.logger.addHandler(console_handler)

        self._log_dir = log_dir
        self._log_file = log_file
        self._initialized = True
        self._enable_faulthandler()
        self.prune_logs()
        self.log_system_info()

    def _enable_faulthandler(self):
        """Dump fatal interpreter crashes (segfaults) into the session log."""
        try:
            self._faulthandler_file = open(self._log_file, "ab", buffering=0)
            faulthandler.enable(file=self._faulthandler_file, all_threads=True)
        except Exception:
            self._faulthandler_file = None

    def prune_logs(self, max_files=None, max_uncompressed=None, max_total_bytes=None):
        """Apply retention: clean legacy rotations, compress old logs, cap size."""
        if max_files is None:
            max_files = MAX_LOG_FILES
        if max_uncompressed is None:
            max_uncompressed = MAX_UNCOMPRESSED_LOGS
        if max_total_bytes is None:
            max_total_bytes = MAX_TOTAL_LOG_BYTES

        log_dir = getattr(self, "_log_dir", None)
        if not log_dir or not os.path.isdir(log_dir):
            return

        current = os.path.basename(self._log_file) if getattr(self, "_log_file", None) else None

        # Legacy RotatingFileHandler backups (.log.1, .log.2, ...)
        for legacy in glob.glob(os.path.join(log_dir, "cianovalauncher-*.log.*")):
            suffix = os.path.basename(legacy).rsplit(".log.", 1)[-1]
            if suffix.isdigit():
                try:
                    os.remove(legacy)
                except OSError:
                    pass

        def _log_files(ext):
            return sorted(
                glob.glob(os.path.join(log_dir, f"cianovalauncher-*{ext}")),
                key=os.path.basename, reverse=True,
            )

        # Compress everything except the newest uncompressed sessions.
        plain_logs = _log_files(".log")
        for old in plain_logs[max_uncompressed:]:
            if current and os.path.basename(old) == current:
                continue
            gz_path = old + ".gz"
            try:
                with open(old, "rb") as src, gzip.open(gz_path, "wb", compresslevel=6) as dst:
                    shutil.copyfileobj(src, dst)
                os.remove(old)
            except OSError:
                try:
                    if os.path.exists(gz_path):
                        os.remove(gz_path)
                except OSError:
                    pass

        # Keep at most max_files logs (plain + compressed), newest names first.
        all_logs = sorted(
            _log_files(".log") + _log_files(".log.gz"),
            key=os.path.basename, reverse=True,
        )
        for old in all_logs[max_files:]:
            if current and os.path.basename(old) == current:
                continue
            try:
                os.remove(old)
            except OSError:
                pass

        # Enforce total size budget, deleting the oldest logs first.
        remaining = sorted(
            _log_files(".log") + _log_files(".log.gz"),
            key=os.path.basename,
        )
        sizes = {}
        total = 0
        for path in remaining:
            try:
                sizes[path] = os.path.getsize(path)
                total += sizes[path]
            except OSError:
                sizes[path] = 0
        for path in remaining:
            if total <= max_total_bytes:
                break
            if current and os.path.basename(path) == current:
                continue
            try:
                os.remove(path)
                total -= sizes.get(path, 0)
            except OSError:
                pass

    def _collect_system_info(self):
        info = {
            "launcher_version": c.VERSION_LAUNCHER,
            "install_kind": detect_install_kind(),
            "os": f"{platform.system()} {platform.release()} ({platform.version()})",
            "architecture": platform.machine(),
        }

        if platform.system() == "Linux":
            distro = "Unknown"
            try:
                with open("/etc/os-release") as f:
                    for line in f:
                        if line.startswith("PRETTY_NAME="):
                            distro = line.split("=", 1)[1].strip().strip('"')
            except Exception:
                self.debug("Could not read distro info from /etc/os-release", exc_info=True)
            info["distro"] = distro

        cpu = "Unknown"
        ram = "Unknown"
        cpu_flags = []
        try:
            if os.path.exists("/proc/cpuinfo"):
                with open("/proc/cpuinfo") as f:
                    content = f.read()
                    m_model = re.search(r"model name\s*:\s*(.*)", content)
                    if m_model:
                        cpu = m_model.group(1).strip()
                    m_flags = re.search(r"flags\s*:\s*(.*)", content)
                    if m_flags:
                        cpu_flags = m_flags.group(1).split()
            if os.path.exists("/proc/meminfo"):
                with open("/proc/meminfo") as f:
                    m_mem = re.search(r"MemTotal:\s*(\d+)\s*kB", f.read())
                    if m_mem:
                        ram = f"{int(m_mem.group(1)) / 1024 / 1024:.2f} GB"
        except Exception:
            self.debug("Could not read CPU/RAM info from /proc", exc_info=True)
        info["cpu"] = cpu
        info["ram"] = ram

        important_flags = ["sse", "sse2", "ssse3", "sse4_1", "sse4_2", "popcnt", "avx", "avx2", "aes"]
        info["cpu_instructions"] = ", ".join(
            f.upper() for f in cpu_flags if f.lower() in important_flags
        )

        board_vendor = "Unknown"
        board_name = "Unknown"
        try:
            if os.path.exists("/sys/class/dmi/id/board_vendor"):
                board_vendor = _read_text_file("/sys/class/dmi/id/board_vendor")
            if os.path.exists("/sys/class/dmi/id/board_name"):
                board_name = _read_text_file("/sys/class/dmi/id/board_name")
        except Exception:
            self.debug("Could not read motherboard info from /sys/class/dmi", exc_info=True)
        info["motherboard"] = f"{board_vendor} {board_name}"

        try:
            from src.utils.process_utils import query_glxinfo_map
            in_flatpak = is_running_in_flatpak()
            # One glxinfo run for both fields: it creates a GL context and
            # can take hundreds of ms, so never launch it twice at startup.
            gpu_info = query_glxinfo_map(
                ("OpenGL version string", "OpenGL ES profile version"),
                running_in_flatpak=in_flatpak,
                timeout=3, host_timeout=5,
            )
            info["gpu_opengl"] = gpu_info["OpenGL version string"]
            info["gpu_opengl_es"] = gpu_info["OpenGL ES profile version"]
        except Exception:
            info["gpu_opengl"] = "Unknown"
            info["gpu_opengl_es"] = "Unknown"

        info["python"] = platform.python_version()
        pyside_ver = qt_ver = "Unknown"
        try:
            import PySide6
            pyside_ver = getattr(PySide6, "__version__", "Unknown")
            from PySide6 import QtCore
            qt_ver = QtCore.qVersion()
        except Exception:
            pass
        info["pyside6"] = pyside_ver
        info["qt"] = qt_ver

        session_type = os.environ.get("XDG_SESSION_TYPE", "").strip()
        if not session_type:
            if os.environ.get("WAYLAND_DISPLAY"):
                session_type = "wayland"
            elif os.environ.get("DISPLAY"):
                session_type = "x11"
        info["session_type"] = session_type or "unknown"
        info["desktop"] = os.environ.get("XDG_CURRENT_DESKTOP", "Unknown")
        info["locale"] = (
            os.environ.get("LC_ALL")
            or os.environ.get("LANG")
            or "Unknown"
        )
        info["config_path"] = default_config_path()
        info["log_dir"] = self.log_dir
        info["executable"] = sys.executable
        return info

    def get_system_info(self):
        if not hasattr(self, "_system_info"):
            self._system_info = self._collect_system_info()
        return dict(self._system_info)

    def system_info_text(self):
        info = self.get_system_info()
        lines = [f"{key}: {value}" for key, value in info.items()]
        return "\n".join(lines) + "\n"

    def log_system_info(self):
        info = self._collect_system_info()
        self._system_info = info
        self.info(f"=== CIANOVALAUNCHER v{c.VERSION_LAUNCHER} SESSION START ===")
        self.info(f"Install: {info.get('install_kind', 'unknown')}")
        self.info(f"OS: {info.get('os', '')}")
        if "distro" in info:
            self.info(f"Distro: {info['distro']}")
        self.info(f"Architecture: {info.get('architecture', '')}")
        self.info(
            f"Python: {info.get('python', '')} | PySide6: {info.get('pyside6', '')} | Qt: {info.get('qt', '')}"
        )
        self.info(
            f"Session: {info.get('session_type', '')} ({info.get('desktop', '')}) | Locale: {info.get('locale', '')}"
        )
        self.info(f"Config: {info.get('config_path', '')}")
        self.info(f"Log dir: {info.get('log_dir', '')}")
        self.info(f"CPU: {info.get('cpu', '')}")
        self.info(f"RAM: {info.get('ram', '')}")
        self.info(f"CPU Instructions: {info.get('cpu_instructions', '')}")
        self.info(f"Motherboard: {info.get('motherboard', '')}")
        self.info(f"GPU OpenGL: {info.get('gpu_opengl', '')}")
        self.info(f"GPU OpenGL ES: {info.get('gpu_opengl_es', '')}")
        self.info("==========================================")

    @property
    def log_file(self):
        return getattr(self, '_log_file', None)

    def open_game_output(self, mode="a"):
        if self._log_file:
            return open(self._log_file, mode, encoding="utf-8", errors="replace")
        return None

    def start_game_log_limiter(self, process=None):
        """Start the background size limiter for the current session log."""
        if not self._log_file:
            return None
        old = getattr(self, "_game_log_limiter", None)
        if old is not None and old.is_alive():
            old.stop()
        limiter = _GameLogLimiter(self._log_file, process)
        limiter.start()
        self._game_log_limiter = limiter
        return limiter

    # ── Exception / Qt hooks ─────────────────────────────────────

    def log_exception(self, exc_type, exc_value, exc_tb, context="Unhandled exception"):
        """Log a full traceback with the configured redacting formatter."""
        try:
            if issubclass(exc_type, KeyboardInterrupt):
                return
        except Exception:
            pass
        detail = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        self.logger.critical("%s:\n%s", context, detail.rstrip(), stacklevel=2)

    def install_exception_hooks(self):
        """Install sys/threading/Qt hooks that log crashes into the session log."""
        if not getattr(self, "_hooks_installed", False):
            self._prev_excepthook = sys.excepthook

            def _hook(exc_type, exc_value, exc_tb):
                try:
                    self.log_exception(exc_type, exc_value, exc_tb)
                except Exception:
                    pass
                try:
                    self._prev_excepthook(exc_type, exc_value, exc_tb)
                except Exception:
                    pass

            sys.excepthook = _hook

            self._prev_threading_excepthook = getattr(threading, "excepthook", None)

            def _thread_hook(args):
                try:
                    thread_name = args.thread.name if getattr(args, "thread", None) else "unknown"
                    self.log_exception(
                        args.exc_type, args.exc_value, args.exc_traceback,
                        context=f"Unhandled exception in thread {thread_name}",
                    )
                except Exception:
                    pass
                prev = self._prev_threading_excepthook
                if prev:
                    try:
                        prev(args)
                    except Exception:
                        pass

            threading.excepthook = _thread_hook
            self._hooks_installed = True

        self.install_qt_message_handler()

    def install_qt_message_handler(self):
        """Route Qt warnings/criticals through the redacting logger."""
        if getattr(self, "_qt_handler_installed", False):
            return self._prev_qt_handler
        try:
            from PySide6.QtCore import qInstallMessageHandler, QtMsgType
        except Exception:
            return None

        def _qt_handler(mode, context, message):
            try:
                if mode == QtMsgType.QtDebugMsg:
                    level = logging.DEBUG
                elif mode == QtMsgType.QtInfoMsg:
                    level = logging.INFO
                elif mode == QtMsgType.QtWarningMsg:
                    level = logging.WARNING
                elif mode == QtMsgType.QtCriticalMsg:
                    level = logging.ERROR
                else:
                    level = logging.CRITICAL
                self.logger.log(level, "[Qt] %s", message, stacklevel=2)
            except Exception:
                pass

        self._qt_handler_ref = _qt_handler
        self._prev_qt_handler = qInstallMessageHandler(_qt_handler)
        self._qt_handler_installed = True
        return self._prev_qt_handler

    # ── Helper subprocess logging ────────────────────────────────

    def log_helper_command(self, label, cmd):
        try:
            text = shlex.join([str(part) for part in cmd])
        except Exception:
            text = " ".join(str(part) for part in cmd)
        self.logger.debug("Helper %s command: %s", label, redact(text), stacklevel=2)

    def log_helper_result(self, label, returncode, stderr="", stdout_tail=""):
        err_text = redact((stderr or "").strip())
        if len(err_text) > 2000:
            err_text = "…" + err_text[-2000:]
        out_text = redact((stdout_tail or "").strip())
        if len(out_text) > 2000:
            out_text = "…" + out_text[-2000:]
        if returncode == 0:
            extra = f" stderr={err_text}" if err_text else ""
            self.logger.debug(
                "Helper %s finished code=0%s", label, extra, stacklevel=2,
            )
        else:
            extra = f" stderr={err_text}" if err_text else ""
            out = f" stdout={out_text}" if out_text else ""
            self.logger.warning(
                "Helper %s failed code=%s%s%s", label, returncode, extra, out,
                stacklevel=2,
            )

    # ── Diagnostics bundle ───────────────────────────────────────

    def build_diagnostics_zip(self, dst_path, log_path=None, config_path=None):
        """Write a support bundle: selected log, sanitized config, system info."""
        log_path = log_path or self._log_file
        config_path = config_path or default_config_path()

        config_data = {}
        if config_path and os.path.isfile(config_path):
            try:
                with open(config_path, "r", encoding="utf-8") as f:
                    config_data = json.load(f)
            except Exception as exc:
                config_data = {"_error": str(exc)}

        with zipfile.ZipFile(dst_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            if log_path and os.path.isfile(log_path):
                base = os.path.basename(log_path)
                if log_path.endswith(".gz"):
                    try:
                        with gzip.open(log_path, "rb") as f:
                            zf.writestr("logs/" + base[:-3], f.read())
                    except OSError:
                        pass
                else:
                    zf.write(log_path, "logs/" + base)
            zf.writestr(
                "config.json",
                json.dumps(sanitize_config(config_data), indent=2, ensure_ascii=False),
            )
            zf.writestr("system.txt", self.system_info_text())
            info = self.get_system_info()
            versions = {
                "launcher": info.get("launcher_version"),
                "install_kind": info.get("install_kind"),
                "python": info.get("python"),
                "pyside6": info.get("pyside6"),
                "qt": info.get("qt"),
                "os": info.get("os"),
                "distro": info.get("distro"),
                "architecture": info.get("architecture"),
            }
            zf.writestr("versions.json", json.dumps(versions, indent=2, ensure_ascii=False))
        return dst_path

    # ── Logging helpers ──────────────────────────────────────────

    def info(self, msg, *args, **kwargs):
        kwargs.setdefault("stacklevel", 2)
        self.logger.info(msg, *args, **kwargs)

    def error(self, msg, *args, **kwargs):
        kwargs.setdefault("stacklevel", 2)
        self.logger.error(msg, *args, **kwargs)

    def warning(self, msg, *args, **kwargs):
        kwargs.setdefault("stacklevel", 2)
        self.logger.warning(msg, *args, **kwargs)

    def debug(self, msg, *args, **kwargs):
        kwargs.setdefault("stacklevel", 2)
        self.logger.debug(msg, *args, **kwargs)

    def critical(self, msg, *args, **kwargs):
        kwargs.setdefault("stacklevel", 2)
        self.logger.critical(msg, *args, **kwargs)

    def exception(self, msg, *args, **kwargs):
        kwargs.setdefault("stacklevel", 2)
        self.logger.exception(msg, *args, **kwargs)


# Global instance
logger = Logger()
