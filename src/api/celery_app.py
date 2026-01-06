from celery import Celery

# Celery configuration – using Redis as broker and backend
celery = Celery(
    "ecommerce",
    broker="redis://localhost:6379/0",
    backend="redis://localhost:6379/1",
)

# Basic Celery settings for reliability
celery.conf.update(
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_default_retry_delay=60,  # seconds
    task_max_retries=5,
    result_expires=3600,
)
