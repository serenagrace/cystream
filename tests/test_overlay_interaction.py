from types import SimpleNamespace

import pytest
from cynthia.utils.drive import Drive
from fastapi.testclient import TestClient

from cystream.stream import app_version, create_app


def uns(**values):
    state = dict(
        web_viewers=0,
        obs_active=False,
        web_fps=30,
        web_height=720,
        obs_fps=60,
        obs_height=1080,
    )
    return SimpleNamespace(**{**state, **values})


def test_overlay_panes_and_chat_endpoint(tmp_path):
    from cycapture.frames import FrameRing

    ring = FrameRing((72, 128, 3))
    app = create_app(Drive(tmp_path), SimpleNamespace(run=True), uns(), ring)
    with TestClient(app) as client:
        inputs = client.get("/pane/inputs")
        assert inputs.status_code == 200 and 'id="DPAD_UP"' in inputs.text
        assert client.get("/pane/chat").status_code == 200
        assert client.get("/pane/nope").status_code == 404
        watermark = client.get("/pane/watermark").text
        assert "Cynthia (<!--VERSION-->)" not in watermark
        assert f"Cynthia ({app_version()})" in watermark
        assert client.get("/api/twitch_chat").json() == {"messages": []}
        stats = client.get("/api/stream_stats").json()
    ring.close(unlink=True)
    assert (stats["web_fps"], stats["obs_height"], stats["cv_fps"]) == (30, 1080, 30)


def test_chat_pane_dropdown_user_and_full_clear_without_twitch_access(
    tmp_path, monkeypatch
):
    pytest.importorskip("cynthia_twitch")
    import asyncio
    from unittest.mock import AsyncMock

    from cycapture.frames import FrameRing
    from cynthia_twitch import applications as twitch
    from cynthia_twitch import chat as twitchchat
    from cynthia_twitch.chat import TwitchChat, clear_pane

    now = [1000.0]
    monkeypatch.setattr(twitchchat.time, "time", lambda: now[0])
    state = uns()
    state.twitch_chat_messages = []

    def receive(kind, message):
        if kind == "message":
            state.twitch_chat_messages.append(dict(message))

    chat = TwitchChat("chan", listener=receive)

    def say(login, message_id, text):
        chat.handle(
            f"@display-name={login};id={message_id} "
            f":{login}!{login}@x PRIVMSG #chan :{text}"
        )

    say("ash", "a1", "hi")
    say("gary", "g1", "hello")
    say("ash", "a2", "remove me")
    response = SimpleNamespace(send_message=AsyncMock(), defer=AsyncMock())
    followup = SimpleNamespace(send=AsyncMock())

    async def request(peer, operation, **arguments):
        assert (peer, operation) == ("TwitchDaemon", "chat_clear")
        arguments.pop("timeout", None)
        clear_pane(state, **arguments)
        return []

    owner = SimpleNamespace(
        client=SimpleNamespace(dman=SimpleNamespace(uns=state, request=request)),
        user=SimpleNamespace(id=1),
        response=response,
        followup=followup,
        edit_original_response=AsyncMock(),
    )

    async def pick_message():
        await twitch.clearchat.callback(owner)
        view = followup.send.call_args.kwargs["view"]
        assert [option.value for option in view.messages.options] == ["a2", "g1", "a1"]
        stranger = SimpleNamespace(user=SimpleNamespace(id=2), response=response)
        assert not await view.interaction_check(stranger)
        assert await view.interaction_check(owner)
        view.messages._values = ["a2"]
        await view.messages.callback(owner)

    ring = FrameRing((72, 128, 3))
    try:
        app = create_app(
            Drive(tmp_path),
            SimpleNamespace(run=True),
            state,
            ring,
            twitch_channel="chan",
        )
        with TestClient(app) as client:

            def texts():
                return [
                    message["text"]
                    for message in client.get("/api/twitch_chat").json()["messages"]
                ]

            assert texts() == ["hi", "hello", "remove me"]
            asyncio.run(pick_message())
            assert texts() == ["hi", "hello"]
            # A reload cannot restore hidden messages.
            assert texts() == ["hi", "hello"]
            asyncio.run(twitch.clearchat.callback(owner, user=" @ASH "))
            assert texts() == ["hello"]
            now[0] += 1
            say("ash", "a3", "new message")
            assert texts() == ["hello", "new message"]

            async def clear_all():
                await twitch.clearchat.callback(owner)
                view = followup.send.call_args.kwargs["view"]
                await view.clear_all.callback(owner)
                assert owner.edit_original_response.call_args.kwargs["view"] is None

            asyncio.run(clear_all())
            assert texts() == []
            now[0] += 1
            say("gary", "g2", "after clearing")
            assert texts() == ["after clearing"]
            # These controls never delete from the chat reader or LLM history.
            assert len(chat.messages) == 5
    finally:
        ring.close(unlink=True)
