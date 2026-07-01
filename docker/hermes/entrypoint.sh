#!/bin/bash
set -e

mkdir -p /root/.hermes/sessions /workspace

if [ -f /root/.hermes/config.yaml ]; then
    echo "✓ Config detected — Hermes ready"
else
    echo "⚠ No config yet — upload config via POST /config"
fi

exec python3 /app/api-server.py
