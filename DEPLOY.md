# Деплой: API на Selectel + UI на Streamlit Cloud

Это «прод-подобная» схема: бэкенд с моделями и фронтенд физически в разных местах,
связаны только публичным URL и контрактом HTTP/JSON.

```
            интернет
               │
   ┌───────────▼───────────┐        ┌────────────────────────────┐
   │   Streamlit Cloud      │  HTTP  │     Selectel Cloud Server   │
   │   (UI, лёгкий)         │ ─────► │  Docker: FastAPI + модели    │
   │   streamlit_app.py     │ ◄───── │  uvicorn :8000               │
   └────────────────────────┘  JSON  └────────────────────────────┘
        requirements.txt                  Dockerfile + models/
        Secret: API_URL                   порт 8000 открыт
```

Артефакты в репозитории:
- `Dockerfile`, `.dockerignore` — сборка образа бэкенда;
- `requirements.txt` — лёгкие зависимости фронта для Streamlit Cloud (только `streamlit`, `requests`);
- бэкенд читает порт/хост из команды запуска, фронт — `API_URL` из Secrets/env.

---

## Часть A. Бэкенд (FastAPI) на Selectel

### A1. Создать облачный сервер
1. Панель Selectel → **Облачная платформа** → создать **Cloud Server**.
2. ОС: **Ubuntu 22.04 LTS**. Конфигурация: **2 vCPU / 2–4 ГБ RAM**, диск **≥15 ГБ**
   (torch + образ занимают несколько ГБ).
3. Добавить **SSH-ключ** (или задать пароль).
4. В **фаерволе / группе безопасности** открыть входящий **TCP 8000** (и 22 для SSH).
5. Записать **публичный IP** сервера → дальше `SERVER_IP`.

### A2. Подключиться и поставить Docker
```bash
ssh root@SERVER_IP

curl -fsSL https://get.docker.com | sh        # установка Docker
```

### A3. Получить код на сервер
Вариант через GitHub (нужен запушенный репозиторий, см. часть B1):
```bash
git clone https://github.com/<ТВОЙ_АккаунтGitHub>/phase4.git
cd phase4
```
> Модели (`models/`, ~62 МБ) должны быть в репозитории — тогда сервер самодостаточен.
> Если хранишь их через Git LFS — на сервере выполни `git lfs install && git lfs pull`.

### A4. Собрать и запустить
```bash
docker build -t phase4-api .
docker run -d --name phase4-api --restart unless-stopped -p 8000:8000 phase4-api
```
`--restart unless-stopped` — контейнер сам поднимется после перезагрузки сервера.

### A5. Проверить
```bash
curl http://localhost:8000/health           # на сервере → {"status":"ok"}
```
С локального компьютера в браузере: **http://SERVER_IP:8000/docs** — должен открыться Swagger.
Если не открывается — проверь, что порт 8000 открыт в фаерволе Selectel.

Логи / перезапуск:
```bash
docker logs -f phase4-api
docker restart phase4-api
```

---

## Часть B. Фронтенд (Streamlit) на Streamlit Community Cloud

### B1. Запушить репозиторий на GitHub
```bash
# локально, из папки проекта
git add -A
git commit -m "Phase 4: FastAPI + Streamlit, deploy artifacts"
git branch -M main
git remote add origin https://github.com/<ТВОЙ_АккаунтGitHub>/phase4.git
git push -u origin main
```

### B2. Создать приложение
1. Зайти на **share.streamlit.io** под своим GitHub.
2. **Create app** → **Deploy from GitHub**.
3. Repository: твой `phase4`; Branch: `main`; **Main file path:** `streamlit_app.py`.
4. Зависимости подтянутся из корневого `requirements.txt` (только `streamlit`, `requests` — быстро).

### B3. Указать адрес API (главный шаг)
В приложении: **Settings → Secrets** — вставить:
```toml
API_URL = "http://SERVER_IP:8000"
```
Сохранить — приложение перезапустится и начнёт ходить к твоему API на Selectel.

### B4. Проверить
Открыть выданный Streamlit URL → вверху должно быть «Backend FastAPI доступен ✅»,
ввести русский текст / загрузить картинку → увидеть предсказание (ответ пришёл с Selectel).

---

## Заметки и улучшения

- **Почему фронту хватает http://**: Streamlit Cloud вызывает API **на стороне сервера**
  (Python `requests`), а не из браузера, поэтому mixed-content/CORS не мешают. Для «по-взрослому»
  всё же стоит повесить HTTPS на API.
- **HTTPS на API (опционально):** домен + `nginx` как reverse-proxy + `certbot` (Let's Encrypt),
  проксировать 443 → 8000. Тогда в Secrets укажешь `https://твой-домен`.
- **Размер образа:** дефолтный linux-torch тянет CUDA-библиотеки (большой образ), хотя мы считаем
  на CPU. Можно уменьшить, настроив установку CPU-сборки torch — это оптимизация, не обязательная для демо.
- **Безопасность:** сейчас порт 8000 открыт всему интернету без авторизации — нормально для учебного
  демо; для прода добавляют API-ключ/токен и ограничение по источникам.
- **Обновление API:** `git pull && docker build -t phase4-api . && docker restart phase4-api`
  (или пересоздать контейнер).
