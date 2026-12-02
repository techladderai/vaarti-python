# vaarti

Python client for the TechLadder `vaarti-*` speech and language models.
Full API reference: https://docs.techladder.ai/model-api/overview

## Install

The SDK is installed straight from this repository (it is not on PyPI). Python 3.10 or newer.

```bash
# latest
pip install "git+https://github.com/techladderai/vaarti-python.git"

# a fixed release (recommended for production)
pip install "git+https://github.com/techladderai/vaarti-python.git@v0.1.0"

# with uv
uv add "vaarti @ git+https://github.com/techladderai/vaarti-python.git@v0.1.0"
```

In `requirements.txt`:

```
vaarti @ git+https://github.com/techladderai/vaarti-python.git@v0.1.0
```

Then set your API key (create one in the dashboard under Settings):

```bash
export VAARTI_API_KEY=sk_...
```

## Use

```python
from vaarti import Vaarti

client = Vaarti()
reply = client.chat.completions.create(model="vaarti-llm-1", messages=[{"role": "user", "content": "Hi"}])
speech = client.audio.speech.create(model="vaarti-tts-1", voice="Kavita", input="नमस्ते", response_format="mp3")
text = client.audio.transcriptions.create(model="vaarti-stt-1", file=open("call.wav", "rb"), language="hi")
print(client.voices())
```

`chat`, `audio` and `models` are the OpenAI SDK's resources, so every OpenAI example works.

Live streams are async:

```python
import asyncio
from vaarti import AsyncVaarti, Transcript, Flushed

async def main():
    client = AsyncVaarti()

    async with client.speak(voice="Kavita", encoding="linear16", sample_rate=16000) as tts:
        await tts.send("नमस्ते, आपका ऑर्डर कल पहुँच जाएगा।")
        await tts.flush()
        async for item in tts:
            if isinstance(item, bytes):
                ...  # 16-bit PCM audio
            elif isinstance(item, Flushed):
                break
        await tts.close()

    async with client.listen(language="hi", sample_rate=16000) as stt:
        # send audio from another task: await stt.send(chunk) ... await stt.close()
        async for event in stt:
            if isinstance(event, Transcript):
                print(event.text)

asyncio.run(main())
```

A socket closed with an error (bad key, no balance, at capacity) raises `VaartiStreamError`
with `.code` and `.reason`.
