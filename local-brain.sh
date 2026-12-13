#!/usr/bin/env bash
# Starts a local llama.cpp brain. Set LOKAL_LLAMA and LOKAL_MODEL in .env first.
cd "$(dirname "$0")"
LLAMA=$(grep -E '^LOKAL_LLAMA=' .env | cut -d= -f2-)
MODEL=$(grep -E '^LOKAL_MODEL=' .env | cut -d= -f2-)
[ -x "$LLAMA" ] || { echo "llama-server not found. Set LOKAL_LLAMA in .env"; exit 1; }
[ -f "$MODEL" ] || { echo "Model not found. Set LOKAL_MODEL in .env"; exit 1; }
echo "Local brain running at http://localhost:8080 ..."
exec "$LLAMA" -m "$MODEL" -ngl 99 -c 4096 --port 8080 --host 127.0.0.1 --jinja
