"""Client Hugging Face minimal et sûr : hôte fixe, dépôt/révision/chemins validés, empreinte sha256 vérifiée,
jamais d'exécution de code du dépôt."""
import hashlib
import logging
import os
import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote

import httpx

from app.core.config import get_settings
from app.core.exceptions import AppError
from app.schemas.models import FORBIDDEN_SUFFIXES, HF_REPO, REVISION, SAFE_PATH

logger = logging.getLogger(__name__)
_TIMEOUT = httpx.Timeout(connect=5.0, read=60.0, write=30.0, pool=5.0)
_SHA = re.compile(r"^[0-9a-f]{64}$")


class SourceError(AppError):
    status_code = 502
    code = "source_error"


@dataclass(frozen=True)
class RemoteFile:
    path: str
    size: int | None
    sha256: str | None


class HuggingFaceClient:
    def __init__(self, base_url: str, token: str | None = None, transport: httpx.AsyncBaseTransport | None = None):
        self._base = base_url.rstrip("/")
        self._token = token
        self._transport = transport

    def _client(self) -> httpx.AsyncClient:
        headers = {"Authorization": f"Bearer {self._token}"} if self._token else {}
        return httpx.AsyncClient(base_url=self._base, timeout=_TIMEOUT, headers=headers, transport=self._transport,
                                 follow_redirects=True, max_redirects=5)

    @staticmethod
    def _check(repo: str, revision: str) -> None:
        if not HF_REPO.match(repo) or not REVISION.match(revision):
            raise SourceError("Dépôt ou révision invalide.", code="invalid_source", status_code=422)

    async def list_files(self, repo: str, revision: str) -> list[RemoteFile]:
        self._check(repo, revision)
        try:
            async with self._client() as client:
                response = await client.get(f"/api/models/{repo}/tree/{quote(revision)}", params={"recursive": "true"})
        except httpx.HTTPError:
            raise SourceError("Hugging Face est injoignable.") from None
        if response.status_code in (401, 403, 404):
            raise SourceError("Dépôt introuvable ou accès refusé sur Hugging Face.", status_code=404)
        if response.status_code >= 400:
            raise SourceError("Hugging Face a renvoyé une erreur.")
        files = []
        for item in response.json():
            if item.get("type") != "file":
                continue
            path = item["path"]
            if not SAFE_PATH.match(path) or ".." in path:
                continue  # ignoré, jamais téléchargé
            lfs = item.get("lfs") or {}
            files.append(RemoteFile(path, lfs.get("size", item.get("size")), lfs.get("oid") if _SHA.match(lfs.get("oid", "")) else None))
        return files

    async def download(self, repo: str, revision: str, path: str, dest: Path, on_bytes: Callable[[int], None],
                       expected_size: int | None, expected_sha256: str | None) -> tuple[str, int]:
        self._check(repo, revision)
        if not SAFE_PATH.match(path) or ".." in path or path.lower().endswith(FORBIDDEN_SUFFIXES):
            raise SourceError("Chemin de fichier refusé.", code="invalid_source", status_code=422)
        part = dest.with_name(dest.name + ".part")
        dest.parent.mkdir(parents=True, exist_ok=True)
        digest, size = hashlib.sha256(), 0
        try:
            async with self._client() as client:
                async with client.stream("GET", f"/{repo}/resolve/{quote(revision)}/{quote(path)}") as response:
                    if response.status_code >= 400:
                        raise SourceError("Téléchargement refusé par Hugging Face.")
                    if response.url.scheme != "https" and not self._base.startswith("http://"):
                        raise SourceError("Redirection non sécurisée refusée.")
                    with open(part, "wb") as out:
                        async for chunk in response.aiter_bytes(1024 * 1024):
                            out.write(chunk)
                            digest.update(chunk)
                            size += len(chunk)
                            on_bytes(len(chunk))
        except httpx.HTTPError:
            part.unlink(missing_ok=True)
            raise SourceError("Téléchargement interrompu (réseau).") from None
        except BaseException:
            part.unlink(missing_ok=True)
            raise
        if expected_size is not None and size != expected_size:
            part.unlink(missing_ok=True)
            raise SourceError(f"Taille inattendue pour {path}.", code="integrity_error")
        if expected_sha256 and digest.hexdigest() != expected_sha256:
            part.unlink(missing_ok=True)
            raise SourceError(f"Empreinte sha256 invalide pour {path} : fichier supprimé.", code="integrity_error")
        os.replace(part, dest)
        return digest.hexdigest(), size


def get_hf_client() -> HuggingFaceClient:
    s = get_settings()
    return HuggingFaceClient(s.hf_base_url, s.hf_token)
