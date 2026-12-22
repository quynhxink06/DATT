FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/cache/huggingface

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY requirements-rag.txt /app/requirements-rag.txt
RUN pip install --upgrade pip \
    && pip install -r /app/requirements-rag.txt

COPY requirements-app.txt /app/requirements-app.txt
RUN pip install -r /app/requirements-app.txt

COPY scripts/ /app/scripts/
COPY app/ /app/app/

RUN chmod +x /app/scripts/*.sh \
    && mkdir -p /cache/huggingface /rag /data/app_db /secrets

EXPOSE 8000

CMD ["uvicorn", "app.rag_api:app", "--host", "0.0.0.0", "--port", "8000"]
