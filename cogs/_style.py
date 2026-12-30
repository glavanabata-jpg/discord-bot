"""Общее оформление и чтение настроек."""
import json
from pathlib import Path

import discord

BASE_DIR = Path(__file__).parent.parent


def load(name):
    return json.loads((BASE_DIR / name).read_text(encoding="utf-8-sig"))


def panel(title, text, image):
    """Карточка с картинкой. Возвращает embed и файл, отправлять нужно вместе."""
    color = discord.Color.from_str(load("config.json")["color"])
    embed = discord.Embed(title=title, description=text, color=color)
    embed.set_image(url=f"attachment://{image}")
    return embed, discord.File(BASE_DIR / "assets" / image, filename=image)
