"""Общее оформление и чтение настроек."""
import json
from pathlib import Path

import discord

BASE_DIR = Path(__file__).parent.parent


def load(name):
    from cogs import _settings  # здесь, чтобы модули не зависели друг от друга по кругу

    data = json.loads((BASE_DIR / name).read_text(encoding="utf-8-sig"))
    return _settings.apply(name, data)


COINS = {"MUTE-COIN": "mutecoin", "GOLD COIN": "goldcoin"}
EMOJI = {}  # смайлики монет, заполняется при запуске
busy = set()  # защита от двойной выдачи при быстрых нажатиях


def coin(currency: str):
    return EMOJI.get(currency, "🪙")


async def load_emojis(bot):
    """Один раз загружает картинки монет как смайлики бота."""
    try:
        existing = {e.name: e for e in await bot.fetch_application_emojis()}
        for currency, name in COINS.items():
            emoji = existing.get(name)
            if emoji is None:
                image = (BASE_DIR / "assets" / f"emoji_{name}.png").read_bytes()
                emoji = await bot.create_application_emoji(name=name, image=image)
            EMOJI[currency] = str(emoji)
    except discord.HTTPException as error:
        print(f"Не удалось загрузить смайлики: {error}")


def panel(image: str, *parts):
    """Карточка без цветной полосы: картинка сверху, под ней блоки.

    Строка становится текстом, None разделителем, кнопка или список рядом снизу.
    Возвращает view и файл, отправлять нужно вместе.
    """
    box = discord.ui.Container()
    box.add_item(discord.ui.MediaGallery(discord.MediaGalleryItem(f"attachment://{image}")))
    for part in parts:
        if part is None:
            box.add_item(discord.ui.Separator())
        elif isinstance(part, str):
            box.add_item(discord.ui.TextDisplay(part))
        else:
            box.add_item(part)
    view = discord.ui.LayoutView(timeout=None)
    view.add_item(box)
    return view, discord.File(BASE_DIR / "assets" / image, filename=image)
