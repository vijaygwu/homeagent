# The production image: the server's code and the built screens, for a host
# that is pointed at this repository (docs/specs/h1-demo-hosting.md). The
# laptop's stack does not use it: server/Dockerfile and web/Dockerfile build
# the development images, which hold no code.

# 1. The screens. A build that fails, on a type error among them, fails the
# image.
FROM node:24-slim AS screens

WORKDIR /repo/web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

# 2. The server, with uv as server/Dockerfile takes it and the variables
# that file sets.
FROM python:3.13-slim

COPY --from=ghcr.io/astral-sh/uv:0.9.30 /uv /uvx /usr/local/bin/

# The environment lives outside /repo. A line a command prints reaches a
# host's log when it is printed.
ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_PYTHON_DOWNLOADS=never \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

WORKDIR /repo/server
COPY server/pyproject.toml server/uv.lock server/.python-version ./
# Without the dev group, and compiled when installed: the image's user
# cannot write bytecode later, and every start would compile it anew.
RUN uv sync --frozen --no-dev --compile-bytecode

ENV UV_FROZEN=1 \
    UV_NO_SYNC=1

# The image's user is not root, has a home folder it can write to, where
# gunicorn makes its control socket, and owns /repo/var, which is empty and
# is where the release job writes the world. Everything else under /repo
# belongs to root: the user can write neither the code nor the screens.
RUN useradd --uid 10001 --create-home --shell /usr/sbin/nologin app \
    && mkdir /repo/var \
    && chown app:app /repo/var

COPY server/ /repo/server/
COPY --from=screens /repo/web/dist /repo/web/dist

# HA_HTTPS is 1 here, so that a host which is given no such variable still
# marks its cookies Secure and refuses the secrets of .env.example. The
# laptop's production stack, which is plain HTTP, sets it to 0.
# PGCONNECT_TIMEOUT is read by the database driver: an attempt to connect
# that gets no answer gives up after five seconds.
ENV HA_SCREENS_DIR=/repo/web/dist \
    HA_HTTPS=1 \
    PGCONNECT_TIMEOUT=5

USER app

# Shell form, so that PORT is read when the container starts. The app waits
# for the release job's migrations and only then serves. gunicorn is told to
# take a forwarded protocol from no caller: the server sees plain HTTP
# whatever address a host's edge calls from. No ENTRYPOINT.
CMD python manage.py wait_for_migrations && exec gunicorn homeagent.wsgi --bind 0.0.0.0:${PORT:-8000} --workers 3 --forwarded-allow-ips ""
