"""Connecteur Hugging Face Space (Gradio), dont les Spaces ZeroGPU, via l'API HTTP documentée :
POST {space}/gradio_api/call/{api_name} -> event_id, puis GET .../{event_id} (flux SSE).

L'API d'un Space est propre à ce Space : l'appel est décrit par l'administrateur (config). Aucun streaming
de tokens (le résultat arrive d'un bloc) et aucun décompte de tokens : la facturation se base alors sur les caractères."""
import logging
from collections.abc import AsyncIterator

import httpx

from app.engines.base import (ChatMessage, EngineError, EngineNotIntegratedError, EngineUnavailableError,
                              GenerationParams, GenerationResult, InferenceEngine, InstalledModel,
                              ProviderQuotaExceededError, StreamChunk, Usage)
from app.services.provider_rules import is_quota_error, parse_sse, render_inputs

logger = logging.getLogger(__name__)


class GradioSpaceEngine(InferenceEngine):
    key = "zerogpu"

    def __init__(self, base_url: str, config: dict, token: str | None = None,
                 transport: httpx.AsyncBaseTransport | None = None):
        self._base = base_url.rstrip("/")
        self._cfg = config
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        timeout = httpx.Timeout(connect=5.0, read=float(config.get("timeout_s", 120)), write=30.0, pool=5.0)
        self._client = httpx.AsyncClient(headers=headers, timeout=timeout, transport=transport)

    async def is_available(self) -> bool:
        try:
            return (await self._client.get(f"{self._base}/gradio_api/info")).status_code == 200
        except httpx.HTTPError:
            return False

    async def endpoints(self) -> list[str]:
        """Noms d'API réellement exposés par le Space (pour aider l'administrateur à configurer l'appel)."""
        r = await self._client.get(f"{self._base}/gradio_api/info")
        r.raise_for_status()
        named = r.json().get("named_endpoints", {})
        return sorted(k.lstrip("/") for k in named)

    async def list_models(self) -> list[InstalledModel]:
        return []  # un Space héberge son propre modèle ; rien à lister

    async def _call(self, values: dict) -> str:
        api = self._cfg["api_name"]
        data = render_inputs(self._cfg["inputs"], values)
        try:
            start = await self._client.post(f"{self._base}/gradio_api/call/{api}", json={"data": data})
            if start.status_code in (401, 403):
                raise EngineUnavailableError("Accès refusé par le Space (jeton absent ou invalide).")
            if start.status_code >= 400:
                raise EngineUnavailableError(f"Le Space a répondu {start.status_code}.")
            event_id = start.json().get("event_id")
            if not event_id:
                raise EngineError("Réponse inattendue du Space (pas d'event_id).")
            result = await self._client.get(f"{self._base}/gradio_api/call/{api}/{event_id}")
        except httpx.TimeoutException as exc:
            raise EngineError("Le Space a mis trop de temps à répondre.") from exc
        except httpx.HTTPError as exc:
            raise EngineUnavailableError("Space injoignable.") from exc
        event, payload = parse_sse(result.text)
        if event == "error" or event is None:
            message = payload if isinstance(payload, str) else "Erreur du Space."
            if is_quota_error(message):
                raise ProviderQuotaExceededError("Le quota GPU gratuit du fournisseur est épuisé.")
            raise EngineError("Le Space a renvoyé une erreur." if event == "error" else "Réponse vide du Space.")
        idx = self._cfg.get("output_index", 0)
        if not isinstance(payload, list) or idx >= len(payload) or not isinstance(payload[idx], str):
            raise EngineError("Le Space n'a pas renvoyé de texte à l'emplacement configuré (output_index).")
        return payload[idx]

    async def chat(self, model: str, messages: list[ChatMessage], params: GenerationParams) -> GenerationResult:
        system = "\n".join(m.content for m in messages if m.role == "system")
        user = next((m.content for m in reversed(messages) if m.role == "user"), "")
        text = await self._call({"prompt": user, "system": system, "max_tokens": params.max_tokens or 256,
                                 "temperature": params.temperature})
        return GenerationResult(text, "stop", Usage())

    async def complete(self, model: str, prompt: str, params: GenerationParams) -> GenerationResult:
        text = await self._call({"prompt": prompt, "system": "", "max_tokens": params.max_tokens or 256,
                                 "temperature": params.temperature})
        return GenerationResult(text, "stop", Usage())

    async def _no_stream(self) -> AsyncIterator[StreamChunk]:
        raise EngineNotIntegratedError("Ce fournisseur ne prend pas en charge le streaming (stream=false requis).")
        yield StreamChunk()  # pragma: no cover

    def chat_stream(self, model, messages, params):
        return self._no_stream()

    def complete_stream(self, model, prompt, params):
        return self._no_stream()
