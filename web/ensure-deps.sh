#!/bin/sh
# Reinstalls node_modules only when package-lock.json differs from the copy
# saved after the last install, so a one-off run never reinstalls under a dev
# server that is already running.
set -eu
cd "$(dirname "$0")"

if ! cmp -s package-lock.json node_modules/.lock-stamp; then
  npm ci
  cp package-lock.json node_modules/.lock-stamp
fi
