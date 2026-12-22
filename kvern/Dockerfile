FROM python:3.12-slim

# Build context is the repository root (see kvern/compose.yaml), so every COPY
# source is kvern/-prefixed — the same shape as ore/Dockerfile. No compiler:
# tantivy ships manylinux wheels, and kvern decodes no media at all (it fetches
# subtitle text and catalogue JSON, never video or audio).

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY kvern/requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# One image, two processes (design K1): the backend's CMD below and the
# crawler's `command:` in compose both live here, so there is exactly one
# build and the two can never drift apart in their dependencies.
COPY kvern/app.py kvern/settings.py kvern/paths.py ./
COPY kvern/db/ ./db/
COPY kvern/nrk/ ./nrk/
COPY kvern/crawl/ ./crawl/
COPY kvern/subs/ ./subs/
COPY kvern/search/ ./search/
COPY kvern/archive/ ./archive/
COPY kvern/api/ ./api/
COPY kvern/alembic.ini .
COPY kvern/alembic/ ./alembic/
COPY kvern/scripts/ ./scripts/

# Frontend: the approved mockup, implemented (ui/), and the PWA icons.
COPY kvern/ui/ ./ui/
COPY kvern/icons/ ./icons/

# Documentation only, and it covers both halves of the one image: the
# backend serves on 5059 and the crawler's health probe on 5060. Neither is
# published — compose.override.yaml publishes 5059 on loopback for a
# standalone run, and the crawler publishes nothing at all.
EXPOSE 5059 5060

# Serve before migrate (D157): scripts/bootstrap.py binds the port first and
# brings the schema and the word-form table up in the background. Needs /libs
# on PYTHONPATH; see compose.yaml.
CMD ["python", "-m", "scripts.bootstrap"]
