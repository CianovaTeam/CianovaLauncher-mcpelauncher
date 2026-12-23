"""Discord Rich Presence transitions and game-monitor reset."""
from types import SimpleNamespace

from src.core.discord_rpc import DiscordRPC
from src.gui.main_window import CianovaLauncherApp


class FakePresence:
    def __init__(self, client_id):
        self.client_id = client_id
        self.updates = []
        self.cleared = False
        self.closed = False

    def connect(self):
        pass

    def update(self, **kwargs):
        self.updates.append(kwargs)

    def clear(self):
        self.cleared = True

    def close(self):
        self.closed = True


def _connected_rpc():
    rpc = DiscordRPC(SimpleNamespace(config={}))
    fake = FakePresence("123")
    rpc._rpc = fake
    rpc._connected = True
    return rpc, fake


def test_set_playing_then_idle_updates_presence():
    rpc, fake = _connected_rpc()

    rpc.set_playing("1.26.71 APK", 1000)
    rpc.set_idle()

    assert len(fake.updates) == 2
    assert fake.updates[0]["state"] == "Playing 1.26.71 APK"
    assert fake.updates[0]["start"] == 1000
    assert fake.updates[1]["state"] == "Browsing launcher"
    assert "start" not in fake.updates[1]


def test_stop_clears_and_closes_presence():
    rpc, fake = _connected_rpc()

    rpc.stop()

    assert fake.cleared is True
    assert fake.closed is True
    assert rpc._rpc is None


class _Process:
    def __init__(self, rc):
        self.rc = rc

    def poll(self):
        return self.rc


class _Monitor:
    def __init__(self):
        self.stopped = False

    def stop(self):
        self.stopped = True


class _PlayTab:
    def __init__(self):
        self.statuses = []

    def set_game_status(self, running):
        self.statuses.append(running)


class _RpcRecorder:
    def __init__(self):
        self.idle_calls = 0

    def set_idle(self):
        self.idle_calls += 1


class _MainWindowStub:
    def __init__(self, rc):
        self._game_process = _Process(rc)
        self._game_monitor = _Monitor()
        self.play_tab = _PlayTab()
        self._discord_rpc = _RpcRecorder()

    def _set_persistent_game_indicator(self, running):
        pass


def test_game_exit_resets_discord_presence_to_idle():
    stub = _MainWindowStub(rc=0)

    CianovaLauncherApp._check_game_process(stub)

    assert stub._game_process is None
    assert stub._game_monitor.stopped is True
    assert stub.play_tab.statuses == [False]
    assert stub._discord_rpc.idle_calls == 1


def test_running_game_keeps_discord_presence():
    stub = _MainWindowStub(rc=None)

    CianovaLauncherApp._check_game_process(stub)

    assert stub._game_process is not None
    assert stub._game_monitor.stopped is False
    assert stub._discord_rpc.idle_calls == 0
