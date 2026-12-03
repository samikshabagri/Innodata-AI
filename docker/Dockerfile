# Crucible pipeline image: Python 3.12 + git + Docker CLI/Compose + pinned deps.
# The pipeline drives the HOST Docker daemon through the mounted socket, so the repo must be
# mounted at the same absolute path inside the container (see docker/run.sh).
FROM docker:27-cli AS dockercli

FROM python:3.12.8-slim-bookworm
RUN apt-get update \
 && apt-get install -y --no-install-recommends git ca-certificates make \
 && rm -rf /var/lib/apt/lists/*
COPY --from=dockercli /usr/local/bin/docker /usr/local/bin/docker
COPY --from=dockercli /usr/local/libexec/docker/cli-plugins /usr/local/libexec/docker/cli-plugins
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --disable-pip-version-check -r /tmp/requirements.txt
RUN git config --system --add safe.directory '*'
ENV PYTHONUTF8=1 PYTHONIOENCODING=utf-8 PYTHONDONTWRITEBYTECODE=1
COPY docker/entrypoint.sh /usr/local/bin/crucible-entrypoint
RUN chmod +x /usr/local/bin/crucible-entrypoint
ENTRYPOINT ["crucible-entrypoint"]
CMD ["verify"]
