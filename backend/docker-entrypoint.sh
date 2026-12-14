#!/bin/sh
set -e
case "$1" in
  api)
    # Migrate + seed parameters + register models once, then start the workers.
    python -m app.cli migrate
    exec gunicorn app.main:app -k uvicorn.workers.UvicornWorker \
      --bind 0.0.0.0:8000 --workers "${WEB_CONCURRENCY:-4}" \
      --timeout 60 --graceful-timeout 30 --access-logfile - --forwarded-allow-ips '*'
    ;;
  worker)
    exec celery -A app.worker worker --loglevel=INFO --concurrency "${CELERY_CONCURRENCY:-2}"
    ;;
  beat)
    exec celery -A app.worker beat --loglevel=INFO --schedule /tmp/celerybeat-schedule
    ;;
  *)
    exec "$@"
    ;;
esac
