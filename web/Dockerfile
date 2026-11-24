FROM node:24-slim

WORKDIR /repo/web
COPY package.json package-lock.json ./
# The stamp is what ensure-deps.sh compares against. It is copied into the
# web_node_modules volume the first time that volume is mounted.
RUN npm ci && cp package-lock.json node_modules/.lock-stamp
