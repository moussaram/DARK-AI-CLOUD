from app.engines.base import (EngineNotIntegratedError, EngineUnavailableError, GenerationResult, InferenceEngine,
                              InstalledModel, StreamChunk, Usage)


class FakeEngine(InferenceEngine):
    key = "ollama"

    def __init__(self):
        self.available = True
        self.installed = ["qwen2.5-coder:7b"]
        self.error: Exception | None = None
        self.mid_stream_error: Exception | None = None
        self.usage = Usage(12, 5)
        self.calls: list[dict] = []

    def _maybe_fail(self):
        if self.error:
            raise self.error

    async def is_available(self) -> bool:
        return self.available

    async def list_models(self):
        self._maybe_fail()
        return [InstalledModel(name=n, size_bytes=1000) for n in self.installed]

    async def chat(self, model, messages, params):
        self._maybe_fail()
        self.calls.append({"model": model, "messages": messages, "params": params})
        return GenerationResult("def f(): pass", "stop", self.usage)

    async def complete(self, model, prompt, params):
        self._maybe_fail()
        self.calls.append({"model": model, "prompt": prompt, "params": params})
        return GenerationResult("print(1)", "length", self.usage)

    async def _gen(self, model, params):
        self._maybe_fail()
        self.calls.append({"model": model, "params": params})
        yield StreamChunk(delta="def ")
        yield StreamChunk(delta="f():")
        if self.mid_stream_error:
            raise self.mid_stream_error
        yield StreamChunk(finish_reason="stop", usage=self.usage)

    def chat_stream(self, model, messages, params):
        return self._gen(model, params)

    def complete_stream(self, model, prompt, params):
        return self._gen(model, params)


def factory_for(engine: FakeEngine):
    def factory(key: str):
        if key != "ollama":
            raise EngineNotIntegratedError(f"Le moteur « {key} » n'est pas encore intégré.")
        return engine

    return factory
