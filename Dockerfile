FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# System deps (bcrypt/cryptography wheels are prebuilt; keep image small)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libfuse2 \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml README.md ./
COPY src ./src

RUN pip install --upgrade pip && pip install ".[webdav,preview]"

EXPOSE 8000

# Persist the SQLite index + telethon sessions via a volume on /data
ENV TGVAULT_DB_URL=sqlite:////data/tgvault.db
VOLUME ["/data"]

CMD ["tgvault", "serve", "--host", "0.0.0.0", "--port", "8000"]
