import random

import discord
from discord import app_commands
from discord.ext import commands

from cogs import _db
from cogs._style import busy, coin, load, load_emojis, panel


def find(product_id):
    return next((p for p in load("products.json") if p["id"] == product_id), None)


def title(guild, product: dict):
    """Название товара. У роли без name берётся имя роли с сервера."""
    if product.get("name"):
        return product["name"]
    role = guild.get_role(product["role_id"]) if guild else None
    return role.name if role else "Роль не найдена"


def prices(product: dict):
    """Варианты оплаты: (цена, валюта)."""
    result = [(product["price"], product["currency"])]
    if "alt_price" in product:
        result.append((product["alt_price"], product["alt_currency"]))
    return result


def price_text(product: dict, icons: bool = True):
    return " или ".join(f"{coin(c) + ' ' if icons else ''}**{n}** {c}" if icons else f"{n} {c}"
                        for n, c in prices(product))


def open_case(product: dict):
    """Случайный приз: сначала ступень по шансу, потом сумма внутри неё."""
    rng = random.SystemRandom()
    rewards = product["rewards"]
    tier = rng.choices(rewards, weights=[r["chance"] for r in rewards])[0]
    return rng.randint(tier["min"], tier["max"]), tier["currency"]


def left(guild_id: int, product: dict):
    """Остаток лимитированного лота. None, если лимита нет."""
    if "stock" not in product:
        return None
    return max(0, product["stock"] - _db.sold(guild_id, product["id"]))


async def create_room(member: discord.Member, category_id: int, name: str = ""):
    guild = member.guild
    category = guild.get_channel(category_id)
    # берём права категории, но заходить по умолчанию никто кроме владельца не может
    overwrites = dict(category.overwrites)
    overwrites.setdefault(guild.default_role, discord.PermissionOverwrite())
    for target, permissions in overwrites.items():
        if isinstance(target, discord.Role) or target == guild.default_role:
            permissions.update(connect=False)
    for target in (member, guild.me):
        overwrites[target] = discord.PermissionOverwrite(view_channel=True, connect=True,
                                                         manage_channels=True, move_members=True)
    channel = await guild.create_voice_channel(
        (name.strip() or f"Комната {member.display_name}")[:100], category=category,
        overwrites=overwrites, reason="Покупка в магазине")
    _db.set_room(guild.id, member.id, channel.id)
    return channel


def check(member: discord.Member, product: dict):
    """Почему товар нельзя выдать. None, если можно."""
    guild = member.guild
    if product["type"] == "role":
        role = guild.get_role(product["role_id"])
        if role is None or not role.is_assignable():
            return "Роль для товара не настроена или бот не может её выдать."
        if role in member.roles:
            return "Эта роль уже есть."
    elif product["type"] == "channel":
        if not isinstance(guild.get_channel(product["category_id"]), discord.CategoryChannel):
            return "Категория для личных каналов не найдена, сообщите администратору."
        if guild.get_channel(_db.room(guild.id, member.id)):
            return "Личный канал уже есть."
    elif product["type"] != "case":
        return "Неизвестный тип товара, проверьте products.json."
    if left(guild.id, product) == 0:
        return "Этот лот уже закончился."
    return None


async def deliver(member: discord.Member, product: dict, reason: str, room_name: str = ""):
    if product["type"] == "role":
        role = member.guild.get_role(product["role_id"])
        await member.add_roles(role, reason=reason)
        return f"Роль {role.mention} выдана."
    if product["type"] == "case":
        amount, currency = open_case(product)
        _db.add(member.guild.id, member.id, currency, amount)
        return f"Из кейса выпало: {coin(currency)} **{amount}** {currency}"
    channel = await create_room(member, product["category_id"], room_name)
    return f"Личный канал создан: {channel.mention}"


async def buy(interaction: discord.Interaction, product_id: str, price: int, currency: str, room_name: str = ""):
    product = find(product_id)
    if product is None or (price, currency) not in prices(product):
        return "Товар изменился, откройте магазин заново."
    guild, member = interaction.guild, interaction.user
    problem = check(member, product)
    if problem:
        return problem
    if not _db.spend(guild.id, member.id, currency, price):
        return f"Не хватает монет: нужно {coin(currency)} {price} {currency}."
    # лот занимаем до выдачи, чтобы его не купили сверх лимита
    sale = _db.add_sale(guild.id, member.id, product_id)
    try:
        return "Куплено! " + await deliver(member, product, "Покупка в магазине", room_name)
    except discord.HTTPException:
        _db.cancel_sale(sale)
        _db.add(guild.id, member.id, currency, price)
        return "Не получилось выдать товар, монеты возвращены."


async def purchase(interaction: discord.Interaction, confirm, price: int, currency: str, room_name: str = ""):
    key = (interaction.guild_id, interaction.user.id)
    if confirm.used or key in busy:
        await interaction.response.send_message("Покупка уже обрабатывается.", ephemeral=True)
        return
    confirm.used = True
    busy.add(key)
    try:
        await interaction.response.defer()
        text = await buy(interaction, confirm.product_id, price, currency, room_name)
        await interaction.edit_original_response(content=text, view=None)
    finally:
        busy.discard(key)


class RoomName(discord.ui.Modal, title="Личный канал"):
    name = discord.ui.TextInput(label="Как назвать канал?", min_length=1, max_length=50)

    def __init__(self, confirm, price: int, currency: str):
        super().__init__(timeout=300)
        self.confirm, self.price, self.currency = confirm, price, currency

    async def on_submit(self, interaction: discord.Interaction):
        await purchase(interaction, self.confirm, self.price, self.currency, self.name.value)


class PayButton(discord.ui.Button):
    def __init__(self, price: int, currency: str):
        super().__init__(label=f"Купить за {price} {currency}", style=discord.ButtonStyle.secondary,
                         emoji=discord.PartialEmoji.from_str(coin(currency)))
        self.price, self.currency = price, currency

    async def callback(self, interaction: discord.Interaction):
        product = find(self.view.product_id)
        if product is None or product["type"] != "channel":
            await purchase(interaction, self.view, self.price, self.currency)
            return
        # сначала проверяем, что покупка возможна, и только потом спрашиваем название
        problem = check(interaction.user, product)
        have = _db.balance(interaction.guild_id, interaction.user.id, self.currency)
        if not problem and have < self.price:
            problem = f"Не хватает монет: нужно {coin(self.currency)} {self.price} {self.currency}."
        if problem:
            await interaction.response.send_message(problem, ephemeral=True)
        else:
            await interaction.response.send_modal(RoomName(self.view, self.price, self.currency))


class Confirm(discord.ui.View):
    def __init__(self, product):
        super().__init__(timeout=60)
        self.product_id = product["id"]
        self.used = False
        for price, currency in prices(product):
            self.add_item(PayButton(price, currency))


def role_products(guild):
    """Роли из products.json, которые есть на сервере."""
    return [p for p in load("products.json")
            if p["type"] == "role" and guild.get_role(p["role_id"]) is not None]


def other_products():
    return [p for p in load("products.json") if p["type"] != "role"][:9]


async def ask(interaction: discord.Interaction, product: dict, edit: bool = False):
    """Окошко подтверждения с кнопками оплаты."""
    text = f"Купить «{title(interaction.guild, product)}»?"
    if edit:
        await interaction.response.edit_message(content=text, view=Confirm(product))
    else:
        await interaction.response.send_message(text, view=Confirm(product), ephemeral=True)


class RoleSelect(discord.ui.Select):
    def __init__(self, guild, roles):
        options = [discord.SelectOption(label=title(guild, p)[:100], value=p["id"],
                                        emoji=discord.PartialEmoji.from_str(coin(p["currency"])),
                                        description=price_text(p, icons=False)[:100])
                   for p in roles]
        super().__init__(placeholder="Выберите роль", options=options)

    async def callback(self, interaction: discord.Interaction):
        product = find(self.values[0])
        if product is None:
            await interaction.response.send_message("Такой роли в магазине больше нет.", ephemeral=True)
            return
        await ask(interaction, product, edit=True)


async def show_roles(interaction: discord.Interaction):
    guild = interaction.guild
    roles = role_products(guild)[:25]  # лимит списка в Discord
    if not roles:
        await interaction.response.send_message("Ролей в продаже пока нет.", ephemeral=True)
        return
    lines = [f"{guild.get_role(p['role_id']).mention} — {price_text(p)}" for p in roles]
    view = discord.ui.View(timeout=120)
    view.add_item(RoleSelect(guild, roles))
    await interaction.response.send_message("### Роли\n" + "\n".join(lines), view=view, ephemeral=True)


class ProductSelect(discord.ui.Select):
    def __init__(self, guild=None):
        options = [discord.SelectOption(label="Роли", value="roles", emoji="🎭",
                                        description="Все роли и цены")]
        options += [discord.SelectOption(label=title(guild, p)[:100], value=p["id"],
                                         emoji=discord.PartialEmoji.from_str(coin(p["currency"])),
                                         description=price_text(p, icons=False)[:100])
                    for p in other_products()]
        super().__init__(custom_id="shop:select", placeholder="Выберите товар", options=options)

    async def callback(self, interaction: discord.Interaction):
        if self.values[0] == "roles":
            await show_roles(interaction)
            return
        product = find(self.values[0])
        if product is None:
            await interaction.response.send_message("Такого товара больше нет.", ephemeral=True)
            return
        await ask(interaction, product)


def shop_card(guild=None):
    """Витрина. Возвращает view и файл с баннером."""
    parts = ["## Магазин сервера\nВыберите товар в списке внизу.", None,
             "### Роли\nВыберите «Роли» в списке, чтобы увидеть все роли и цены."]
    for p in other_products():
        line = f"### {title(guild, p)}\n{p['description']}\n{price_text(p)}"
        remaining = left(guild.id if guild else 0, p)
        if remaining is not None:
            line += f"\nОсталось **{remaining}** из {p['stock']}"
        parts.append(line)
    parts += [None, "-# Баланс: /баланс  •  Задания: /задания",
              discord.ui.ActionRow(ProductSelect(guild))]
    return panel("banner.jpg", *parts)


class Shop(commands.Cog):
    @app_commands.command(name="магазин", description="Магазин")
    @app_commands.guild_only()
    async def shop(self, interaction: discord.Interaction):
        view, file = shop_card(interaction.guild)
        await interaction.response.send_message(view=view, file=file)


async def setup(bot: commands.Bot):
    await load_emojis(bot)
    bot.add_view(shop_card()[0])  # список работает и после перезапуска
    await bot.add_cog(Shop())
