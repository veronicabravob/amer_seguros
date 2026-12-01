FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /usr/local/bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1 \
    PATH="/srv/api/.venv/bin:$PATH" \
    DJANGO_SETTINGS_MODULE=config.settings.prod

WORKDIR /srv/api

# Dependencies first so this layer is cached until the lockfile changes.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY . .

RUN useradd --system --no-create-home amer \
    && mkdir -p /var/lib/amer/media \
    && chown amer /var/lib/amer/media
USER amer

EXPOSE 8000

# HU-046: health check without curl (not in the slim image): GET /api/salud does SELECT 1.
# Docker only marks the container "unhealthy"; restarting it needs autoheal or a cron
# (see DEPLOY.md).
HEALTHCHECK --interval=30s --timeout=10s --start-period=90s --retries=3     CMD ["python", "-m", "config.chequeo_salud"]

# Migrate on every start (idempotent), then serve with waitress behind the nginx proxy.
# Migrations run without the 30 s statement_timeout (HU-046): a data migration may take longer.
# --channel-timeout closes idle keep-alive connections after 60 s (it does not cut a running
# request: those are bounded by the DB, SMTP and S3 timeouts and by nginx proxy_read_timeout).
# uv is not used at runtime (the non-root user has no home, so uv cannot create its cache);
# the dependencies already live in /srv/api/.venv, which is first on PATH.
CMD ["sh", "-c", "DJANGO_DB_STATEMENT_TIMEOUT=0 python manage.py migrate --noinput && exec waitress-serve --listen=0.0.0.0:8000 --threads=8 --channel-timeout=60 --trusted-proxy='*' --trusted-proxy-count=1 --trusted-proxy-headers='x-forwarded-for x-forwarded-proto' config.wsgi:application"]
