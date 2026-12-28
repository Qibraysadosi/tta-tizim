# One image with everything: the API and the built frontend. Build from the repository root:
#   docker build -f deploy/Dockerfile -t tta-panel .

FROM node:22-alpine AS frontend
WORKDIR /src
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN useradd --uid 10001 --create-home --shell /usr/sbin/nologin panel \
    && install -d -o panel -g panel -m 0700 /data
WORKDIR /srv/backend
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir --disable-pip-version-check -r requirements.txt
COPY backend/alembic.ini ./
COPY backend/app ./app
COPY sintetik /srv/sintetik
COPY deploy/entrypoint.sh /usr/local/bin/panel-entrypoint
COPY --from=frontend /src/dist /srv/frontend/dist
# COPY keeps the modes of the checkout. On a server with a strict umask nobody but root could read the code.
RUN chmod -R a+rX /srv /usr/local/bin/panel-entrypoint

USER panel
ENV ENVIRONMENT=prod DATA_DIR=/data
VOLUME /data
EXPOSE 8000
# The long start period is for migrations of a large database. It does not hide a crash: that shows at once.
HEALTHCHECK --interval=30s --timeout=5s --start-period=300s --retries=3 \
    CMD ["python", "-c", "import urllib.request as r; r.urlopen('http://127.0.0.1:8000/api/health', timeout=4)"]
ENTRYPOINT ["sh", "/usr/local/bin/panel-entrypoint"]
# One process on purpose: background imports and their lock live in its memory (docs/ARXITEKTURA.md).
# No access log: the addresses contain search texts, that is, people's names and phone numbers.
# No proxy headers: the application reads X-Forwarded-For itself, as far as TRUSTED_PROXY_COUNT allows.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", "--no-server-header", "--no-proxy-headers", "--timeout-graceful-shutdown", "20"]
