# The API and the evening refresh (same image, two commands). Build from the repository root.
FROM python:3.12-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml uv.lock README.md LICENSE ./
RUN uv sync --locked --no-dev --no-install-project
COPY backend ./backend

FROM python:3.12-slim
ENV PATH=/app/.venv/bin:$PATH PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/app
RUN useradd --uid 10001 --no-create-home invesit
WORKDIR /app
COPY --from=build /app /app
# Everything that changes lives on the /data volume; the code keeps its usual paths.
RUN mkdir -p /data/real /data/raw backend/data/raw \
    && ln -s /data/real backend/data/real \
    && ln -s /data/raw backend/data/raw/cmf_vl \
    && chown -R invesit /data
USER invesit
VOLUME /data
EXPOSE 8000
# One worker: conversations and limits are in its memory. No access log: it would keep addresses.
# Only Caddy can reach this port, and it writes the visitor's address itself.
CMD ["uvicorn", "backend.api.main:app", "--host", "0.0.0.0", "--port", "8000", \
     "--proxy-headers", "--forwarded-allow-ips", "*", "--no-access-log", "--no-server-header"]
