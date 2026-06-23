"""
FastAPI-приложение — «backend». Отдаёт два ML-эндпоинта поверх HTTP.

Запуск:
    uv run uvicorn app.main:app --reload

Интерактивная документация (Swagger) после запуска:
    http://127.0.0.1:8000/docs
"""

from fastapi import FastAPI, File, UploadFile
from pydantic import BaseModel

from .models import predict_image, predict_text

app = FastAPI(
    title="Phase 4 — FastAPI ML API",
    description="Две модели с Фазы 2: тональность текста (IMDB) и классификация погоды (ResNet18).",
    version="1.0.0",
)


class TextIn(BaseModel):
    """Тело запроса для /predict/text."""
    text: str


@app.get("/health")
def health():
    """Проверка, что сервис жив (пригодится для деплоя/мониторинга)."""
    return {"status": "ok"}


@app.post("/predict/text")
def predict_text_endpoint(payload: TextIn):
    """Классификация тональности отзыва: positive / negative."""
    return predict_text(payload.text)


@app.post("/predict/image")
async def predict_image_endpoint(file: UploadFile = File(...)):
    """Классификация типа погоды на изображении (11 классов)."""
    image_bytes = await file.read()
    return predict_image(image_bytes)
