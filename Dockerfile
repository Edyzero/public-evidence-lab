FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016 AS runtime
WORKDIR /app
RUN pip install --no-cache-dir uv==0.13.10
COPY pyproject.toml uv.lock README.md LICENSE LICENSE-FIXTURES ./
COPY src ./src
RUN uv sync --locked --no-dev
COPY tools ./tools
COPY third_party ./third_party
COPY config ./config
RUN useradd --create-home lab && mkdir /app/state && chown lab:lab /app/state
USER lab
EXPOSE 8766
HEALTHCHECK --interval=30s --timeout=5s CMD ["/app/.venv/bin/python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8766/health', timeout=3)"]
CMD ["/app/.venv/bin/python", "tools/population_demo.py", "--listen-host", "0.0.0.0"]

FROM runtime AS verification
USER root
RUN uv sync --locked
COPY tests ./tests
COPY evaluation ./evaluation
USER lab
CMD ["/app/.venv/bin/python", "-m", "pytest", "-q", "-p", "no:cacheprovider"]
