import asyncio
import json

import httpx
import pytest

from app.engines.base import (ChatMessage, EngineError, EngineModelNotFoundError, EngineUnavailableError,
                              GenerationParams)
from app.engines.code.ollama import OllamaEngine

MSGS = [ChatMessage("system", "Tu codes."), ChatMessage("user", "f")]


def engine_with(handler) -> OllamaEngine:
    return OllamaEngine("http://ollama.test", transport=httpx.MockTransport(handler))


def run(coro):
    return asyncio.run(coro)


def test_chat_maps_request_and_response():
    seen = {}

    def handler(request: httpx.Request):
        seen.update(path=request.url.path, body=json.loads(request.content))
        return httpx.Response(200, json={"message": {"role": "assistant", "content": "ok"}, "done": True,
                                         "done_reason": "length", "prompt_eval_count": 9, "eval_count": 3})

    result = run(engine_with(handler).chat("qwen2.5-coder:7b", MSGS,
                                           GenerationParams(temperature=0.1, top_p=0.9, max_tokens=64, stop=["X"])))
    assert seen["path"] == "/api/chat"
    assert seen["body"]["stream"] is False and seen["body"]["model"] == "qwen2.5-coder:7b"
    assert seen["body"]["messages"][0] == {"role": "system", "content": "Tu codes."}
    assert seen["body"]["options"] == {"temperature": 0.1, "top_p": 0.9, "num_predict": 64, "stop": ["X"]}
    assert (result.content, result.finish_reason) == ("ok", "length")
    assert (result.usage.prompt_tokens, result.usage.completion_tokens) == (9, 3)


def test_usage_unknown_when_engine_omits_counts():
    eng = engine_with(lambda r: httpx.Response(200, json={"message": {"content": "x"}, "done": True}))
    assert run(eng.chat("m", MSGS, GenerationParams())).usage.known is False


def test_streaming_ndjson():
    lines = [
        {"message": {"content": "de"}, "done": False},
        {"message": {"content": "f"}, "done": False},
        {"message": {"content": ""}, "done": True, "done_reason": "stop", "prompt_eval_count": 4, "eval_count": 2},
    ]
    eng = engine_with(lambda r: httpx.Response(200, content="\n".join(json.dumps(l) for l in lines) + "\n"))

    async def collect():
        return [c async for c in eng.chat_stream("m", MSGS, GenerationParams())]

    chunks = run(collect())
    assert "".join(c.delta for c in chunks) == "def"
    assert chunks[-1].finish_reason == "stop" and chunks[-1].usage.completion_tokens == 2


def test_generate_endpoint():
    eng = engine_with(lambda r: httpx.Response(200, json={"response": "print(1)", "done": True, "eval_count": 2,
                                                          "prompt_eval_count": 1}))
    assert run(eng.complete("m", "pr", GenerationParams())).content == "print(1)"


def test_model_not_found_maps_to_engine_error():
    eng = engine_with(lambda r: httpx.Response(404, json={"error": "model 'x' not found"}))
    with pytest.raises(EngineModelNotFoundError):
        run(eng.chat("x", MSGS, GenerationParams()))


def test_server_error_does_not_leak_details():
    eng = engine_with(lambda r: httpx.Response(500, text="panic: /secret/path"))
    with pytest.raises(EngineError) as exc:
        run(eng.chat("m", MSGS, GenerationParams()))
    assert "secret" not in str(exc.value)


def test_connection_failure_is_unavailable():
    def handler(request):
        raise httpx.ConnectError("refused")

    eng = engine_with(handler)
    with pytest.raises(EngineUnavailableError):
        run(eng.chat("m", MSGS, GenerationParams()))
    assert run(eng.is_available()) is False
    with pytest.raises(EngineUnavailableError):
        run(eng.list_models())


def test_list_models_and_availability():
    eng = engine_with(lambda r: httpx.Response(200, json={"models": [{"name": "qwen2.5-coder:7b", "size": 4_700_000_000}]}))
    models = run(eng.list_models())
    assert models[0].name == "qwen2.5-coder:7b" and models[0].size_bytes == 4_700_000_000
    assert run(eng.is_available()) is True


def test_error_inside_stream():
    eng = engine_with(lambda r: httpx.Response(200, content=json.dumps({"error": "oom"}) + "\n"))

    async def collect():
        return [c async for c in eng.chat_stream("m", MSGS, GenerationParams())]

    with pytest.raises(EngineError):
        run(collect())
