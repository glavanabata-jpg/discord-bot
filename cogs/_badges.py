"""Рисование страницы ачивок в стиле профиля. Значки лежат в assets/badges."""
from functools import lru_cache
from io import BytesIO

from PIL import Image, ImageDraw, ImageEnhance

from cogs._card import GREEN, GREY, PANEL, RED, WHITE, asset, background, bar, box, write
from cogs._style import BASE_DIR


@lru_cache
def badge(key, done):
    image = Image.open(BASE_DIR / "assets" / "badges" / f"{key}.png").convert("RGBA").resize((230, 230), Image.LANCZOS)
    if not done:
        alpha = image.getchannel("A")
        image = ImageEnhance.Brightness(image.convert("L").convert("RGB")).enhance(0.45).convert("RGBA")
        image.putalpha(alpha)
    return image


def draw_page(items, total, count, page, pages) -> BytesIO:
    card = background().copy()
    d = ImageDraw.Draw(card)
    logo = asset("logo.png", 204)
    card.paste(logo, (80, 75), logo)
    write(d, (1200, 118), "Достижения", 800, 70, bold=True)
    write(d, (2335, 92), f"Открыто {total} из {count}", 500, 36, anchor="rm", bold=True)
    write(d, (2335, 146), f"Страница {page} из {pages}", 500, 30, GREY, "rm")
    for i, (item, value, done) in enumerate(items):
        x = 65 + (i % 4) * 576
        y = 215 + (i // 4) * 537
        box(d, (x, y, x + 542, y + 503), fill=PANEL, outline=(48, 110, 76) if done else None)
        image = badge(item["key"], done)
        card.paste(image, (x + 156, y + 28), image)
        write(d, (x + 271, y + 305), item["name"], 490, 42, WHITE if done else (200, 200, 204), bold=True)
        write(d, (x + 271, y + 360), f"{item['text']}: {item['goal']}", 490, 28, GREY)
        bar(d, x + 48, x + 494, y + 405, value / item["goal"], GREEN if done else RED)
        write(d, (x + 271, y + 462), "Получено" if done else f"{value} / {item['goal']}", 440, 28,
              GREEN if done else GREY, bold=done)
    out = BytesIO()
    card.resize((1600, 880), Image.LANCZOS).save(out, "JPEG", quality=92)
    out.seek(0)
    return out
