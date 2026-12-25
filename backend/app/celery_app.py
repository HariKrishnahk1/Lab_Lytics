"""Celery worker configuration for asynchronous OCR extraction jobs."""
from celery import Celery

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "lablytics",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
)
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
)


@celery_app.task(name="lablytics.run_extraction")
def run_extraction_task(upload_id: str, pdf_password: str | None = None) -> dict[str, str]:
    # Note: pdf_password is transient in memory only and never persisted to DB.
    from app.services.extraction_job import process_upload_extraction

    process_upload_extraction(upload_id, pdf_password=pdf_password)
    return {"upload_id": upload_id, "status": "DONE"}
