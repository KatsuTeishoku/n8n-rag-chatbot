#!/bin/sh
# Creates .env from .env.example with fresh random secrets (never overwrites an existing .env). chmod 600.
set -eu
cd "$(dirname "$0")/.."
if [ -f .env ]; then echo ".env already exists - not overwriting"; exit 0; fi
rnd() { if command -v openssl >/dev/null 2>&1; then openssl rand -hex "$1"; else head -c "$1" /dev/urandom | od -An -tx1 | tr -d ' \n'; fi; }
umask 077
sed -e "s/^QDRANT_API_KEY=.*/QDRANT_API_KEY=$(rnd 32)/" .env.example > .env
if [ "${WITH_APP_KEY:-0}" = "1" ]; then sed -i "s/^RAG_API_KEY=.*/RAG_API_KEY=$(rnd 24)/" .env; fi
chmod 600 .env
echo ".env created (chmod 600) with a random QDRANT_API_KEY (set WITH_APP_KEY=1 to also generate RAG_API_KEY)"
