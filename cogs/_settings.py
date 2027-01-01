"""Настройки, изменённые из панели. Хранятся в data/bot.db и переживают обновления бота.

Этот же слой в будущем сможет использовать сайт: list_settings() читает, save() записывает.
"""
import json

import discord

from cogs._db import db

db.execute("CREATE TABLE IF NOT EXISTS settings(file TEXT, path TEXT, value TEXT, PRIMARY KEY(file, path))")

DEFAULT_PREFIX = "!"
SECTIONS = {
    "products.json": "Магазин и кейс",
    "tasks.json": "Задания",
    "config.json": "Монеты за активность",
    "notify.json": "Оповещения",
    "levels.json": "Роли за уровни",
    "privileges.json": "Привилегии",
    "achievements.json": "Ачивки",
    "top.json": "Топ",
}
WORDS = {"price": "цена", "alt_price": "вторая цена", "description": "описание", "stock": "количество",
         "category_id": "ID категории", "role_id": "ID роли", "min": "от", "max": "до", "chance": "шанс",
         "goal": "цель", "reward": "награда", "name": "название", "channel_id": "ID канала",
         "welcome_title": "подпись приветствия", "auto_role_id": "ID роли новичка",
         "message_reward": "за сообщение", "message_cooldown_seconds": "пауза между сообщениями, с",
         "voice_reward": "за войс", "voice_minutes_per_reward": "минут войса на награду",
         "members": "участников в топе", "clans": "кланов в топе"}
EDITABLE = set(WORDS)
POSITIVE = {"price", "alt_price", "stock", "min", "max", "chance", "goal", "voice_minutes_per_reward",
            "members", "clans"}
LIMITS = {"members": 20, "clans": 10}


def get(file, path):
    row = db.execute("SELECT value FROM settings WHERE file=? AND path=?", (file, path)).fetchone()
    return json.loads(row[0]) if row else None


def put(file, path, value):
    with db:
        db.execute("INSERT OR REPLACE INTO settings VALUES(?,?,?)", (file, path, json.dumps(value, ensure_ascii=False)))


def reset(file, path):
    with db:
        db.execute("DELETE FROM settings WHERE file=? AND path=?", (file, path))


def prefix():
    return get("bot", "prefix") or DEFAULT_PREFIX


def walk(data, path=(), label=()):
    """Все изменяемые значения: (путь, подпись, контейнер, ключ)."""
    if isinstance(data, dict):
        items = [(k, v, k, None) for k, v in data.items()]
    else:
        items = []
        for i, v in enumerate(data):
            # ключ по смыслу, а не по номеру: порядок в файле может измениться
            key = next((str(v[k]) for k in ("id", "key", "type", "label", "role_id") if k in v), str(i))
            if "chance" in v:
                key = f"{v['currency']} {v['chance']}"
                title = f"{v['currency']} {v['min']}-{v['max']}"
            else:
                title = v.get("name") or v.get("label") or f"{i + 1}"
            items.append((i, v, key, str(title)))
    for real, value, key, title in items:
        here = path + (str(key),)
        if isinstance(value, (dict, list)):
            if real == "tasks":  # старый список в config.json больше не используется
                continue
            yield from walk(value, here, label + ((title,) if title else ()))
        elif real in EDITABLE or (isinstance(real, str) and real.isdigit()):
            word = WORDS.get(real, f"уровень {real}: ID роли")
            yield "/".join(here), ": ".join(label + (word,)), data, real


def apply(file, data):
    saved = dict(db.execute("SELECT path, value FROM settings WHERE file=?", (file,)).fetchall())
    if saved:
        for path, _, box, key in list(walk(data)):
            if path in saved:
                box[key] = json.loads(saved[path])
    return data


def list_settings(file):
    """(путь, подпись, текущее значение)."""
    from cogs._style import BASE_DIR

    # пути строятся по исходному файлу, чтобы изменение ID или названия не меняло адрес настройки
    data = json.loads((BASE_DIR / file).read_text(encoding="utf-8-sig"))
    result = []
    for path, label, box, key in walk(data):
        saved = get(file, path)
        result.append((path, label, box[key] if saved is None else saved))
    return result


def save(file, path, text):
    """Проверить и сохранить. Пустая строка возвращает значение из файла. Ошибка: ValueError."""
    current = next((value for p, _, value in list_settings(file) if p == path), None)
    if current is None:
        raise ValueError("Такой настройки больше нет.")
    text = text.strip()
    if not text:
        reset(file, path)
        return
    field = path.split("/")[-1]
    if isinstance(current, int):
        if not text.isdigit():
            raise ValueError("Нужно целое число без пробелов.")
        value = int(text)
        is_id = field.endswith("_id") or field.isdigit()
        top = 2 ** 63 - 1 if is_id else LIMITS.get(field, 1_000_000_000)
        if not (1 if field in POSITIVE else 0) <= value <= top:
            raise ValueError(f"Число должно быть от {1 if field in POSITIVE else 0} до {top}.")
        if field in ("min", "max"):
            parent = path.rsplit("/", 1)[0]
            values = {p: v for p, _, v in list_settings(file)}
            low = value if field == "min" else values[f"{parent}/min"]
            high = value if field == "max" else values[f"{parent}/max"]
            if low > high:
                raise ValueError("«От» не может быть больше «до».")
    else:
        if len(text) > 80:
            raise ValueError("Не длиннее 80 символов.")
        value = text
    put(file, path, value)
