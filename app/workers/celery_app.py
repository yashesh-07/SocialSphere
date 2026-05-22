from celery import Celery
from app.config.settings import settings

celery_instance = Celery(
    "socialsphere_workers",
    broker=settings.celery_broker_url,
    backend=settings.redis_url # Redis acts as our backend tracker for task execution states
)

# Configuration overrides matching production best practices
celery_instance.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    # Forces worker nodes to prefetch only 1 message at a time to prevent memory starvation 
    # when processing large fanout batch tasks
    worker_prefetch_multiplier=1
)

# Explicitly register tracking paths for celery to scan for background functions
celery_instance.autodiscover_tasks(["app.workers"])