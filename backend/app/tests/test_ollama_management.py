import asyncio
import json

import httpx
import pytest

from app.engines.base import EngineError
from app.engines.code.ollama import OllamaEngine


def engine_with(handler):
    return OllamaEngine("http://ollama.test", transport=httpx.MockTransport(handler))


def collect(eng, model="m"):
    async def go():
        return [p async for p in eng.pull(model)]
    return asyncio.run(go())


def test_pull_aggregates_layer_progress():
    lines = [
        {"status": "pulling manifest"},
        {"status": "pulling a", "digest": "a", "total": 100, "completed": 20},
        {"status": "pulling b", "digest": "b", "total": 300, "completed": 0},
        {"status": "pulling a", "digest": "a", "total": 100, "completed": 100},
        {"status": "success"},
    ]
    seen = {}

    def handler(request):
        seen.update(path=request.url.path, body=json.loads(request.content))
        return httpx.Response(200, content="\n".join(json.dumps(l) for l in lines) + "\n")

    progress = collect(engine_with(handler), "qwen2.5-coder:1.5b")
    assert seen["path"] == "/api/pull" and seen["body"] == {"model": "qwen2.5-coder:1.5b", "stream": True}
    assert (progress[2].completed, progress[2].total) == (20, 400)
    assert (progress[3].completed, progress[3].total) == (100, 400)


def test_pull_error_line():
    eng = engine_with(lambda r: httpx.Response(200, content=json.dumps({"error": "pull model manifest: file does not exist"}) + "\n"))
    with pytest.raises(EngineError):
        collect(eng)


def test_delete_and_unload():
    calls = []

    def handler(request):
        calls.append((request.method, request.url.path, json.loads(request.content)))
        return httpx.Response(200, json={"done": True})

    eng = engine_with(handler)
    asyncio.run(eng.unload("m"))
    asyncio.run(eng.delete("m"))
    assert calls[0][1] == "/api/generate" and calls[0][2]["keep_alive"] == 0
    assert calls[1][:2] == ("DELETE", "/api/delete")


def test_delete_missing_model_is_fine():
    asyncio.run(engine_with(lambda r: httpx.Response(404, json={"error": "not found"})).delete("m"))
