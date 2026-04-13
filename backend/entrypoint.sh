#!/bin/sh
set -eu

worker_mode="$(printf '%s' "${WORKER_MODE:-false}" | tr '[:upper:]' '[:lower:]')"

if [ "$worker_mode" = "true" ] || [ "$worker_mode" = "1" ]; then
  exec python -m ats_checker.worker
fi

exec uvicorn ats_checker.api.app:app --host 0.0.0.0 --port 8000
