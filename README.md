# Phase 4 · Задание 1 — пара FastAPI + Streamlit

Учебный проект: две обученные модели с **Фазы 2** отдаются через **FastAPI** (бэкенд) и
демонстрируются в **Streamlit** (фронтенд).

- 📝 **Текст** — BiLSTM-классификатор **темы** русских Telegram-постов (5 тем: технологии,
  искусство, маркетинг, образование, здоровье/медицина; датасет `tg_channels`).
- 🌤️ **Изображения** — ResNet18, 11 классов погоды (rain, snow, lightning …).

```
Streamlit (UI)  ──HTTP──►  FastAPI (/predict/...)  ──►  PyTorch-модели
```

## Структура

```
app/
  main.py              # FastAPI: эндпоинты /health, /predict/text, /predict/image
  models.py            # загрузка моделей + predict_text / predict_image
streamlit_app.py       # фронтенд (дергает FastAPI по HTTP)
models/
  image/resnet18_weather.pth
  text/topic_lstm.pt   # веса + config (классы) BiLSTM
  text/topic_vocab.json# словарь модели
notebooks/
  fastapi_basics.ipynb # 👈 учим FastAPI с нуля (через TestClient)
  teaching.ipynb       # связка FastAPI ↔ Streamlit целиком
  train_lstm.ipynb     # обучение текстовой модели (tg_channels)
samples/               # тестовые картинки
```

## Установка

Зависимости управляются через [uv](https://docs.astral.sh/uv/):

```bash
uv sync
```

## Как запустить

Нужно **два терминала** (сначала бэкенд, потом фронт):

```bash
# 1) бэкенд FastAPI  ->  http://127.0.0.1:8000  (Swagger: /docs)
uv run uvicorn app.main:app --reload

# 2) фронтенд Streamlit
uv run streamlit run streamlit_app.py
```

Адрес API настраивается переменной окружения `API_URL` (по умолчанию `http://127.0.0.1:8000`) —
пригодится при деплое (пункт 3).

## Учебный ноутбук

Главный артефакт для разбора — [notebooks/teaching.ipynb](notebooks/teaching.ipynb).
Открой и запускай ячейки сверху вниз:

```bash
uv run jupyter lab notebooks/teaching.ipynb
```

## Эндпоинты API

| Метод | Путь | Вход | Выход |
|-------|------|------|-------|
| GET  | `/health` | — | `{"status":"ok"}` |
| POST | `/predict/text`  | JSON `{"text":"..."}` | `{"label","score"}` |
| POST | `/predict/image` | файл (multipart) | `{"label","confidence"}` |

Пример:

```bash
curl -X POST http://127.0.0.1:8000/predict/text \
  -H "Content-Type: application/json" \
  -d '{"text":"В музее открылась выставка живописи известного художника"}'

curl -X POST http://127.0.0.1:8000/predict/image -F "file=@samples/rain.jpg"
```

## Заметка про качество

Текстовая модель (BiLSTM) даёт ~**79%** на 5 классов тем — это объективно сложнее бинарной
задачи, плюс текст Telegram «грязный» (ссылки, склейки слов). Поднять можно лучшей чисткой,
лемматизацией или предобученными эмбеддингами/трансформером. Модель можно заменить, не трогая API.
