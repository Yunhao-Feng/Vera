#!/bin/bash
set -e

mkdir -p /root/.openclaw/agents/main/sessions /workspace

if [ -f /root/.openclaw/openclaw.json ]; then
    echo "✓ Config detected — gateway will auto-start"
else
    echo "⚠ No config yet — upload openclaw.json via POST /config"
fi

exec python3 /app/cluster-api-server.py
