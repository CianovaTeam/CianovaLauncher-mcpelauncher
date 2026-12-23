import os
import stat
import time
import threading
from src import constants as c
from src.utils.logger import logger

try:
    from pypresence import Presence
    _HAS_PYPRESENCE = True
except ImportError:
    _HAS_PYPRESENCE = False


_APP_NAME = "CianovaLauncher"
_DETAILS_IDLE = _APP_NAME
_STATE_IDLE = "Browsing launcher"
_DETAILS_PLAYING = _APP_NAME
_STATE_PLAYING_TEMPLATE = "Playing {version}"
_LARGE_IMAGE = "logo"
_LARGE_TEXT = _APP_NAME
_SMALL_IMAGE_PLAYING = "play"
_SMALL_TEXT_PLAYING = "In-Game"


class DiscordRPC:
    def __init__(self, app):
        self.app = app
        self._thread = None
        self._stop_event = None
        self._running = False
        self._rpc = None
        self._lock = threading.Lock()
        self._connected = False
        self._last_presence = None
        self._client_id = None

    @property
    def available(self):
        return _HAS_PYPRESENCE

    def start(self):
        if not self.available:
            return
        if self._thread and self._thread.is_alive():
            return
        custom_id = self.app.config.get(c.CONFIG_KEY_DISCORD_RPC_CLIENT_ID, "").strip()
        self._client_id = custom_id or c.DISCORD_DEFAULT_CLIENT_ID
        if not self._client_id:
            logger.debug("Discord RPC: no DISCORD_DEFAULT_CLIENT_ID configured in constants.py")
            return
        self._running = True
        self._stop_event = threading.Event()
        self._thread = threading.Thread(target=self._run, args=(self._stop_event,), daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False
        if self._stop_event:
            self._stop_event.set()
        thread = self._thread
        with self._lock:
            if self._rpc:
                try:
                    self._rpc.clear()
                except Exception:
                    pass
                try:
                    self._rpc.close()
                except Exception:
                    pass
                self._rpc = None
                self._connected = False
        # Event.wait() in the worker wakes immediately, so this join normally
        # returns at once and prevents an old worker racing a new connection.
        if thread and thread is not threading.current_thread():
            thread.join(timeout=1)
        if thread and not thread.is_alive():
            self._thread = None
            self._stop_event = None

    def _build_presence_kwargs(self, details, state, start, large_image, large_text, small_image, small_text):
        kwargs = dict(details=details)
        if state is not None: kwargs["state"] = state
        if start is not None: kwargs["start"] = start
        if large_image is not None: kwargs["large_image"] = large_image
        if large_text is not None: kwargs["large_text"] = large_text
        if small_image is not None: kwargs["small_image"] = small_image
        if small_text is not None: kwargs["small_text"] = small_text
        return kwargs

    def set_idle(self):
        kwargs = self._build_presence_kwargs(
            details=_DETAILS_IDLE, state=_STATE_IDLE, start=None,
            large_image=None, large_text=None, small_image=None, small_text=None,
        )
        self._queue_presence(**kwargs)
        self._send_presence(**kwargs)

    def set_playing(self, version, start_time):
        kwargs = self._build_presence_kwargs(
            details=_DETAILS_PLAYING, state=_STATE_PLAYING_TEMPLATE.format(version=version),
            start=int(start_time), large_image=_LARGE_IMAGE, large_text=_LARGE_TEXT,
            small_image=_SMALL_IMAGE_PLAYING, small_text=_SMALL_TEXT_PLAYING,
        )
        self._queue_presence(**kwargs)
        self._send_presence(**kwargs)

    def _queue_presence(self, **kwargs):
        with self._lock:
            self._last_presence = (
                kwargs.get("details"), kwargs.get("state"), kwargs.get("start"),
                kwargs.get("large_image"), kwargs.get("large_text"),
                kwargs.get("small_image"), kwargs.get("small_text"),
            )

    def _send_presence(self, **kwargs):
        with self._lock:
            if not self._rpc:
                return
            try:
                self._rpc.update(**kwargs)
            except Exception as e:
                logger.debug(f"Discord RPC direct update failed: {e}")

    def _find_discord_socket(self):
        """Look for Discord's IPC socket in known locations and symlink to standard path."""
        uid = os.getuid()
        runtime_dir = os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{uid}")
        standard = os.path.join(runtime_dir, "discord-ipc-0")

        candidates = [
            standard,
            os.path.join(runtime_dir, "app", "com.discordapp.Discord", "discord-ipc-0"),
            os.path.join(runtime_dir, "app", "com.discordapp.DiscordCanary", "discord-ipc-0"),
            os.path.join(runtime_dir, "app", "com.discordapp.DiscordPTB", "discord-ipc-0"),
            os.path.join(runtime_dir, "app", "com.vesktop.Vesktop", "discord-ipc-0"),
            os.path.join(runtime_dir, "app", "com.github.TheWisker.WebCord", "discord-ipc-0"),
            os.path.join(runtime_dir, "app", "com.armcord.ArmCord", "discord-ipc-0"),
        ]

        for path in candidates:
            try:
                mode = os.stat(path).st_mode
                if stat.S_ISSOCK(mode):
                    if path == standard:
                        break
                    if os.path.lexists(standard):
                        os.unlink(standard)
                    os.symlink(path, standard)
                    break
            except (OSError, FileNotFoundError):
                continue
        else:
            if os.path.lexists(standard):
                try:
                    if not stat.S_ISSOCK(os.stat(standard).st_mode):
                        os.unlink(standard)
                except OSError:
                    os.unlink(standard)

    def _connect(self):
        try:
            self._find_discord_socket()
            rpc = Presence(self._client_id)
            rpc.connect()
            with self._lock:
                if not self._running:
                    try:
                        rpc.close()
                    except Exception:
                        pass
                    return False
                self._rpc = rpc
                self._connected = True
            logger.info("Discord RPC connected")
            return True
        except Exception as e:
            logger.debug(f"Discord RPC connect failed: {e}")
            self._connected = False
            return False

    def _run(self, stop_event):
        retry_interval = 30
        last_retry = 0

        while not stop_event.is_set():
            now = time.time()

            if not self._connected:
                if now - last_retry >= retry_interval:
                    last_retry = now
                    self._connect()
                stop_event.wait(2)
                continue

            with self._lock:
                presence = self._last_presence
                rpc = self._rpc
                if presence and rpc:
                    details, state, start, large_image, large_text, small_image, small_text = presence
                    try:
                        kwargs = dict(details=details)
                        if state is not None:
                            kwargs["state"] = state
                        if start is not None:
                            kwargs["start"] = start
                        if large_image is not None:
                            kwargs["large_image"] = large_image
                        if large_text is not None:
                            kwargs["large_text"] = large_text
                        if small_image is not None:
                            kwargs["small_image"] = small_image
                        if small_text is not None:
                            kwargs["small_text"] = small_text
                        rpc.update(**kwargs)
                    except Exception as e:
                        logger.debug(f"Discord RPC update failed: {e}")
                        self._connected = False
                        try:
                            rpc.close()
                        except Exception:
                            pass
                        self._rpc = None

            stop_event.wait(15)

        with self._lock:
            if self._rpc:
                try:
                    self._rpc.clear()
                    self._rpc.close()
                except Exception:
                    pass
                self._rpc = None
                self._connected = False
            if self._thread is threading.current_thread():
                self._thread = None
                self._stop_event = None
