"""Project config package — imports Celery app so @shared_task works."""

from .celery import app as celery_app

__all__ = ("celery_app",)
