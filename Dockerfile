FROM public.ecr.aws/docker/library/python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential git libjpeg62-turbo-dev zlib1g-dev ffmpeg libcairo2 libsndfile1 fonts-noto-core curl \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN python -m pip install --upgrade pip && pip install -r requirements.txt
COPY . .
RUN python -m pip install .
RUN useradd --create-home --uid 10001 planet \
    && mkdir -p /data /backups /app/outputs \
    && chown -R planet:planet /app /data /backups
USER planet
ENV PLANET_TODAY_DB_PATH=/data/planet_today.sqlite3 HOME=/tmp
EXPOSE 8501
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
  CMD ["python","scripts/container_healthcheck.py"]
CMD ["python","-m","streamlit","run","app.py","--server.address=0.0.0.0","--server.port=8501","--server.headless=true"]
