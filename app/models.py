"""
Загрузка моделей и функции инференса.

Здесь собрана вся «ML-логика», отделённая от веб-слоя (FastAPI).
Так делают на проде: модели грузятся ОДИН раз при старте процесса, а эндпоинты
просто вызывают готовые функции predict_text / predict_image.

Две модели (обе обучены на Фазе 2):
  - изображения: ResNet18, 11 классов погоды;
  - текст: BiLSTM-классификатор ТЕМЫ русских Telegram-постов (5 классов, ~79% test acc).
"""

import io
import json
import re
from functools import lru_cache
from pathlib import Path

import torch
import torch.nn as nn
import torchvision.models as tv_models
import torchvision.transforms as transforms
from PIL import Image

# --------------------------------------------------------------------------------------
# Пути к артефактам (репозиторий самодостаточен — всё лежит в models/)
# --------------------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parent.parent
IMAGE_WEIGHTS = ROOT / "models" / "image" / "resnet18_weather.pth"
TEXT_WEIGHTS = ROOT / "models" / "text" / "topic_lstm.pt"
VOCAB_PATH = ROOT / "models" / "text" / "topic_vocab.json"

DEVICE = "cpu"

# --------------------------------------------------------------------------------------
# Модель изображений: ResNet18 «Погода»
# --------------------------------------------------------------------------------------
WEATHER_CLASSES = [
    "dew", "fogsmog", "frost", "glaze", "hail",
    "lightning", "rain", "rainbow", "rime", "sandstorm", "snow",
]

# Препроцессинг ровно как при обучении: Resize 224 + ImageNet-нормализация.
_image_transform = transforms.Compose(
    [
        transforms.Resize((224, 224)),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
    ]
)


@lru_cache(maxsize=1)
def load_image_model() -> nn.Module:
    """Собрать ResNet18 с нужной «головой» и загрузить веса. Кэшируется (грузим 1 раз)."""
    model = tv_models.resnet18(weights=None)
    num_ftrs = model.fc.in_features
    # «голова» из обучения: Dropout(0.4) + Linear(512 -> 11)
    model.fc = nn.Sequential(
        nn.Dropout(p=0.4),
        nn.Linear(num_ftrs, len(WEATHER_CLASSES)),
    )
    model.load_state_dict(torch.load(IMAGE_WEIGHTS, map_location=DEVICE))
    model.eval()
    return model


def predict_image(image_bytes: bytes) -> dict:
    """Байты картинки -> {label, confidence}. confidence — вероятность top-1 класса."""
    image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    tensor = _image_transform(image).unsqueeze(0).to(DEVICE)  # [1, 3, 224, 224]

    model = load_image_model()
    with torch.no_grad():
        logits = model(tensor)
        probs = torch.softmax(logits, dim=1)
        conf, idx = torch.max(probs, dim=1)

    return {"label": WEATHER_CLASSES[idx.item()], "confidence": round(conf.item(), 4)}


# --------------------------------------------------------------------------------------
# Модель текста: BiLSTM-классификатор ТЕМЫ русских Telegram-постов (5 классов)
# --------------------------------------------------------------------------------------
PAD, UNK = 0, 1


def clean_text(text: str) -> str:
    """Чистка под русский текст (как при обучении topic-модели): нижний регистр,
    убираем ссылки/упоминания, оставляем кириллицу, латиницу и цифры."""
    text = str(text).lower()
    text = re.sub(r"https?://\S+|t\.me/\S+|@\w+", " ", text)   # ссылки, @упоминания
    text = re.sub(r"[^а-яёa-z0-9\s]", " ", text)               # оставляем кириллицу/латиницу/цифры
    text = re.sub(r"\s+", " ", text).strip()
    return text


class TopicLSTM(nn.Module):
    """Двунаправленный LSTM с max+mean pooling, выход — num_classes тем. (см. train_lstm.ipynb)."""

    def __init__(self, vocab_size, emb_dim, hid_dim, layers, dropout, num_classes):
        super().__init__()
        self.embedding = nn.Embedding(vocab_size, emb_dim, padding_idx=PAD)
        self.lstm = nn.LSTM(emb_dim, hid_dim, num_layers=layers, batch_first=True,
                            bidirectional=True, dropout=dropout if layers > 1 else 0.0)
        self.dropout = nn.Dropout(dropout)
        self.fc = nn.Linear(hid_dim * 2 * 2, num_classes)  # *2 bidir, *2 (max+mean)

    def forward(self, x):
        mask = (x != PAD).unsqueeze(-1)             # [B, L, 1]
        emb = self.embedding(x)
        out, _ = self.lstm(emb)                     # [B, L, 2H]
        out = out.masked_fill(~mask, 0.0)
        lengths = mask.sum(1).clamp(min=1)
        mean_pool = out.sum(1) / lengths
        max_pool = out.masked_fill(~mask, -1e9).max(1).values
        h = torch.cat([max_pool, mean_pool], dim=1)
        return self.fc(self.dropout(h))             # [B, num_classes]


@lru_cache(maxsize=1)
def load_vocab() -> dict:
    """Словарь word -> int (<pad>=0, <unk>=1). Создан при обучении topic-модели (train_lstm.ipynb)."""
    with open(VOCAB_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


@lru_cache(maxsize=1)
def load_text_model():
    """Восстановить BiLSTM по сохранённому config. Возвращает (model, seq_len, classes)."""
    ckpt = torch.load(TEXT_WEIGHTS, map_location=DEVICE)
    cfg = ckpt["config"]
    model = TopicLSTM(cfg["vocab_size"], cfg["emb_dim"], cfg["hid_dim"],
                      cfg["layers"], cfg["dropout"], len(cfg["classes"]))
    model.load_state_dict(ckpt["state_dict"])
    model.eval()
    return model, cfg["seq_len"], cfg["classes"]


def predict_text(text: str) -> dict:
    """Текст поста -> {label: тема, score: уверенность}. Если распознавать нечего — unknown."""
    vocab = load_vocab()
    model, seq_len, classes = load_text_model()

    tokens = clean_text(text).split()
    if not tokens:
        return {"label": "unknown", "score": None}

    # текст -> индексы (неизвестные слова -> UNK), обрезка/паддинг до seq_len
    ids = [vocab.get(w, UNK) for w in tokens[:seq_len]]
    ids += [PAD] * (seq_len - len(ids))
    tensor = torch.tensor([ids], dtype=torch.long, device=DEVICE)

    with torch.no_grad():
        probs = torch.softmax(model(tensor), dim=1)[0]
        conf, idx = torch.max(probs, dim=0)

    return {"label": classes[idx.item()], "score": round(conf.item(), 4)}
