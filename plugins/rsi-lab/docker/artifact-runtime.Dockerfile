ARG BASE=corsi-cannbench-runtime:local
FROM docker:27-cli AS docker_cli
FROM ${BASE}
COPY --from=docker_cli /usr/local/bin/docker /usr/local/bin/docker
WORKDIR /tmp/corsi-package
COPY pyproject.toml ./
COPY docs/zh/how-to/tree-exploration.md docs/zh/how-to/tree-exploration.md
COPY LICENSE Third_Party_Open_Source_Software_Notice.txt ./
COPY plugins/rsi-lab/frontend/dist/fonts/*-OFL.txt plugins/rsi-lab/frontend/dist/fonts/
COPY src src
COPY library library
COPY config config
COPY examples examples
COPY tools tools
COPY experiments experiments
RUN /opt/rsi-agents/bin/python3 -m pip install --no-cache-dir --no-deps . && rm -rf /tmp/corsi-package
WORKDIR /opt/corsi
