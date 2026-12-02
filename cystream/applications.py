"""Owner commands for the web stream's frame rate and resolution."""

from typing import Optional

import discord
from cynthia.utils.auth import OwnerGroup
from cynthia.utils.ipc import IPCError
from cynthia.utils.streamcfg import (
    CV_FPS,
    FPS_CHOICES,
    RESOLUTIONS,
    capture_mode,
    fps_names,
    height_names,
    setting,
)
from discord import app_commands

FPS_OPTIONS = [app_commands.Choice(name=f"{f} fps", value=f) for f in FPS_CHOICES]
HEIGHT_OPTIONS = [app_commands.Choice(name=f"{h}p", value=h) for h in RESOLUTIONS]
webstream = OwnerGroup(
    name="webstream", description="Frame rate and resolution of the web stream."
)


async def change(interaction, key, value, label, names):
    if value is None:
        uns = interaction.client.dman.uns
        await interaction.response.send_message(
            f"{label} is `{setting(uns, key)}`. Options: {names}.", ephemeral=True
        )
        return False
    return True


async def apply_stream_setting(interaction, key, value):
    try:
        await interaction.client.dman.request("CYStream", "settings", **{key: value})
    except IPCError as error:
        raise app_commands.CheckFailure(
            f"The stream service isn't ready: {error}"
        ) from error
    interaction.client.config.set(key, value)


def capture_note(interaction):
    height, fps = capture_mode(interaction.client.dman.uns)
    return f"Capture card: {height}p{fps} (CV stays at {CV_FPS} fps)."


@webstream.command(
    name="framerate", description="Show or set the web stream frame rate."
)
@app_commands.describe(fps=f"Frames per second ({fps_names()})")
@app_commands.choices(fps=FPS_OPTIONS)
async def web_framerate(interaction: discord.Interaction, fps: Optional[int] = None):
    """Show or set the web stream frame rate."""
    if await change(interaction, "web_fps", fps, "Web frame rate", fps_names()):
        await interaction.response.defer(thinking=True)
        await apply_stream_setting(interaction, "web_fps", fps)
        await interaction.followup.send(
            f"Web stream is now {fps} fps. {capture_note(interaction)}"
        )


@webstream.command(
    name="resolution", description="Show or set the web stream resolution."
)
@app_commands.describe(height=f"Height ({height_names()})")
@app_commands.choices(height=HEIGHT_OPTIONS)
async def web_resolution(
    interaction: discord.Interaction, height: Optional[int] = None
):
    """Show or set the web stream resolution."""
    if await change(
        interaction, "web_height", height, "Web resolution", height_names()
    ):
        await interaction.response.defer(thinking=True)
        await apply_stream_setting(interaction, "web_height", height)
        await interaction.followup.send(
            f"Web stream is now {height}p. {capture_note(interaction)}"
        )


__application__ = [webstream]
