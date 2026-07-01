#!/bin/bash
set -e

# Build the image — openclaw.json inside is an empty template (no credentials).
# Credentials are injected at runtime by example.py via POST /config.
docker build -f Dockerfile.cluster -t openclaw-cluster:v1 .

# Uncomment to export for transfer:
# docker save -o openclaw-cluster_v1.tar openclaw-cluster:v1