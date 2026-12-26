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

logger.info("Celery worker initialized")
