import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import discord
import pytest
from cynthia.bot.applications.tree import CommandTree
from cynthia.plugins import Plugin, PluginManager
from cynthia.utils.ipc import DaemonUnavailable
from discord import app_commands

from cystream.applications import web_framerate, web_resolution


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
        tree = CommandTree(client)
        try:
            await tree.load_commands()
            assert all(
                tree.get_command(name) is None
                for name in ("obs", "webstream", "twitch", "set_hunt")
            )
            client.plugins.active = {
                "stream": Plugin("stream", "", applications=("cystream.applications",)),
                "obs": Plugin("obs", "", applications=("cynthia_obs.applications",)),
                "twitch": Plugin(
                    "twitch", "", applications=("cynthia_twitch.applications",)
                ),
                "cv": Plugin("cv", "", applications=("cycv.applications",)),
            }
            _, errors = await tree.load_commands()
            assert not errors
            assert all(
                tree.get_command(name) is not None
                for name in ("obs", "webstream", "twitch", "set_hunt")
            )
            assert tree.get_command("set_status") is not None
        finally:
            await client.close()

    asyncio.run(run())
