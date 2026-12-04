FROM python:3.13-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends postgresql-client \
    && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:0.9.30 /uv /uvx /usr/local/bin/

# Temporal's CLI, out of the image the development stack runs as its
# server (docs/specs/s2-work-on-temporal.md). The tests start a server of
# that version from this binary, with no download. docker-compose.yml names
# the same tag, and a test holds the two to each other.
COPY --from=temporalio/temporal:1.10.1 /usr/local/bin/temporal /usr/local/bin/temporal

# The environment lives outside /repo, so the mounted source cannot hide it.
ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_PYTHON_DOWNLOADS=never \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

WORKDIR /repo/server
COPY pyproject.toml uv.lock .python-version ./
# With the group `graph`: LangGraph, for the Owner reply agent's repair loop
# (docs/specs/m4-2-3-owner-reply-repair.md). The production Dockerfile
# installs no group, so a hosted copy holds none of its packages.
#
# And with the dependency groups a build names beside it: none, unless a
# build names some. docker-compose.yml hands the build of `tools`, and of
# no other service, `--group tune`, the tuning harness's two tools
# (docs/specs/t2-a-tuning-harness.md), so the images of `server` and
# `worker` hold neither.
ARG HA_UV_GROUPS=""
RUN uv sync --frozen --group graph ${HA_UV_GROUPS}

# From here on `uv run` uses the environment as built: no re-lock, no re-install.
ENV UV_FROZEN=1 \
    UV_NO_SYNC=1
