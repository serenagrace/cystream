import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import discord
import pytest
from cynthia.bot.applications.tree import CommandTree
from cynthia.plugins import Plugin, PluginManager
from cynthia.utils.ipc import DaemonUnavailable
from cynthia.utils.plugin_events import NoticeHandlers
from discord import app_commands
from host_support import cynthia_host, cynthia_ipc

from cystream.applications import web_framerate, web_resolution


@pytest.mark.parametrize(
    "command,value,key",
    [(web_framerate, 24, "web_fps"), (web_resolution, 480, "web_height")],
)
def test_stream_setting_uses_real_host_and_ipc(
    cynthia_host, cynthia_ipc, command, value, key
):
    async def run():
        settings = AsyncMock(return_value={})
        async with cynthia_host() as bot:
            async with cynthia_ipc(bot, {"CYStream": {"settings": settings}}):
                interaction = SimpleNamespace(
                    client=bot,
                    response=SimpleNamespace(defer=AsyncMock()),
                    followup=SimpleNamespace(send=AsyncMock()),
                )
                await command.callback(interaction, value)
                assert bot.config.get(key) == value
                settings.assert_awaited_once_with(**{key: value})
                interaction.followup.send.assert_awaited_once()

    asyncio.run(run())


@pytest.mark.parametrize(
    "command,value,key",
    [(web_framerate, 24, "web_fps"), (web_resolution, 480, "web_height")],
)
def test_stream_commands_apply_in_daemon_before_saving(command, value, key):
    async def run():
        interaction = SimpleNamespace(
            client=SimpleNamespace(
                dman=SimpleNamespace(uns=SimpleNamespace(), request=AsyncMock()),
                config=Mock(),
            ),
            response=SimpleNamespace(defer=AsyncMock()),
            followup=SimpleNamespace(send=AsyncMock()),
        )
        await command.callback(interaction, value)
        interaction.client.dman.request.assert_awaited_once_with(
            "CYStream", "settings", **{key: value}
        )
        interaction.client.config.set.assert_called_once_with(key, value)
        interaction.client.dman.request.side_effect = DaemonUnavailable("offline")
        interaction.client.config.reset_mock()
        with pytest.raises(app_commands.CheckFailure, match="offline"):
            await command.callback(interaction, value)
        interaction.client.config.set.assert_not_called()

    asyncio.run(run())


def test_media_commands_are_loaded_only_from_enabled_plugins():
    pytest.importorskip("cynthia_obs")
    pytest.importorskip("cynthia_twitch")
    pytest.importorskip("cycv")

    async def run():
        client = discord.Client(intents=discord.Intents.none())
        client.plugins = PluginManager()
        client.daemon_notice_handlers = NoticeHandlers()
        tree = CommandTree(client)
        try:
            await tree.load_commands()
            assert all(
                tree.get_command(name) is None
                for name in ("obs", "webstream", "twitch", "set_hunt")
            )
            client.plugins.active = {
                "cystream": Plugin(
                    "cystream", "", applications=("cystream.applications",)
                ),
                "cynthia-obs": Plugin(
                    "cynthia-obs", "", applications=("cynthia_obs.applications",)
                ),
                "cynthia-twitch": Plugin(
                    "cynthia-twitch", "", applications=("cynthia_twitch.applications",)
                ),
                "cycv": Plugin("cycv", "", applications=("cycv.applications",)),
            }
            _, errors = await tree.load_commands()
            assert not errors
            assert all(
                tree.get_command(name) is not None
                for name in ("obs", "webstream", "twitch", "set_hunt")
            )
            assert tree.get_command("set_status") is not None
            assert "cv.shiny" in client.daemon_notice_handlers
        finally:
            await client.close()

    asyncio.run(run())


def test_web_video_commands_apply_through_cystream_before_persisting():
    import asyncio

    from cystream.applications import web_framerate, web_resolution

    class ReadOnlyState:
        def __setattr__(self, key, value):
            raise AssertionError("Bot must not write stream snapshots")

    class Config(dict):
        def set(self, key, value):
            self[key] = value

    calls = []

    async def request(peer, operation, **arguments):
        calls.append(("request", peer, operation, arguments))

    async def defer(**kwargs):
        calls.append(("defer", kwargs))

    async def respond(content, **kwargs):
        calls.append(("response", content, kwargs))

    async def followup(content, **kwargs):
        calls.append(("followup", content, kwargs))

    config = Config()
    interaction = SimpleNamespace(
        client=SimpleNamespace(
            dman=SimpleNamespace(uns=ReadOnlyState(), request=request), config=config
        ),
        response=SimpleNamespace(send_message=respond, defer=defer),
        followup=SimpleNamespace(send=followup),
    )
    asyncio.run(web_framerate.callback(interaction, 24))
    asyncio.run(web_resolution.callback(interaction, 480))
    assert calls[0:2] == [
        ("defer", {"thinking": True}),
        ("request", "CYStream", "settings", {"web_fps": 24}),
    ]
    assert calls[2][0] == "followup" and "24 fps" in calls[2][1]
    assert calls[3:5] == [
        ("defer", {"thinking": True}),
        ("request", "CYStream", "settings", {"web_height": 480}),
    ]
    assert calls[5][0] == "followup" and "480p" in calls[5][1]
    assert config == {"web_fps": 24, "web_height": 480}

    calls.clear()
    asyncio.run(web_framerate.callback(interaction))
    asyncio.run(web_resolution.callback(interaction))
    assert len(calls) == 2
    assert all(
        call[0] == "response" and call[2] == {"ephemeral": True} for call in calls
    )
    assert "Web frame rate" in calls[0][1]
    assert "Web resolution" in calls[1][1]


@pytest.mark.parametrize(
    "command_name,value", [("web_framerate", 24), ("web_resolution", 480)]
)
def test_web_video_command_defers_before_service_failure(command_name, value):
    import asyncio

    from cynthia.utils.ipc import DaemonUnavailable
    from discord import app_commands

    from cystream import applications as stream

    calls = []

    async def defer(**kwargs):
        calls.append("defer")

    async def request(*args, **kwargs):
        calls.append("request")
        raise DaemonUnavailable("offline")

    interaction = SimpleNamespace(
        client=SimpleNamespace(dman=SimpleNamespace(request=request), config=Mock()),
        response=SimpleNamespace(defer=defer),
    )
    with pytest.raises(app_commands.CheckFailure, match="offline"):
        asyncio.run(getattr(stream, command_name).callback(interaction, value))
    assert calls == ["defer", "request"]
    interaction.client.config.set.assert_not_called()
