#!/bin/bash
set -e

mkdir -p /root/.config/claude-code-proxy /workspace /root/.claude

if [ -f /root/.config/claude-code-proxy/config.json ]; then
    echo "✓ Config detected — Claude Code ready"
else
    echo "⚠ No config yet — upload config.json via POST /config"
fi

exec python3 /app/api-server.py
