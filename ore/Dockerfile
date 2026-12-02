FROM python:3.12-slim

# Build context is the repository root (see ore/compose.yaml), so every COPY
# source is ore/-prefixed — the same shape as shadow/Dockerfile. No ffmpeg
# and no compiler: Øre decodes no audio server-side (the takes are served
# byte-for-byte off the read-only mount, and the operator's own recording
# never leaves the browser — design §8).

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY ore/requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Backend
COPY ore/app.py ore/catalogue.py ore/progress.py ore/mastery.py ore/path.py ./
COPY ore/db/ ./db/
COPY ore/alembic.ini .
COPY ore/alembic/ ./alembic/
COPY ore/scripts/ ./scripts/
# The two hand-kept data files the catalogue reads (design §4.4 and §5).
COPY ore/pairs_override.json ore/intonation_words.json ./

# Frontend: the accepted mockup, implemented (ui/), and the PWA icons.
COPY ore/ui/ ./ui/
COPY ore/icons/ ./icons/

EXPOSE 5058

# Serve before migrate (D157): scripts/bootstrap.py binds the port first and
# builds the catalogue and the schema in the background. Needs /libs on
# PYTHONPATH; see compose.yaml.
CMD ["python", "-m", "scripts.bootstrap"]
