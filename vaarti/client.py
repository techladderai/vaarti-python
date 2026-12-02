"""Clients. REST calls go through the OpenAI SDK, because the REST API is OpenAI-compatible."""

from __future__ import annotations

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import httpx
from openai import AsyncOpenAI, OpenAI
from websockets.asyncio.client import connect

from vaarti.streams import ListenStream, SpeakStream, query

DEFAULT_BASE_URL = "https://api.techladder.ai/v1"


def _settings(api_key: str | None, base_url: str | None) -> tuple[str, str]:
    api_key = api_key or os.environ.get("VAARTI_API_KEY")
    if not api_key:
        raise ValueError("Pass api_key or set VAARTI_API_KEY.")
    return api_key, (base_url or os.environ.get("VAARTI_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")


class Vaarti:
    """Blocking client: chat, transcriptions, speech and the voice list.

    `chat`, `audio` and `models` are the OpenAI SDK's own resources, so every OpenAI example
    works unchanged with model ids `vaarti-llm-1`, `vaarti-stt-1` and `vaarti-tts-1`.
    Live sockets are on AsyncVaarti.
    """

    def __init__(self, api_key: str | None = None, *, base_url: str | None = None) -> None:
        self._api_key, self.base_url = _settings(api_key, base_url)
        self._openai = OpenAI(api_key=self._api_key, base_url=self.base_url)
        self.chat = self._openai.chat
        self.audio = self._openai.audio
        self.models = self._openai.models

    def voices(self) -> list[dict[str, Any]]:
        resp = httpx.get(f"{self.base_url}/voices", headers={"Authorization": f"Bearer {self._api_key}"})
        resp.raise_for_status()
        return resp.json()["voices"]


class AsyncVaarti:
    """Async client: everything Vaarti has, plus live `listen` (STT) and `speak` (TTS) sockets."""

    def __init__(self, api_key: str | None = None, *, base_url: str | None = None) -> None:
        self._api_key, self.base_url = _settings(api_key, base_url)
        self._openai = AsyncOpenAI(api_key=self._api_key, base_url=self.base_url)
        self.chat = self._openai.chat
        self.audio = self._openai.audio
        self.models = self._openai.models
        self._ws_base = "ws" + self.base_url.removeprefix("http")

    async def voices(self) -> list[dict[str, Any]]:
        async with httpx.AsyncClient() as http:
            resp = await http.get(f"{self.base_url}/voices", headers={"Authorization": f"Bearer {self._api_key}"})
        resp.raise_for_status()
        return resp.json()["voices"]

    @asynccontextmanager
    async def listen(
        self,
        *,
        model: str = "vaarti-stt-1",
        encoding: str = "linear16",
        sample_rate: int = 16000,
        language: str | None = None,
        endpointing_ms: int | None = None,
        vad_events: bool = False,
        utterance_end: bool = False,
    ) -> AsyncIterator[ListenStream]:
        """Live STT. `encoding` is linear16, mulaw or alaw; mono audio only."""
        params = {
            "model": model,
            "encoding": encoding,
            "sample_rate": sample_rate,
            "language": language,
            "endpointing": endpointing_ms,
            "vad_events": vad_events or None,
            "utterance_end_ms": 1000 if utterance_end else None,
        }
        async with connect(f"{self._ws_base}/listen?{query(params)}", additional_headers=self._auth()) as ws:
            yield ListenStream(ws)

    @asynccontextmanager
    async def speak(
        self,
        *,
        voice: str,
        encoding: str = "linear16",
        sample_rate: int = 24000,
        language: str | None = None,
        model: str = "vaarti-tts-1",
    ) -> AsyncIterator[SpeakStream]:
        """Live TTS. Audio comes back raw in `encoding` at `sample_rate`, mono."""
        params = {"model": model, "voice": voice, "encoding": encoding, "sample_rate": sample_rate, "language": language}
        async with connect(f"{self._ws_base}/speak?{query(params)}", additional_headers=self._auth()) as ws:
            yield SpeakStream(ws)

    def _auth(self) -> dict[str, str]:
        return {"Authorization": f"Token {self._api_key}"}
