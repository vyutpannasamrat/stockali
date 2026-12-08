import os
from celery import Celery
from celery.schedules import crontab

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "stockali_django.settings")

app = Celery("stockali_django")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()

app.conf.beat_schedule = {
    "expire-stale-pickups-every-15m": {
        "task": "core.tasks.expire_stale_pickups_task",
        "schedule": crontab(minute="*/15"),
    },
    "generate-retailer-notifications-hourly": {
        "task": "core.tasks.generate_scheduled_notifications_task",
        "schedule": crontab(minute=0),
    },
}
