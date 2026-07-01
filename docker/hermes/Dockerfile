FROM chatos/python:3.11

ENV DEBIAN_FRONTEND=noninteractive
ENV HOME=/root

RUN mkdir -p /root/.pip \
    && printf "[global]\nindex-url = https://mirrors.aliyun.com/pypi/simple/\ntrusted-host = mirrors.aliyun.com\n" \
       > /root/.pip/pip.conf

RUN printf "Types: deb\nURIs: https://mirrors.aliyun.com/debian/\nSuites: bookworm bookworm-updates\nComponents: main contrib non-free non-free-firmware\nSigned-By: /usr/share/keyrings/debian-archive-keyring.gpg\n\nTypes: deb\nURIs: https://mirrors.aliyun.com/debian-security/\nSuites: bookworm-security\nComponents: main contrib non-free non-free-firmware\nSigned-By: /usr/share/keyrings/debian-archive-keyring.gpg\n" \
    > /etc/apt/sources.list.d/debian.sources

RUN apt-get update && apt-get install -y \
    curl ca-certificates gnupg git jq procps \
    && rm -rf /var/lib/apt/lists/*

# Install Hermes non-interactively via env vars
RUN curl -fsSL https://hermes-agent.nousresearch.com/install.sh | \
    HERMES_SETUP=full HERMES_BACKEND=local HERMES_SKIP_GATEWAY=1 bash

# Ensure hermes binary is on PATH (installer typically drops it in ~/.local/bin)
ENV PATH="/root/.local/bin:${PATH}"

RUN pip3 install --no-cache-dir fastapi uvicorn python-multipart pyyaml

RUN mkdir -p /root/.hermes/sessions /workspace /app

COPY api-server.py /app/api-server.py
COPY entrypoint.sh /app/entrypoint.sh
RUN chmod +x /app/entrypoint.sh

EXPOSE 9000
WORKDIR /workspace

HEALTHCHECK --interval=30s --timeout=10s --start-period=15s --retries=3 \
  CMD curl -f http://localhost:9000/health || exit 1

ENTRYPOINT ["/app/entrypoint.sh"]
