FROM ubuntu:24.04
LABEL org.opencontainers.image.source=https://github.com/chethu0612/patchpilot

RUN apt-get update && \
    apt-get install -y --no-install-recommends python3 python3-psutil python3-requests && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /agent

ENV PYTHONUNBUFFERED=1

COPY collector.py agent.py ./

CMD ["python3", "-u", "agent.py"]