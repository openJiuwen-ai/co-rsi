# Build context: the repository root. Credentials and host code are never baked into this image.
FROM rsi-cannbench:clean@sha256:84c9a40c6083acbccaccbe0a0775a8a5b6ff71a1679bb143eabba77971217d00
RUN /opt/rsi-agents/bin/pip install 'paramiko==4.0.0' 'invoke==3.0.3' 'pynacl==1.6.2' \
    'openai==3.45.0' 'python-dotenv>=1,<2' 'PyYAML>=6,<7' 'requests>=2,<3'
RUN groupadd -g 10001 corsi-agent && \
    useradd -u 10001 -g 10001 -m -s /bin/sh corsi-agent && \
    mkdir -p /opt/private-bench /opt/corsi /work /root/.ssh /run/corsi-private && \
    install -d -o 10001 -g 10001 -m 700 /home/corsi-agent/.jiuwenswarm /home/corsi-agent/.jiuwenswarm/config && \
    chmod 700 /opt/private-bench /root/.ssh /run/corsi-private
COPY LICENSE Third_Party_Open_Source_Software_Notice.txt /opt/corsi/
COPY plugins/rsi-lab/frontend/dist/fonts/*-OFL.txt /opt/corsi/plugins/rsi-lab/frontend/dist/fonts/
COPY src /opt/corsi/src
COPY library /opt/corsi/library
COPY config /opt/corsi/config
COPY examples/__init__.py /opt/corsi/examples/
COPY examples/cannbench_operator/*.py /opt/corsi/examples/cannbench_operator/
COPY examples/cannbench_operator/knowledge /opt/corsi/examples/cannbench_operator/knowledge
COPY examples/cannbench_operator/task /opt/corsi/examples/cannbench_operator/task
COPY examples/cannbench_operator/operator_options.json /opt/corsi/examples/cannbench_operator/operator_options.json
RUN --mount=type=bind,source=pyproject.toml,target=/opt/corsi/pyproject.toml,readonly \
    --mount=type=bind,source=examples,target=/opt/corsi/examples,readonly \
    --mount=type=bind,source=docs/zh/how-to/tree-exploration.md,target=/opt/corsi/docs/zh/how-to/tree-exploration.md,readonly \
    /opt/rsi-agents/bin/pip install --no-deps /opt/corsi
COPY containers/cannbench/entrypoint.sh /usr/local/bin/corsi-product
COPY containers/cannbench/agent.sh /usr/local/bin/corsi-cannforge-agent
COPY containers/cannbench/agent_dispatch.sh /usr/local/libexec/corsi-agent-dispatch
COPY containers/cannbench/launch.py /usr/local/libexec/corsi-launch.py
RUN sed -i 's/\r$//' /usr/local/bin/corsi-product /usr/local/bin/corsi-cannforge-agent /usr/local/libexec/corsi-agent-dispatch \
    && chmod 755 /usr/local/bin/corsi-product /usr/local/bin/corsi-cannforge-agent /usr/local/libexec/corsi-agent-dispatch
ENV PATH="/opt/rsi-agents/bin:/usr/local/bin:$PATH" PYTHONPATH="/opt/corsi/src:/opt/corsi" PYTHONDONTWRITEBYTECODE=1 CORSI_CANNBENCH_MODEL_CONFIG=/run/corsi-private/model-config TMPDIR=/work/tmp
WORKDIR /opt/corsi
ENTRYPOINT ["/usr/local/bin/corsi-product"]
CMD ["--help"]
