# Add the standard RSI Lab Python entry point to the existing training runtime.
FROM corsi-tetris-continuous:local
USER root
RUN test -x /opt/corsi-env/bin/python3 && ln -s /opt/corsi-env /opt/rsi-agents
