# FinCouncil - Milestone 2 agentic systems
# non-root image that runs main.py. No API key is baked in: it is read from the
# environment (docker-compose.yaml passes it from .env at run time).

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# dependencies first so the layer is cached when only the code changes
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# run as an unprivileged user
RUN useradd --create-home --uid 1000 appuser

COPY --chown=appuser:appuser agents/ ./agents/
COPY --chown=appuser:appuser core/ ./core/
COPY --chown=appuser:appuser infra/ ./infra/
COPY --chown=appuser:appuser data/ ./data/
COPY --chown=appuser:appuser main.py ./

USER appuser

# python main.py --case 1
ENTRYPOINT ["python", "main.py"]
CMD ["--case", "1"]
