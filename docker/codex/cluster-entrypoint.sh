#!/bin/bash
set -e

mkdir -p /root/.codex /workspace

if [ -f /root/.codex/config.toml ]; then
    echo "✓ Config detected — ready to accept prompts"
else
    echo "⚠ No config yet — upload config.toml via POST /config"
fi

exec python3 /app/cluster-api-server.py
