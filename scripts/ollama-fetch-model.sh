#!/bin/sh
# Sandbox workaround (NOT needed on a normal machine - there "docker compose up" runs rag-ollama-init, or use
# "docker exec rag-ollama ollama pull <model>"). On the build box DNS answers with 198.18.x.x proxy addresses and
# Ollama refuses registry redirects to non-public IPs, so this downloads the model from registry.ollama.ai with curl,
# verifies every blob's SHA-256, and copies manifest + blobs into the container's model store.
# Usage: scripts/ollama-fetch-model.sh nomic-embed-text [rag-ollama]
set -eu
MODEL="$1"; CT="${2:-rag-ollama}"; NAME="${MODEL%%:*}"; TAG="${MODEL#*:}"; [ "$TAG" = "$MODEL" ] && TAG=latest
case "$NAME" in */*) REPO="$NAME";; *) REPO="library/$NAME";; esac
WORK="${TMPDIR:-/tmp}/ollama-fetch/$REPO/$TAG"; mkdir -p "$WORK/blobs"
REG=https://registry.ollama.ai/v2/$REPO
[ -f "$WORK/manifest" ] || curl -fsSL -H 'Accept: application/vnd.docker.distribution.manifest.v2+json' "$REG/manifests/$TAG" -o "$WORK/manifest"
for d in $(python3 -c "import json,sys;m=json.load(open(sys.argv[1]));print(' '.join([m['config']['digest']]+[l['digest'] for l in m['layers']]))" "$WORK/manifest"); do
  f="$WORK/blobs/sha256-${d#sha256:}"
  if [ ! -f "$f" ] || [ "$(sha256sum "$f" | cut -d' ' -f1)" != "${d#sha256:}" ]; then
    echo "downloading $d"; curl -fsSL --retry 3 "$REG/blobs/$d" -o "$f"
  fi
  [ "$(sha256sum "$f" | cut -d' ' -f1)" = "${d#sha256:}" ] || { echo "SHA-256 mismatch for $d"; exit 1; }
done
SUDO=""; docker info >/dev/null 2>&1 || SUDO=sudo
$SUDO docker exec "$CT" mkdir -p /root/.ollama/models/blobs "/root/.ollama/models/manifests/registry.ollama.ai/$REPO"
for f in "$WORK"/blobs/*; do $SUDO docker cp "$f" "$CT":/root/.ollama/models/blobs/; done
$SUDO docker cp "$WORK/manifest" "$CT:/root/.ollama/models/manifests/registry.ollama.ai/$REPO/$TAG"
echo "installed $MODEL into $CT (all blobs SHA-256 verified)"; $SUDO docker exec "$CT" ollama list
