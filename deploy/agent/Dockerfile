# Laptop agent for study pack generation (compose service `agent`, profile `agent`).
# Runs the Antigravity CLI (agy) behind bridge.py. It mounts no host folders: lesson text is
# untrusted, and agy can read any file it can see, so the container holds only agy, its login
# (named volume agent-home) and this script.
FROM debian:bookworm-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl python3 \
    && rm -rf /var/lib/apt/lists/*

RUN useradd --create-home agent
USER agent
WORKDIR /home/agent
ENV PATH=/home/agent/.local/bin:$PATH
RUN curl -fsSL https://antigravity.google/cli/install.sh | bash

COPY --chown=agent bridge.py /home/agent/bridge.py
EXPOSE 8787
CMD ["python3", "/home/agent/bridge.py"]
