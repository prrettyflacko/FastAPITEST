"""
Streamlit-приложение — «frontend».

ВАЖНО: Streamlit здесь НЕ загружает модели сам. Он только рисует интерфейс и
отправляет данные в FastAPI по HTTP (через requests). Так backend и UI развязаны:
их можно деплоить и масштабировать отдельно (FastAPI -> Selectel, фронт -> Streamlit Cloud).

Запуск (FastAPI должен быть уже поднят):
    uv run streamlit run streamlit_app.py
"""

import os

import requests
import streamlit as st

# Адрес FastAPI. Приоритет: Streamlit Cloud Secrets -> переменная окружения -> локальный дефолт.
# (на Streamlit Cloud значение задаётся в Settings → Secrets как  API_URL = "http://IP:8000")
try:
    API_URL = st.secrets["API_URL"]
except Exception:
    API_URL = os.environ.get("API_URL", "http://127.0.0.1:8000")

st.set_page_config(page_title="Phase 4 — FastAPI + Streamlit", page_icon="🤖", layout="wide")
st.title("🤖 Phase 4 — пара FastAPI + Streamlit")
st.caption(f"Frontend (Streamlit) дергает backend (FastAPI) по адресу: `{API_URL}`")

# Индикатор доступности backend
try:
    health = requests.get(f"{API_URL}/health", timeout=3)
    if health.ok:
        st.success("Backend FastAPI доступен ✅")
    else:
        st.warning(f"Backend ответил статусом {health.status_code}")
except requests.exceptions.RequestException:
    st.error(f"Не вижу backend по адресу {API_URL}. Запусти `uv run uvicorn app.main:app`.")

col_text, col_image = st.columns(2)

# --------------------------------------------------------------------------------------
# Левая колонка: текстовая модель (тональность)
# --------------------------------------------------------------------------------------
with col_text:
    st.header("📝 Тема текста")
    st.write("Модель: **BiLSTM**, обучена на русских Telegram-постах (~79%). "
             "5 тем: технологии, искусство, маркетинг, образование, здоровье/медицина.")
    text = st.text_area(
        "Текст поста",
        value="Новая нейросеть и свежий релиз фреймворка меняют разработку приложений.",
        height=120,
    )

    if st.button("Определить тему", use_container_width=True):
        try:
            resp = requests.post(f"{API_URL}/predict/text", json={"text": text}, timeout=15)
            resp.raise_for_status()
            data = resp.json()
            label = data["label"]
            score = data["score"]
            if label == "unknown":
                st.warning("Не удалось определить: пустой текст или нет распознаваемых слов.")
            else:
                st.success(f"**Тема:** `{label}`")
                st.info(f"**Уверенность:** {score:.2%}")
        except requests.exceptions.RequestException as e:
            st.error(f"Ошибка запроса к API: {e}")

# --------------------------------------------------------------------------------------
# Правая колонка: модель изображений (погода)
# --------------------------------------------------------------------------------------
with col_image:
    st.header("🌤️ Классификация погоды")
    st.write("Модель: ResNet18, 11 классов (rain, snow, lightning…). Загрузите фото или вставьте ссылку.")

    source = st.radio("Источник изображения:", ["Файл", "Ссылка (URL)"], horizontal=True)

    image_bytes = None       # байты картинки
    image_name = "image.jpg"

    if source == "Файл":
        uploaded = st.file_uploader("Изображение", type=["jpg", "jpeg", "png"])
        if uploaded is not None:
            image_bytes = uploaded.getvalue()
            image_name = uploaded.name
    else:
        url = st.text_input("Прямая ссылка на изображение (.jpg / .png)")
        if url:
            try:
                # картинку из интернета скачивает Streamlit, затем шлёт в тот же эндпоинт API
                r = requests.get(url, timeout=15, headers={"User-Agent": "Mozilla/5.0"})
                r.raise_for_status()
                image_bytes = r.content
                image_name = url.split("/")[-1] or "image.jpg"
            except requests.exceptions.RequestException as e:
                st.error(f"Не удалось загрузить картинку по ссылке: {e}")

    if image_bytes:
        st.image(image_bytes, caption="Изображение", use_container_width=True)
        if st.button("Распознать погоду", use_container_width=True):
            try:
                files = {"file": (image_name, image_bytes, "image/jpeg")}
                resp = requests.post(f"{API_URL}/predict/image", files=files, timeout=30)
                resp.raise_for_status()
                data = resp.json()
                st.success(f"**Класс:** `{data['label']}`")
                st.info(f"**Уверенность:** {data['confidence']:.2%}")
            except requests.exceptions.RequestException as e:
                st.error(f"Ошибка запроса к API: {e}")
