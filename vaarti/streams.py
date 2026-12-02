"""Live speech-to-text and text-to-speech sockets."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

from websockets.asyncio.client import ClientConnection
from websockets.exceptions import ConnectionClosed

from vaarti.events import ListenEvent, SpeakEvent, parse_listen_event, parse_speak_event


class VaartiStreamError(Exception):
    """The server closed the socket with an error (bad key, no balance, at capacity, ...)."""

    def __init__(self, code: int, reason: str) -> None:
        super().__init__(f"{code}: {reason}")
        self.code = code
        self.reason = reason


def _raise_if_error(ws: ClientConnection) -> None:
    code = ws.close_code
    if code not in (None, 1000, 1001):
        raise VaartiStreamError(code, ws.close_reason or "")


class ListenStream:
    """Send audio, iterate transcripts. One final transcript per utterance."""

    def __init__(self, ws: ClientConnection) -> None:
        self._ws = ws

    async def send(self, audio: bytes) -> None:
        await self._ws.send(audio)

    async def finalize(self) -> None:
        """Transcribe what has been sent so far without waiting for silence."""
        await self._ws.send(json.dumps({"type": "Finalize"}))

    async def keep_alive(self) -> None:
        """The server closes a stream that sends nothing for 10 seconds."""
        await self._ws.send(json.dumps({"type": "KeepAlive"}))

    async def close(self) -> None:
        """Finish: pending transcripts and a Metadata event arrive, then iteration ends."""
        await self._ws.send(json.dumps({"type": "CloseStream"}))

    async def __aiter__(self) -> AsyncIterator[ListenEvent]:
        try:
            async for message in self._ws:
                if isinstance(message, str) and (event := parse_listen_event(message)) is not None:
                    yield event
        except ConnectionClosed:
            pass
        _raise_if_error(self._ws)


class SpeakStream:
    """Send text, iterate audio (bytes) and events. Audio for a sentence starts once it is complete."""

    def __init__(self, ws: ClientConnection) -> None:
        self._ws = ws

    async def send(self, text: str) -> None:
        await self._ws.send(json.dumps({"type": "Speak", "text": text}))

    async def flush(self) -> None:
        """Speak any buffered text now; a Flushed event follows its audio."""
        await self._ws.send(json.dumps({"type": "Flush"}))

    async def clear(self) -> None:
        """Barge-in: drop buffered text and stop the audio being generated."""
        await self._ws.send(json.dumps({"type": "Clear"}))

    async def close(self) -> None:
        """Finish: remaining audio arrives, then iteration ends."""
        await self._ws.send(json.dumps({"type": "Close"}))

    async def __aiter__(self) -> AsyncIterator[bytes | SpeakEvent]:
        try:
            async for message in self._ws:
                if isinstance(message, bytes):
                    yield message
                elif (event := parse_speak_event(message)) is not None:
                    yield event
        except ConnectionClosed:
            pass
        _raise_if_error(self._ws)


def query(params: dict[str, Any]) -> str:
    """Query string from the set parameters; booleans in the server's lowercase form."""
    parts = []
    for key, value in params.items():
        if value is None:
            continue
        parts.append(f"{key}={str(value).lower() if isinstance(value, bool) else value}")
    return "&".join(parts)
