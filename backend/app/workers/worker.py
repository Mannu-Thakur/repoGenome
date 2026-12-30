from collections.abc import Callable
from typing import Concatenate, ParamSpec, Protocol

import structlog
from celery import Celery
from app.core.config import settings

logger = structlog.get_logger(__name__)

celery_app = Celery(
    "repogenome",
    broker=str(settings.redis.url),
    backend=str(settings.redis.url),
    include=[
        "app.workers.tasks.index_tasks",
        "app.workers.tasks.embedding_tasks",
        "app.workers.tasks.webhook_tasks",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_soft_time_limit=600,
    task_time_limit=660,
    task_routes={
        "app.workers.tasks.index_tasks.*": {"queue": "index"},
        "app.workers.tasks.embedding_tasks.*": {"queue": "ai"},
        "app.workers.tasks.webhook_tasks.*": {"queue": "webhook"},
    },
)

P = ParamSpec("P")


class TaskContext(Protocol):
    request: object
    max_retries: int

    def retry(self, *, exc: Exception, countdown: int) -> object: ...


class BoundTask(Protocol[P]):
    def __call__(self, *args: P.args, **kwargs: P.kwargs) -> None: ...
    def delay(self, *args: P.args, **kwargs: P.kwargs) -> object: ...


def worker_task(fn: Callable[Concatenate[TaskContext, P], None]) -> BoundTask[P]:
    """Celery supplies the task context when a bound task runs."""
    task: BoundTask[P] = celery_app.task(bind=True, max_retries=3)(fn)
    return task


logger.info("Celery worker initialized")
