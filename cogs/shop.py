import discord
from discord import app_commands
from discord.ext import commands

from cogs import _db
from cogs._style import busy, coin, load, load_emojis, panel


def find(product_id):
    return next((p for p in load("products.json") if p["id"] == product_id), None)


def left(guild_id: int, product: dict):
    """Остаток лимитированного лота. None, если лимита нет."""
    if "stock" not in product:
        return None
    return max(0, product["stock"] - _db.sold(guild_id, product["id"]))


async def create_room(member: discord.Member):
    guild = member.guild
    overwrites = {
        guild.default_role: discord.PermissionOverwrite(connect=False),
        member: discord.PermissionOverwrite(view_channel=True, connect=True,
                                            manage_channels=True, move_members=True),
        guild.me: discord.PermissionOverwrite(view_channel=True, connect=True,
                                              manage_channels=True, move_members=True),
    }
    category = guild.get_channel(load("config.json")["rooms_category_id"])
    channel = await guild.create_voice_channel(
        f"Комната {member.display_name}"[:100], category=category,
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
        if guild.get_channel(_db.room(guild.id, member.id)):
            return "Личный канал уже есть."
    else:
        return "Неизвестный тип товара, проверьте products.json."
    if left(guild.id, product) == 0:
        return "Этот лот уже закончился."
    return None


async def deliver(member: discord.Member, product: dict, reason: str):
    if product["type"] == "role":
        role = member.guild.get_role(product["role_id"])
        await member.add_roles(role, reason=reason)
        return f"Роль {role.mention} выдана."
    channel = await create_room(member)
    return f"Личный канал создан: {channel.mention}"


async def buy(interaction: discord.Interaction, product_id: str, shown_price: int):
    product = find(product_id)
    if product is None or product["price"] != shown_price:
        return "Товар изменился, откройте магазин заново."
    guild, member = interaction.guild, interaction.user
    problem = check(member, product)
    if problem:
        return problem
    price, currency = product["price"], product["currency"]
    if not _db.spend(guild.id, member.id, currency, price):
        return f"Не хватает монет: нужно {coin(currency)} {price} {currency}."
    # лот занимаем до выдачи, чтобы его не купили сверх лимита
    sale = _db.add_sale(guild.id, member.id, product_id)
    try:
        return "Куплено! " + await deliver(member, product, "Покупка в магазине")
    except discord.HTTPException:
        _db.cancel_sale(sale)
        _db.add(guild.id, member.id, currency, price)
        return "Не получилось выдать товар, монеты возвращены."


class Confirm(discord.ui.View):
    def __init__(self, product):
        super().__init__(timeout=60)
        self.product_id, self.price = product["id"], product["price"]
        self.used = False

    @discord.ui.button(label="Купить", style=discord.ButtonStyle.danger)
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        key = (interaction.guild_id, interaction.user.id)
        if self.used or key in busy:
            await interaction.response.send_message("Покупка уже обрабатывается.", ephemeral=True)
            return
        self.used = True
        busy.add(key)
        try:
            await interaction.response.defer()
            text = await buy(interaction, self.product_id, self.price)
            await interaction.edit_original_response(content=text, view=None)
        finally:
            busy.discard(key)


class ProductSelect(discord.ui.Select):
    def __init__(self):
        options = [discord.SelectOption(label=p["name"][:100], value=p["id"],
                                        emoji=discord.PartialEmoji.from_str(coin(p["currency"])),
                                        description=f"{p['price']} {p['currency']}")
                   for p in load("products.json")[:10]]
        super().__init__(custom_id="shop:select", placeholder="Выберите товар", options=options)

    async def callback(self, interaction: discord.Interaction):
        product = find(self.values[0])
        if product is None:
            await interaction.response.send_message("Такого товара больше нет.", ephemeral=True)
            return
        await interaction.response.send_message(
            f"Купить «{product['name']}» за {coin(product['currency'])} {product['price']}?",
            view=Confirm(product), ephemeral=True)


def shop_card(guild_id: int = 0):
    """Витрина. Возвращает view и файл с баннером."""
    parts = ["## Магазин сервера\nВыберите товар в списке внизу.", None]
    for p in load("products.json")[:10]:  # ограничение Discord на размер карточки
        line = f"### {p['name']}\n{p['description']}\n{coin(p['currency'])} **{p['price']}** {p['currency']}"
        remaining = left(guild_id, p)
        if remaining is not None:
            line += f"  •  осталось **{remaining}** из {p['stock']}"
        parts.append(line)
    parts += [None, "-# Баланс: /balance  •  Задания: /tasks",
              discord.ui.ActionRow(ProductSelect())]
    return panel("banner.jpg", *parts)


class Shop(commands.Cog):
    @app_commands.command(name="shop", description="Магазин")
    @app_commands.guild_only()
    async def shop(self, interaction: discord.Interaction):
        view, file = shop_card(interaction.guild_id)
        await interaction.response.send_message(view=view, file=file)


async def setup(bot: commands.Bot):
    await load_emojis(bot)
    bot.add_view(shop_card()[0])  # список работает и после перезапуска
    await bot.add_cog(Shop())
