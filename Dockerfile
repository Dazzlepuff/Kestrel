FROM python:3.12.12-slim-bookworm@sha256:593bd06efe90efa80dc4eee3948be7c0fde4134606dd40d8dd8dbcade98e669c
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY requirements-runtime.txt ./
RUN pip install --no-cache-dir -r requirements-runtime.txt \
    && groupadd --gid 10001 kestrel \
    && useradd --uid 10001 --gid kestrel --no-create-home kestrel \
    && mkdir /state && chown kestrel:kestrel /state
COPY src ./src
COPY data/domains/taxonomy.json ./data/domains/taxonomy.json
COPY data/demo-websites.txt ./data/demo-websites.txt
COPY scripts ./scripts
USER kestrel
EXPOSE 8000 5514/udp
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "1", "--threads", "4", "--timeout", "60", "src.kestrel.web.app:create_app()"]
