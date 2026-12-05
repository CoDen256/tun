FROM python:3.12-slim

# Build context is the repository root (see shadow/compose.yaml), so every
# COPY source is shadow/-prefixed. This is what lets a later change COPY from
# shared top-level libraries (zone-isolation task 1.2's libs/pyservice).

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# ffmpeg (and ffprobe) is load-bearing in THREE places now. It used to be
# here "for yt-dlp's audio-extraction postprocessing step, nothing else —
# shadow decodes no audio itself"; that was true until 2026-11-15 and is now
# stale, so it is corrected here rather than deleted (shadow-studying-mode):
#
#   1. yt-dlp's audio extraction, as before;
#   2. the ONE transcode of an uploaded book to a mono Opus master;
#   3. silence analysis (`silencedetect`, writing no audio) and chapter
#      chunks (`-c copy`, a stream copy, no re-encode).
#
# What is still true, and is the distinction that made the reversal safe:
# shadow decodes nothing PER REQUEST. The failure originally reverted was a
# multi-GB decode on upload, on split and on every chapter-audio request
# with nothing cached. See shadow/audio.py. No build-essential:
# unlike phonexa this image has no parselmouth/numpy to compile, which is
# most of why it builds in a fraction of phonexa's time. That asymmetry is
# the deploy-granularity half of the split (design.md's row C).
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    curl \
    unzip \
    && rm -rf /var/lib/apt/lists/*

# yt-dlp (youtube-extract, ytdlp-client-unification) needs a JS runtime to
# solve YouTube's player challenges — recent yt-dlp defaults to deno and
# warns ("No supported JavaScript runtime could be found") without one,
# which in practice correlates with YouTube's "Sign in to confirm you're
# not a bot" extraction failures (confirmed live against this exact image).
# Same install as stabbur's Dockerfile, verbatim — via deno's own install
# script (no apt package) into a fixed path already on PATH for the app
# user below.
ENV DENO_INSTALL=/usr/local
RUN curl -fsSL https://deno.land/install.sh | sh

COPY shadow/requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Backend
COPY shadow/app.py shadow/shadowing.py shadow/phonexa_client.py shadow/audio.py shadow/progress.py shadow/appsettings.py ./
COPY shadow/db/ ./db/
COPY shadow/alembic.ini .
COPY shadow/alembic/ ./alembic/
COPY shadow/scripts/ ./scripts/

# Frontend assets
COPY shadow/shadow.html shadow/settings.html ./
COPY shadow/js/ ./js/
COPY shadow/css/ ./css/
# PWA icons (task 5.1); drawn by scripts/make_icons.py, committed as PNGs.
COPY shadow/icons/ ./icons/

EXPOSE 5051

# One entrypoint shape across all four Python services (zone-isolation):
# scripts/bootstrap.py binds the port first and migrates in the background,
# so a cluster outage costs the shadowing LIST, not the page. Needs `/libs`
# on PYTHONPATH; see compose.yaml.
CMD ["python", "-m", "scripts.bootstrap"]
