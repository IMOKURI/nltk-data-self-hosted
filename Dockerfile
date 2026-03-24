FROM python:3.12-slim AS builder

ARG NLTK_PACKAGES=popular
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV NLTK_PACKAGES=${NLTK_PACKAGES}
ENV NLTK_INDEX_URL=https://raw.githubusercontent.com/nltk/nltk_data/gh-pages/index.xml
ENV NLTK_DATA_ROOT=/srv/nltk-data

WORKDIR /app

COPY scripts/build_mirror.py /app/scripts/build_mirror.py

RUN python /app/scripts/build_mirror.py


FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV NLTK_DATA_ROOT=/srv/nltk-data
ENV PORT=8080

WORKDIR /app

COPY server.py /app/server.py
COPY --from=builder /srv/nltk-data /srv/nltk-data

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\", \"8080\")}/healthz', timeout=3).read()"

CMD ["python", "/app/server.py"]
