import asyncio
import multiprocessing
import time
from types import SimpleNamespace

import pytest
from cycapture.audio import AudioDaemon
from cynthia.utils.config import Config
from cynthia.utils.ipc import Client, DaemonUnavailable
from cynthia.utils.namespace import Namespace

from cystream.webrtc import WebRTCDaemon


class EmptyRing:
    def wait_frame(self, sequence, timeout):
        time.sleep(timeout)
        return None


def manager_for(manager, path, classes, settings=None, env=None):
    return SimpleNamespace(
        context=SimpleNamespace(
            config=Config(settings or {}),
            env=Namespace(env or {}),
            args=Namespace({}),
            drive_path=None,
        ),
        uns=manager.Namespace(),
        namespaces=manager.dict(),
        pending_state={},
        ring=EmptyRing(),
        native_ring=EmptyRing(),
        audio_ring=EmptyRing(),
        endpoints={
            cls.__name__: str(path / (cls.__name__ + ".sock")) for cls in classes
        },
    )


async def wait_ready(client, name):
    async with asyncio.timeout(5):
        while True:
            try:
                await client.request(name, "ready", timeout=0.5)
                return
            except DaemonUnavailable:
                await asyncio.sleep(0.05)


def stop(daemons):
    for daemon in daemons:
        daemon.ns.run = False
    for daemon in daemons:
        daemon.process.join(7)
        if daemon.process.is_alive():
            daemon.process.kill()
            daemon.process.join(2)
        daemon.close()


def test_media_children_configure_and_restart_without_hardware(monkeypatch, tmp_path):
    OBSFeedDaemon = pytest.importorskip("cynthia_obs.feed").OBSFeedDaemon
    monkeypatch.setattr("cycapture.audio.find_audio_device", lambda env: None)
    monkeypatch.setattr("cystream.webrtc.shutil.which", lambda name: None)
    classes = [AudioDaemon, OBSFeedDaemon, WebRTCDaemon]
    with multiprocessing.Manager() as manager:
        dman = manager_for(
            manager,
            tmp_path,
            classes,
            {"obsfeed": {"enabled": False}, "webrtc": {"enabled": True}},
        )
        daemons = [cls(dman) for cls in classes]

        async def run():
            client = Client(dman.endpoints, backoff=0)
            for cls in classes:
                await wait_ready(client, cls.__name__)
            assert (await client.request("AudioDaemon", "status"))["capturing"] is False
            assert (await client.request("WebRTCDaemon", "status"))["ready"] is False
            assert await client.request("WebRTCDaemon", "request_feed") == {
                "requested": True
            }
            assert not hasattr(dman.uns, "webrtc_requested")
            result = await client.request(
                "OBSFeedDaemon", "settings", obs_fps=30, obs_height=720
            )
            assert (result["fps"], result["height"]) == (30, 720)
            settings = {
                "obsfeed": {"enabled": False, "port": 5001, "fps": 24, "height": 480},
                "webrtc": {"enabled": False, "port": 8890},
            }
            for name in ("OBSFeedDaemon", "WebRTCDaemon"):
                result = await client.request(
                    name, "configure", settings=settings, revision=1, timeout=8
                )
                assert result["revision"] == 1
                assert not result.get("restart_required", False)
            assert (dman.uns.obs_fps, dman.uns.obs_height) == (24, 480)
            async with asyncio.timeout(2):
                while (await client.request("WebRTCDaemon", "status"))["port"] != 8890:
                    await asyncio.sleep(0.05)
            assert (await client.request("AudioDaemon", "restart", timeout=8))[
                "restarted"
            ]
            settings["obsfeed"]["unknown"] = True
            for revision in (2, 3):
                result = await client.request(
                    "OBSFeedDaemon", "configure", settings=settings, revision=revision
                )
                assert result["restart_required"]

        try:
            asyncio.run(run())
        finally:
            stop(daemons)


def test_webrtc_child_requests_start_feed_without_shared_command(monkeypatch, tmp_path):
    class FakeProcess:
        def __init__(self, *args, **kwargs):
            pass

        def poll(self):
            return None

        def terminate(self):
            pass

        def wait(self, timeout=None):
            return 0

    class FakeFeed:
        def __init__(self, *args, **kwargs):
            self.proc = FakeProcess()

        def stop(self):
            pass

    workdir = tmp_path / "fake-mediamtx"
    workdir.mkdir()
    with multiprocessing.Manager() as manager:
        dman = manager_for(manager, tmp_path, [WebRTCDaemon])
        monkeypatch.setattr("cystream.webrtc.shutil.which", lambda name: "fake")
        monkeypatch.setattr(
            "cystream.webrtc.tempfile.mkdtemp", lambda **kwargs: str(workdir)
        )
        monkeypatch.setattr("cystream.webrtc.subprocess.Popen", FakeProcess)
        monkeypatch.setattr("cystream.webrtc.count_readers", lambda port: 0)
        monkeypatch.setattr("cystream.webrtc.Feed", FakeFeed)
        daemon = WebRTCDaemon(dman)

        async def run():
            client = Client(dman.endpoints, backoff=0)
            await wait_ready(client, "WebRTCDaemon")
            async with asyncio.timeout(5):
                while not (await client.request("WebRTCDaemon", "status"))["ready"]:
                    await asyncio.sleep(0.05)
            assert not dman.uns.webrtc_feeding
            assert await client.request("WebRTCDaemon", "request_feed") == {
                "requested": True
            }
            async with asyncio.timeout(5):
                while not (await client.request("WebRTCDaemon", "status"))["feeding"]:
                    await asyncio.sleep(0.05)
            assert not hasattr(dman.uns, "webrtc_requested")

        try:
            asyncio.run(run())
        finally:
            stop([daemon])
        assert not workdir.exists()
