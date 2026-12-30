"""Рисование карточки профиля. Координаты подогнаны под assets/profile_bg.png."""
from functools import lru_cache
from io import BytesIO

from PIL import Image, ImageDraw, ImageFont

from cogs._style import BASE_DIR

WHITE, GREY, RED = (245, 245, 245), (170, 170, 175), (185, 30, 40)


@lru_cache
def background():
    """Фон читается с диска один раз."""
    return Image.open(BASE_DIR / "assets" / "profile_bg.png").convert("RGB")


@lru_cache
def font(size):
    return ImageFont.truetype(str(BASE_DIR / "assets" / "fonts" / "regular.otf"), size)


def clean(draw, text, f):
    """Убирает символы, которых нет в шрифте (эмодзи и т.п.), чтобы не было квадратиков."""
    missing = bytes(f.getmask("\U000fffff"))
    good = "".join(c for c in text if c.isspace() or bytes(f.getmask(c)) != missing)
    return " ".join(good.split()).strip("|•- ")


def write(draw, xy, text, width, size=26, anchor="mm", color=WHITE):
    f = font(size)
    text = clean(draw, str(text), f) or "—"
    if draw.textlength(text, font=f) > width:
        while text and draw.textlength(text + "…", font=f) > width:
            text = text[:-1]
        text += "…"
    draw.text(xy, text, font=f, fill=color, anchor=anchor)


def draw_profile(data: dict, avatar: bytes) -> BytesIO:
    card = background().copy()
    d = ImageDraw.Draw(card)

    face = Image.open(BytesIO(avatar)).convert("RGB").resize((212, 212), Image.LANCZOS)
    mask = Image.new("L", (848, 848), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, 847, 847), fill=255)
    card.paste(face, (155, 155), mask.resize((212, 212), Image.LANCZOS))

    write(d, (260, 438), data["name"], 380, 28)
    write(d, (250, 615), data["mute"], 90, 30)
    write(d, (250, 712), data["gold"], 90, 30)
    write(d, (611, 253), data["privilege"], 195, 22)

    level, have, need = data["level"]
    write(d, (866, 253), f"{level} ур. · {have}/{need} XP", 210, 21)
    if have:
        d.rounded_rectangle((771, 384, 771 + max(14, int(195 * have / need)), 398), 6, fill=RED)

    write(d, (1190, 112), data["joined"], 260)
    write(d, (1190, 325), data["clan"], 260)
    write(d, (585, 562), data["online"], 130, 28)
    write(d, (905, 562), data["rep"], 130, 26)
    write(d, (550, 746), data["messages"], 110, 30)
    write(d, (892, 746), data["top"], 110, 30)

    for y, (done, text) in zip((518, 561, 604, 647, 690, 732), data["tasks"]):
        if done:
            d.line([(1190, y), (1196, y + 7), (1207, y - 8)], fill=RED, width=4)
        write(d, (1224, y), text, 235, 18, "lm", GREY if done else WHITE)

    out = BytesIO()
    card.save(out, "JPEG", quality=90)  # в 6 раз легче PNG
    out.seek(0)
    return out
