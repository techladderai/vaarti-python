"""Typed events read off the live sockets. The wire format is Deepgram's (see the API docs)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Transcript:
    text: str
    start: float
    duration: float
    from_finalize: bool


@dataclass(frozen=True)
class SpeechStarted:
    timestamp: float


@dataclass(frozen=True)
class UtteranceEnd:
    last_word_end: float


@dataclass(frozen=True)
class Flushed:
    sequence_id: int


@dataclass(frozen=True)
class Cleared:
    sequence_id: int


@dataclass(frozen=True)
class Warning:  # noqa: A001 - mirrors the wire message name
    code: str
    description: str


@dataclass(frozen=True)
class Metadata:
    request_id: str
    raw: dict[str, Any]


ListenEvent = Transcript | SpeechStarted | UtteranceEnd | Metadata
SpeakEvent = Flushed | Cleared | Warning | Metadata


def parse_listen_event(text: str) -> ListenEvent | None:
    """None for message types this client does not know (newer servers may add some)."""
    message = json.loads(text)
    kind = message.get("type")
    if kind == "Results":
        return Transcript(
            text=message["channel"]["alternatives"][0]["transcript"],
            start=message["start"],
            duration=message["duration"],
            from_finalize=bool(message.get("from_finalize")),
        )
    if kind == "SpeechStarted":
        return SpeechStarted(timestamp=message["timestamp"])
    if kind == "UtteranceEnd":
        return UtteranceEnd(last_word_end=message["last_word_end"])
    if kind == "Metadata":
        return Metadata(request_id=message.get("request_id", ""), raw=message)
    return None


def parse_speak_event(text: str) -> SpeakEvent | None:
    message = json.loads(text)
    kind = message.get("type")
    if kind == "Flushed":
        return Flushed(sequence_id=int(message["sequence_id"]))
    if kind == "Cleared":
        return Cleared(sequence_id=int(message["sequence_id"]))
    if kind == "Warning":
        return Warning(code=message.get("code", ""), description=message.get("description", ""))
    if kind == "Metadata":
        return Metadata(request_id=message.get("request_id", ""), raw=message)
    return None
