"""Exécution des tâches longues (téléchargements). Implémentation en processus (asyncio) : l'état est
persisté en base (download_jobs) donc visible partout, et les tâches interrompues par un redémarrage sont
marquées « failed » au démarrage. Pour passer à RQ/Celery, implémenter la même interface `Runner`."""
import asyncio
import logging
import uuid
from collections.abc import Awaitable, Callable
from functools import lru_cache
from typing import Protocol

logger = logging.getLogger(__name__)
Work = Callable[[], Awaitable[None]]


class Runner(Protocol):
    async def submit(self, job_id: uuid.UUID, work: Work) -> None: ...
    def cancel(self, job_id: uuid.UUID) -> bool: ...


class InProcessRunner:
    def __init__(self) -> None:
        self._tasks: dict[uuid.UUID, asyncio.Task] = {}

    async def submit(self, job_id: uuid.UUID, work: Work) -> None:
        task = asyncio.create_task(self._guard(work))
        self._tasks[job_id] = task
        task.add_done_callback(lambda _t: self._tasks.pop(job_id, None))

    @staticmethod
    async def _guard(work: Work) -> None:
        try:
            await work()
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001
            logger.exception("Tâche de fond en erreur")

    def cancel(self, job_id: uuid.UUID) -> bool:
        task = self._tasks.get(job_id)
        if task is None:
            return False
        task.cancel()
        return True


class InlineRunner:
    """Pour les tests : exécute la tâche immédiatement, dans la requête."""

    async def submit(self, job_id: uuid.UUID, work: Work) -> None:
        await work()

    def cancel(self, job_id: uuid.UUID) -> bool:
        return False


@lru_cache
def get_runner_singleton() -> InProcessRunner:
    return InProcessRunner()
