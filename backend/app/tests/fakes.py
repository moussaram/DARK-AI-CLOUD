from app.engines.base import (EngineNotIntegratedError, EngineUnavailableError, GenerationResult, InferenceEngine,
                              InstalledModel, ManagedEngine, PullProgress, StreamChunk, Usage)


class FakeEngine(InferenceEngine, ManagedEngine):
    key = "ollama"

    def __init__(self):
        self.available = True
        self.installed = ["qwen2.5-coder:7b"]
        self.error: Exception | None = None
        self.mid_stream_error: Exception | None = None
        self.usage = Usage(12, 5)
        self.calls: list[dict] = []
        self.pull_error: Exception | None = None
        self.pulled: list[str] = []
        self.unloaded: list[str] = []
        self.deleted: list[str] = []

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

    # --- gestion ---
    async def pull(self, model):
        yield PullProgress("pulling manifest")
        yield PullProgress("pulling abc", 50, 100)
        if self.pull_error:
            raise self.pull_error
        yield PullProgress("pulling abc", 100, 100)
        self.pulled.append(model)
        self.installed.append(model)  # le modèle est désormais présent sur le moteur

    async def running(self):
        return [{"name": n, "sizeBytes": 2_000_000_000, "sizeVramBytes": 0, "expiresAt": None} for n in self.installed]

    async def unload(self, model):
        self.unloaded.append(model)

    async def delete(self, model):
        self._maybe_fail()
        self.deleted.append(model)
        if model in self.installed:
            self.installed.remove(model)


def factory_for(engine: FakeEngine):
    def factory(key: str):
        if key != "ollama":
            raise EngineNotIntegratedError(f"Le moteur « {key} » n'est pas encore intégré.")
        return engine

    return factory


class FakeMediaEngine:
    """Faux moteur image/vidéo pour les tests uniquement : suit un script d'états."""

    key = "comfyui"

    def __init__(self):
        from app.engines.base import MediaState

        self._State = MediaState
        self.script = [MediaState("running", 40), MediaState("completed", 100, files=(("png", b"\x89PNG-0"), ("png", b"\x89PNG-1"), ("png", b"\x89PNG-2")))]
        self.submitted: list = []
        self.cancelled: list[str] = []
        self.submit_error: Exception | None = None
        self._i = 0

    async def submit(self, model, params):
        if self.submit_error:
            raise self.submit_error
        self.submitted.append((model, params))
        self._i = 0
        return "eng-job-1"

    async def poll(self, engine_job_id):
        state = self.script[min(self._i, len(self.script) - 1)]
        self._i += 1
        return state

    async def cancel(self, engine_job_id):
        self.cancelled.append(engine_job_id)


def media_factory_for(engine):
    return lambda key: engine
