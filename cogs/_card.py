"""Рисование карточки профиля (макет 2400x1320)."""
from functools import lru_cache
from io import BytesIO

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

from cogs._style import BASE_DIR

W, H = 2400, 1320
WHITE, GREY = (242, 242, 244), (155, 153, 160)
RED, GREEN = (240, 82, 92), (62, 201, 120)
PANEL, ROW, LINE, TRACK = (22, 21, 25), (32, 32, 37), (52, 52, 58), (42, 43, 48)


@lru_cache
def font(size, bold=False):
    name = "bold.otf" if bold else "regular.otf"
    return ImageFont.truetype(str(BASE_DIR / "assets" / "fonts" / name), size)


@lru_cache
def asset(name, width):
    image = Image.open(BASE_DIR / "assets" / name).convert("RGBA")
    return image.resize((width, round(image.height * width / image.width)), Image.LANCZOS)


@lru_cache
def background():
    small = Image.new("RGB", (240, 132), (12, 11, 14))
    d = ImageDraw.Draw(small)
    d.ellipse((-70, 70, 60, 200), fill=(82, 17, 27))
    d.ellipse((185, -70, 310, 55), fill=(72, 18, 28))
    return small.filter(ImageFilter.GaussianBlur(28)).resize((W, H), Image.BICUBIC)


def clean(text, f):
    """Убирает символы, которых нет в шрифте, чтобы не было квадратиков."""
    missing = bytes(f.getmask("\U000fffff"))
    good = "".join(c for c in text if c.isspace() or bytes(f.getmask(c)) != missing)
    return " ".join(good.split()).strip("|•- ")


def write(d, xy, text, width, size, color=WHITE, anchor="mm", bold=False):
    """Одна строка: если не помещается, шрифт уменьшается, а не переносится."""
    f = font(size, bold)
    text = clean(str(text), f) or "—"
    while size > 22 and d.textlength(text, font=f) > width:
        size -= 2
        f = font(size, bold)
    if d.textlength(text, font=f) > width:
        while text and d.textlength(text + "…", font=f) > width:
            text = text[:-1]
        text += "…"
    d.text(xy, text, font=f, fill=color, anchor=anchor)


def box(d, xy, radius=48, fill=PANEL, outline=None):
    d.rounded_rectangle(xy, radius, fill=fill, outline=outline, width=2)


def bar(d, x1, x2, y, part, color):
    box(d, (x1, y, x2, y + 20), 10, TRACK)
    if part > 0:
        box(d, (x1, y, x1 + max(20, int((x2 - x1) * min(1, part))), y + 20), 10, color)


def check_circle(d, x, y, r, color, width):
    d.ellipse((x - r, y - r, x + r, y + r), outline=color, width=width)
    d.line([(x - r * .45, y + r * .02), (x - r * .12, y + r * .34), (x + r * .48, y - r * .32)],
           fill=color, width=width + 2, joint="curve")


def icon(d, kind, x, y):
    if kind == "top":
        d.polygon([(x - 13, y - 22), (x + 13, y - 22), (x + 11, y - 2), (x, y + 7), (x - 11, y - 2)],
                  outline=RED, width=5)
        d.arc((x - 25, y - 20, x - 5, y + 1), 80, 275, fill=RED, width=5)
        d.arc((x + 5, y - 20, x + 25, y + 1), 265, 100, fill=RED, width=5)
        d.line((x, y + 7, x, y + 19), fill=RED, width=5)
        d.line((x - 13, y + 21, x + 13, y + 21), fill=RED, width=5)
    elif kind == "messages":
        d.line([(x - 22, y + 23), (x - 22, y - 20), (x + 23, y - 20), (x + 23, y + 10), (x - 7, y + 10),
                (x - 22, y + 23)], fill=RED, width=5, joint="curve")
    elif kind == "online":
        d.ellipse((x - 24, y - 24, x + 24, y + 24), outline=RED, width=5)
        d.line([(x, y - 13), (x, y + 1), (x + 11, y + 8)], fill=RED, width=5, joint="curve")
    else:
        points = [(0, -25), (7, -8), (25, -7), (11, 5), (16, 23), (0, 13), (-16, 23), (-11, 5), (-25, -7), (-7, -8)]
        d.polygon([(x + a, y + b) for a, b in points], outline=RED, width=5)


def circle_mask(size):
    mask = Image.new("L", (size * 3, size * 3), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size * 3 - 1, size * 3 - 1), fill=255)
    return mask.resize((size, size), Image.LANCZOS)


def center_panel(card, face, data):
    x1, y1, x2, y2 = 753, 65, 1647, 1255
    size = (x2 - x1, y2 - y1)
    # размытая аватарка на фоне
    back = ImageOps.fit(face, size).filter(ImageFilter.GaussianBlur(70))
    back = ImageEnhance.Brightness(back).enhance(0.35)
    back = Image.blend(back, Image.new("RGB", size, PANEL), 0.35)
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, size[0] - 1, size[1] - 1), 56, fill=255)
    card.paste(back, (x1, y1), mask)

    glow = Image.new("L", (640, 640), 0)
    ImageDraw.Draw(glow).ellipse((90, 90, 550, 550), fill=170)
    card.paste(RED, (880, 232), glow.filter(ImageFilter.GaussianBlur(40)))

    d = ImageDraw.Draw(card)
    d.rounded_rectangle((x1, y1, x2, y2), 56, outline=(62, 56, 62), width=2)
    d.ellipse((972, 324, 1428, 780), fill=(20, 17, 20), outline=RED, width=8)
    card.paste(ImageOps.fit(face, (410, 410)), (995, 347), circle_mask(410))

    logo = asset("logo.png", 204)
    card.paste(logo, (1098, 124), logo)
    write(d, (1200, 884), data["name"], 800, 82, bold=True)
    write(d, (1200, 968), f"{data['clan']} · с {data['joined']}", 800, 30, GREY)

    level, have, need = data["level"]
    write(d, (845, 1126), f"Уровень {level}", 420, 34, anchor="lm", bold=True)
    write(d, (1555, 1126), f"{have} / {need} XP", 320, 32, GREY, "rm")
    bar(d, 835, 1565, 1170, have / need, RED)


def stat_panels(d, data):
    cells = [((65, 65, 367, 643), "top", data["top"], "Топ"),
             ((401, 65, 703, 643), "messages", data["messages"], "Сообщений"),
             ((65, 677, 367, 1255), "online", data["online"], "Онлайн"),
             ((401, 677, 703, 1255), "rep", data["rep"], f"Репутация ({data['votes']})")]
    for xy, kind, value, label in cells:
        box(d, xy)
        cx, top = (xy[0] + xy[2]) // 2, xy[1]
        icon(d, kind, cx, top + 192)
        write(d, (cx, top + 308), value, 260, 90, bold=True)
        write(d, (cx, top + 403), label, 260, 28, GREY)


def wallet(card, d, data):
    box(d, (1697, 65, 2335, 347))
    for y, name, label, value in ((134, "emoji_mutecoin.png", "Mute-coin", data["mute"]),
                                  (214, "emoji_goldcoin.png", "Gold coin", data["gold"])):
        coin = asset(name, 60)
        card.paste(coin, (1744, y - 30), coin)
        write(d, (1828, y), label, 260, 32, GREY, "lm")
        write(d, (2285, y), value, 260, 42, anchor="rm", bold=True)
    write(d, (1744, 288), "Привилегия", 220, 32, GREY, "lm")
    write(d, (2290, 288), data["privilege"], 300, 32, anchor="rm", bold=True)


def task_panel(d, data):
    box(d, (1697, 381, 2335, 1255))
    write(d, (1744, 459), "Задания", 540, 40, anchor="lm", bold=True)
    tasks = data["tasks"]
    done = sum(value >= goal for _, value, goal in tasks)

    if tasks and done == len(tasks):
        # всё выполнено: одна большая плашка вместо списка и нижней полосы
        box(d, (1731, 505, 2301, 1221), 40, ROW, (48, 110, 76))
        check_circle(d, 2016, 705, 105, GREEN, 14)
        write(d, (2016, 884), "Все задачи на сегодня", 520, 36, bold=True)
        write(d, (2016, 932), "выполнены", 520, 36, bold=True)
        write(d, (2016, 1000), f"Приходите через {data['reset']}", 520, 30, GREY)
        write(d, (1783, 1116), "Все задания", 260, 28, GREY, "lm")
        write(d, (2249, 1116), f"{done} из {len(tasks)}", 200, 28, GREEN, "rm")
        bar(d, 1783, 2249, 1158, 1, GREEN)
        return

    write(d, (1744, 510), f"Обновятся через {data['reset']}", 540, 26, GREY, "lm")
    for i, (name, value, goal) in enumerate(tasks[:5]):
        y = 555 + i * 100
        finished = value >= goal
        box(d, (1745, y, 2287, y + 82), 22, ROW, LINE)
        d.rounded_rectangle((1771, y + 24, 1805, y + 58), 10, outline=GREEN if finished else GREY, width=3,
                            fill=GREEN if finished else None)
        if finished:
            d.line([(1778, y + 41), (1785, y + 49), (1798, y + 33)], fill=ROW, width=5, joint="curve")
        write(d, (1826, y + 41), name, 320, 28, GREY if finished else WHITE, "lm")
        count = f"{value} / {goal}"
        width = int(d.textlength(count, font=font(25, True))) + 32
        box(d, (2265 - width, y + 17, 2265, y + 65), 16, PANEL)
        write(d, (2265 - width // 2, y + 41), count, width, 25, bold=True)
    write(d, (1744, 1123), "Все задания", 260, 26, GREY, "lm")
    write(d, (2287, 1123), f"{done} из {len(tasks)}", 200, 26, GREY, "rm")
    bar(d, 1744, 2220, 1174, done / len(tasks) if tasks else 0, GREEN)
    check_circle(d, 2264, 1184, 21, (90, 90, 96), 5)


def draw_profile(data: dict, avatar: bytes) -> BytesIO:
    card = background().copy()
    face = Image.open(BytesIO(avatar)).convert("RGB")
    center_panel(card, face, data)
    d = ImageDraw.Draw(card)
    stat_panels(d, data)
    wallet(card, d, data)
    task_panel(d, data)

    out = BytesIO()
    card.resize((1600, 880), Image.LANCZOS).save(out, "JPEG", quality=92)
    out.seek(0)
    return out
