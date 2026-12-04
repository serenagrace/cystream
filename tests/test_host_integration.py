import asyncio
import socket
from types import SimpleNamespace
from unittest.mock import Mock

import httpx
import pytest
from cynthia.daemons import dman as dman_module
from cynthia.plugins import Plugin, PluginManager
from cynthia.utils.config import Config
from cynthia.utils.ipc import DaemonOperationError
from cynthia.utils.namespace import Namespace


def test_stream_plugin_uses_shared_host_and_recovers(
    tmp_path, monkeypatch, stream_registry
):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    monkeypatch.setattr(dman_module, "_core_modules", lambda *args, **kwargs: [])
    monkeypatch.setattr(
        dman_module.DMan,
        "_create_resources",
        lambda self: self.resources.update(
            {
                "cycapture.video": Mock(),
                "cycapture.native": Mock(),
                "cycapture.audio": Mock(),
            }
        ),
    )
    plugins = PluginManager(tmp_path / "plugins.toml")
    plugins.active = {
        "cycapture": Plugin("cycapture", ""),
        "cyapi": Plugin(
            "cyapi",
            "",
            daemons=("cyapi.web_service:WebHostDaemon",),
            web=("cyapi.routes:create_router",),
        ),
        "cystream": Plugin(
            "cystream",
            "",
            requires=("cycapture", "cyapi"),
            daemons=("cystream.stream:CYStream",),
            web=("cystream.stream:create_router",),
        ),
    }
    context = SimpleNamespace(
        config=Config({"web": {"port": port}}, registry=stream_registry),
        env=Namespace(),
        args=Namespace(),
        drive_path=None,
        plugins=plugins,
    )
    manager = dman_module.DMan(context)

    async def run():
        try:
            await manager.start_services()
            status = await manager.request("CYStream", "status")
            assert status["serving"] is True
            assert (await manager.request("CYStream", "settings", web_fps=24))[
                "web_fps"
            ] == 24
            result = await manager.request(
                "CYStream",
                "configure",
                settings={"cystream": {"fps": 15, "height": 480, "delay_ms": 1500}},
                revision=1,
            )
            assert result["revision"] == 1
            status = await manager.request("CYStream", "status")
            assert (status["web_fps"], status["web_height"]) == (15, 480)
            with pytest.raises(DaemonOperationError):
                await manager.request("CYStream", "settings", web_fps=999)
            async with httpx.AsyncClient() as client:
                url = f"http://127.0.0.1:{port}/video_feed"
                assert (await client.get(url)).status_code == 200
                assert (await manager.request("CYStream", "recover", timeout=25))[
                    "serving"
                ]
                assert (await client.get(url)).status_code == 200
        finally:
            await manager.stop_daemons()

    asyncio.run(run())
    with socket.socket() as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("127.0.0.1", port))
