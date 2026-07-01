#!/bin/bash
set -e
docker build -f Dockerfile.cluster -t codex-cluster:v1 .
# docker save -o codex-cluster_v1.tar codex-cluster:v1
