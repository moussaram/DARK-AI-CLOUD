"""Adaptateur Ollama (API HTTP locale). Ollama n'est jamais exposé aux clients : seul ce module l'appelle."""
import json
import logging
from collections.abc import AsyncIterator

import httpx

from app.engines.base import (ChatMessage, EngineError, EngineModelNotFoundError, EngineUnavailableError,
                              GenerationParams, GenerationResult, InferenceEngine, InstalledModel, ManagedEngine,
                              PullProgress, StreamChunk, Usage)

logger = logging.getLogger(__name__)

# La génération sur CPU peut être lente : délai de lecture large, connexion courte.
_TIMEOUT = httpx.Timeout(connect=3.0, read=300.0, write=30.0, pool=5.0)


def _options(params: GenerationParams) -> dict:
    options: dict = {"temperature": params.temperature}
    if params.top_p is not None:
        options["top_p"] = params.top_p
    if params.max_tokens is not None:
        options["num_predict"] = params.max_tokens
    if params.stop:
        options["stop"] = params.stop
    return options


def _usage(data: dict) -> Usage:
    return Usage(prompt_tokens=data.get("prompt_eval_count"), completion_tokens=data.get("eval_count"))


def _finish(data: dict) -> str:
    return "length" if data.get("done_reason") == "length" else "stop"


class OllamaEngine(InferenceEngine, ManagedEngine):
    key = "ollama"

    def __init__(self, base_url: str, transport: httpx.AsyncBaseTransport | None = None, auth_token: str | None = None):
        self._base_url = base_url.rstrip("/")
        self._transport = transport
        # Jeton du reverse proxy qui protège un serveur d'inférence distant : jamais journalisé ni renvoyé aux clients.
        self._headers = {"Authorization": f"Bearer {auth_token}"} if auth_token else {}

    def _client(self, timeout: httpx.Timeout = _TIMEOUT) -> httpx.AsyncClient:
        return httpx.AsyncClient(base_url=self._base_url, timeout=timeout, transport=self._transport,
                                 headers=self._headers)

    @staticmethod
    def _raise_for(response: httpx.Response, model: str) -> None:
        if response.status_code == 404:
            raise EngineModelNotFoundError(f"Le modèle « {model} » n'est pas installé sur le moteur.")
        if response.status_code >= 400:
            logger.warning("Ollama a répondu HTTP %s", response.status_code)
            raise EngineError("Le moteur d'inférence a renvoyé une erreur.")

    async def is_available(self) -> bool:
        try:
            async with self._client(httpx.Timeout(3.0)) as client:
                return (await client.get("/api/tags")).status_code == 200
        except httpx.HTTPError:
            return False

    async def list_models(self) -> list[InstalledModel]:
        try:
            async with self._client(httpx.Timeout(5.0)) as client:
                response = await client.get("/api/tags")
        except httpx.HTTPError:
            raise EngineUnavailableError("Le moteur d'inférence est injoignable.") from None
        self._raise_for(response, "")
        return [InstalledModel(name=m["name"], size_bytes=m.get("size")) for m in response.json().get("models", [])]

    async def _post(self, path: str, payload: dict, model: str) -> dict:
        try:
            async with self._client() as client:
                response = await client.post(path, json={**payload, "stream": False})
        except httpx.TimeoutException:
            raise EngineError("Le moteur d'inférence a mis trop de temps à répondre.") from None
        except httpx.HTTPError:
            raise EngineUnavailableError("Le moteur d'inférence est injoignable.") from None
        self._raise_for(response, model)
        return response.json()

    async def _stream(self, path: str, payload: dict, model: str, extract) -> AsyncIterator[StreamChunk]:
        try:
            async with self._client() as client:
                async with client.stream("POST", path, json={**payload, "stream": True}) as response:
                    if response.status_code >= 400:
                        await response.aread()
                        self._raise_for(response, model)
                    async for line in response.aiter_lines():
                        if not line.strip():
                            continue
                        data = json.loads(line)
                        if "error" in data:
                            raise EngineError("Le moteur d'inférence a signalé une erreur.")
                        if data.get("done"):
                            yield StreamChunk(finish_reason=_finish(data), usage=_usage(data))
                            return
                        yield StreamChunk(delta=extract(data))
        except httpx.TimeoutException:
            raise EngineError("Le moteur d'inférence a mis trop de temps à répondre.") from None
        except httpx.HTTPError:
            raise EngineUnavailableError("Le moteur d'inférence est injoignable.") from None
        except json.JSONDecodeError:
            raise EngineError("Réponse illisible du moteur d'inférence.") from None

    @staticmethod
    def _chat_payload(model: str, messages: list[ChatMessage], params: GenerationParams) -> dict:
        return {"model": model, "messages": [{"role": m.role, "content": m.content} for m in messages],
                "options": _options(params)}

    async def chat(self, model, messages, params) -> GenerationResult:
        data = await self._post("/api/chat", self._chat_payload(model, messages, params), model)
        return GenerationResult(content=data.get("message", {}).get("content", ""), finish_reason=_finish(data),
                                usage=_usage(data))

    def chat_stream(self, model, messages, params) -> AsyncIterator[StreamChunk]:
        return self._stream("/api/chat", self._chat_payload(model, messages, params), model,
                            lambda d: d.get("message", {}).get("content", ""))

    async def complete(self, model, prompt, params) -> GenerationResult:
        data = await self._post("/api/generate", {"model": model, "prompt": prompt, "options": _options(params)}, model)
        return GenerationResult(content=data.get("response", ""), finish_reason=_finish(data), usage=_usage(data))

    def complete_stream(self, model, prompt, params) -> AsyncIterator[StreamChunk]:
        return self._stream("/api/generate", {"model": model, "prompt": prompt, "options": _options(params)}, model,
                            lambda d: d.get("response", ""))

    # ----- gestion des modèles (Model Manager) -----

    async def pull(self, model: str) -> AsyncIterator[PullProgress]:
        """Télécharge le modèle via Ollama (qui vérifie lui-même les empreintes des couches)."""
        totals: dict[str, int] = {}
        done: dict[str, int] = {}
        try:
            async with self._client(httpx.Timeout(connect=3.0, read=120.0, write=30.0, pool=5.0)) as client:
                async with client.stream("POST", "/api/pull", json={"model": model, "stream": True}) as response:
                    if response.status_code >= 400:
                        await response.aread()
                        self._raise_for(response, model)
                    async for line in response.aiter_lines():
                        if not line.strip():
                            continue
                        data = json.loads(line)
                        if "error" in data:
                            raise EngineError("Ollama n'a pas pu télécharger ce modèle (nom ou réseau).")
                        digest = data.get("digest")
                        if digest and data.get("total"):
                            totals[digest], done[digest] = int(data["total"]), int(data.get("completed", 0))
                        yield PullProgress(data.get("status", ""), sum(done.values()), sum(totals.values()) or None)
        except httpx.TimeoutException:
            raise EngineError("Le moteur d'inférence a mis trop de temps à répondre.") from None
        except httpx.HTTPError:
            raise EngineUnavailableError("Le moteur d'inférence est injoignable.") from None
        except json.JSONDecodeError:
            raise EngineError("Réponse illisible du moteur d'inférence.") from None

    async def running(self) -> list[dict]:
        """Modèles actuellement chargés en mémoire et mémoire (RAM/VRAM) qu'ils occupent, d'après Ollama (/api/ps)."""
        try:
            async with self._client(httpx.Timeout(5.0)) as client:
                response = await client.get("/api/ps")
        except httpx.HTTPError:
            raise EngineUnavailableError("Le moteur d'inférence est injoignable.") from None
        self._raise_for(response, "")
        return [{"name": m.get("name"), "sizeBytes": m.get("size"), "sizeVramBytes": m.get("size_vram"),
                 "expiresAt": m.get("expires_at")} for m in response.json().get("models", [])]

    async def unload(self, model: str) -> None:
        """Décharge le modèle de la mémoire (keep_alive = 0)."""
        await self._post("/api/generate", {"model": model, "keep_alive": 0}, model)

    async def delete(self, model: str) -> None:
        try:
            async with self._client(httpx.Timeout(30.0)) as client:
                response = await client.request("DELETE", "/api/delete", json={"model": model})
        except httpx.HTTPError:
            raise EngineUnavailableError("Le moteur d'inférence est injoignable.") from None
        if response.status_code != 404:  # déjà absent = objectif atteint
            self._raise_for(response, model)
