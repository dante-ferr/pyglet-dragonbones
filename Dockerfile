# Headless test + render image: runs the test suite and renders the sample
# animation through pyglet's EGL backend (Mesa software rendering, no X server).
FROM python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libegl1 libgl1 libegl-mesa0 libgl1-mesa-dri libglu1-mesa \
        libfontconfig1 fonts-dejavu-core make \
    && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:0.9.24 /uv /usr/local/bin/uv

ENV UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PYGLET_HEADLESS=true \
    UV_NO_SYNC=1 \
    UV_CACHE_DIR=/tmp/uv-cache \
    HOME=/tmp

WORKDIR /app
COPY pyproject.toml uv.lock README.md .python-version ./
RUN uv sync --frozen --no-dev --no-cache --no-install-project
COPY . .
RUN uv sync --frozen --no-dev --no-cache

CMD ["sh", "-c", "make test && make render OUT=/out"]
