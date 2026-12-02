"""Messages as the gateway sends them (model_api/protocols/deepgram.py) parse into SDK events."""

import json

from vaarti.events import (
    Cleared,
    Flushed,
    Metadata,
    SpeechStarted,
    Transcript,
    UtteranceEnd,
    Warning,
    parse_listen_event,
    parse_speak_event,
)
from vaarti.streams import query

RESULTS = {
    "type": "Results",
    "channel_index": [0, 1],
    "duration": 2.5,
    "start": 1.0,
    "is_final": True,
    "speech_final": True,
    "from_finalize": False,
    "channel": {"alternatives": [{"transcript": "namaste", "confidence": 1.0, "words": []}]},
    "metadata": {"request_id": "req_1", "model_info": {"name": "vaarti-stt-1", "version": "1", "arch": "x"}, "model_uuid": "x"},
}


def test_listen_events():
    assert parse_listen_event(json.dumps(RESULTS)) == Transcript("namaste", 1.0, 2.5, False)
    assert parse_listen_event('{"type": "SpeechStarted", "channel": [0, 1], "timestamp": 0.4}') == SpeechStarted(0.4)
    assert parse_listen_event('{"type": "UtteranceEnd", "channel": [0, 1], "last_word_end": 3.5}') == UtteranceEnd(3.5)
    meta = parse_listen_event('{"type": "Metadata", "request_id": "req_1", "duration": 4.0}')
    assert isinstance(meta, Metadata) and meta.request_id == "req_1"
    assert parse_listen_event('{"type": "SomethingNew"}') is None


def test_speak_events():
    assert parse_speak_event('{"type": "Flushed", "sequence_id": 0}') == Flushed(0)
    assert parse_speak_event('{"type": "Cleared", "sequence_id": 2}') == Cleared(2)
    assert parse_speak_event('{"type": "Warning", "description": "x", "code": "UNSUPPORTED"}') == Warning("UNSUPPORTED", "x")


def test_query_skips_unset_and_lowercases_booleans():
    assert query({"model": "vaarti-stt-1", "language": None, "vad_events": True, "sample_rate": 8000}) == (
        "model=vaarti-stt-1&vad_events=true&sample_rate=8000"
    )
