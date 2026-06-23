# Образ для БЭКЕНДА (FastAPI + модели). Фронт (Streamlit) сюда не входит — он на Streamlit Cloud.
FROM python:3.12-slim

# uv — менеджер зависимостей
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy

# Сначала только манифесты — чтобы слой с зависимостями кэшировался отдельно от кода
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# Затем код API и веса моделей
COPY app ./app
COPY models ./models

# venv от uv — на PATH, чтобы запускать uvicorn напрямую
ENV PATH="/app/.venv/bin:$PATH"

EXPOSE 8000
# 0.0.0.0 — слушаем все интерфейсы, чтобы API был доступен снаружи сервера
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
