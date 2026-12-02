import asyncio
import gzip
import socket
import sys
from types import ModuleType, SimpleNamespace

import httpx
from cynthia.utils.config import Config
from cynthia.utils.drive import Drive
from cynthia.web_service import WebHostDaemon
from fastapi import APIRouter


def available_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def test_stream_access_log_survives_host_restart(tmp_path, monkeypatch):
    module = ModuleType("test_stream_access_log_exports")
    router = APIRouter()
    router.add_api_route("/status", lambda: "ok")
    from contextlib import asynccontextmanager

    from cystream.access_log import access_log

    @asynccontextmanager
    async def lifespan(app):
        with access_log(drive):
            yield

    router.lifespan_context = lifespan
    drive = Drive(tmp_path)
    module.create = lambda context: router
    monkeypatch.setitem(sys.modules, module.__name__, module)

    async def run():
        port = available_port()
        service = object.__new__(WebHostDaemon)
        service.context = SimpleNamespace(
            config=Config({"web": {"port": port}}), drive=Drive(tmp_path)
        )
        service.ns = SimpleNamespace()
        service._web_plugins = (
            ("cystream", ("test_stream_access_log_exports:create",), ()),
        )
        service._all_plugins = {"cystream"}
        await service.initialize()
        try:
            async with httpx.AsyncClient() as client:
                await client.get(f"http://127.0.0.1:{port}/status")
                await service.restart()
                await client.get(f"http://127.0.0.1:{port}/status")
        finally:
            await service.shutdown()

    asyncio.run(run())
    with gzip.open(tmp_path / "uvicorn_access.log.gz", "rt") as log:
        assert log.read().count('"GET /status HTTP/1.1" 200') == 2
