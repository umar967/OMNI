FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PLAYWRIGHT_BROWSERS_PATH=/opt/browser \
    OMNI_CONTAINER_PILOT=1 OMNI_DATA_DIR=/data
WORKDIR /opt/omni
RUN apt-get update && apt-get install -y --no-install-recommends libatomic1 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt
RUN python -m playwright install-deps chromium && rm -rf /var/lib/apt/lists/*
RUN PLAYWRIGHT_DOWNLOAD_CONNECTION_TIMEOUT=120000 python -m playwright install --only-shell chromium
RUN useradd --create-home --uid 10001 omni && mkdir /data .omni-db && chown omni /data .omni-db
COPY alembic.ini .
COPY Backend Backend
RUN sed -i 's/\r$//' Backend/isolated-chrome && chmod 755 Backend/isolated-chrome
COPY Frontend Frontend
COPY --chown=omni:omni Backend/personas /data/personas
USER omni
RUN python -c "from Backend.app.server import app"
CMD ["python","-m","uvicorn","Backend.app.server:app","--host","0.0.0.0","--port","8000","--no-proxy-headers"]
