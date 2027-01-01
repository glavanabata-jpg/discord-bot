"""Общая панель (/настройки), заготовка для сайта и команды с префиксом."""
import discord
from discord import app_commands
from discord.ext import commands

from cogs import _settings

COMMANDS = """**Для всех**
/профиль, /ачивка, /магазин, /топ
/баланс, /задания, /репутация, /пинг, /привет
/клан инфо, /клан пригласить, /клан исключить, /клан выйти

**Для администраторов**
/выдать_монеты, /выдать_опыт, /выдать_товар, /выдать_роль
/клан создать, /клан удалить, /клан лидер
/панель_ролей, /тест_приветствия, /тест_уровня, /сайт

**С префиксом** `{p}`
{p}профиль, {p}ачивки, {p}магазин, {p}топ, {p}баланс, {p}задания, {p}помощь"""


def is_admin(interaction: discord.Interaction):
    return interaction.permissions.administrator


async def deny(interaction: discord.Interaction):
    await interaction.response.send_message("Менять настройки может только администратор.", ephemeral=True)


class Value(discord.ui.Modal, title="Изменить настройку"):
    def __init__(self, file: str, path: str, label: str, current):
        super().__init__()
        self.file, self.path = file, path
        self.field = discord.ui.TextInput(label=label[:45], default=str(current)[:80], required=False,
                                          max_length=80, placeholder="Пусто: вернуть как в файле")
        self.add_item(self.field)

    async def on_submit(self, interaction: discord.Interaction):
        if not is_admin(interaction):
            await deny(interaction)
            return
        try:
            _settings.save(self.file, self.path, self.field.value)
        except ValueError as error:
            await interaction.response.send_message(str(error), ephemeral=True)
            return
        await interaction.response.send_message("Сохранено. Уже отправленные сообщения не меняются.", ephemeral=True)


class Prefix(discord.ui.Modal, title="Префикс команд"):
    field = discord.ui.TextInput(label="Новый префикс (1-5 символов)", min_length=1, max_length=5)

    async def on_submit(self, interaction: discord.Interaction):
        value = self.field.value.strip()
        if not is_admin(interaction):
            await deny(interaction)
        elif not value or " " in value or value.startswith(("/", "@", "<")):
            await interaction.response.send_message("Без пробелов, и не начинайте с / @ <", ephemeral=True)
        else:
            _settings.put("bot", "prefix", value)
            await interaction.response.send_message(f"Префикс теперь `{value}`", ephemeral=True)


class Values(discord.ui.View):
    """Список настроек одного раздела, по 25 на странице."""

    def __init__(self, file: str, page: int = 0):
        super().__init__(timeout=300)
        self.file = file
        self.items = _settings.list_settings(file)
        pages = max(1, (len(self.items) + 24) // 25)
        self.page = page % pages
        shown = self.items[self.page * 25:self.page * 25 + 25]
        select = discord.ui.Select(
            placeholder=f"Что изменить? Страница {self.page + 1} из {pages}",
            options=[discord.SelectOption(label=label[:100], value=path[:100], description=str(value)[:100])
                     for path, label, value in shown])
        select.callback = self.choose
        self.select = select
        self.add_item(select)
        if pages > 1:
            for text, step in (("◀", -1), ("▶", 1)):
                button = discord.ui.Button(label=text)
                button.callback = self.turn(step)
                self.add_item(button)

    def turn(self, step: int):
        async def callback(interaction: discord.Interaction):
            await interaction.response.edit_message(view=Values(self.file, self.page + step))
        return callback

    async def choose(self, interaction: discord.Interaction):
        if not is_admin(interaction):
            await deny(interaction)
            return
        for path, label, value in self.items:
            if path[:100] == self.select.values[0]:
                await interaction.response.send_modal(Value(self.file, path, label, value))
                return


class Sections(discord.ui.Select):
    def __init__(self):
        super().__init__(custom_id="panel:section", placeholder="Настройки (для администраторов)",
                         options=[discord.SelectOption(label=name, value=file)
                                  for file, name in _settings.SECTIONS.items()])

    async def callback(self, interaction: discord.Interaction):
        if not is_admin(interaction):
            await deny(interaction)
            return
        file = self.values[0]
        await interaction.response.send_message(f"**{_settings.SECTIONS[file]}**", view=Values(file), ephemeral=True)


class Panel(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(Sections())

    @discord.ui.button(label="Команды", emoji="📋", custom_id="panel:commands")
    async def show_commands(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message(COMMANDS.format(p=_settings.prefix()), ephemeral=True)

    @discord.ui.button(label="Префикс", emoji="⌨️", custom_id="panel:prefix")
    async def change_prefix(self, interaction: discord.Interaction, button: discord.ui.Button):
        if is_admin(interaction):
            await interaction.response.send_modal(Prefix())
        else:
            await deny(interaction)


class PanelCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="настройки", description="Панель бота")
    @app_commands.guild_only()
    async def panel(self, interaction: discord.Interaction):
        await interaction.response.send_message(
            f"## ⚙️ Панель бота\nПрефикс: `{_settings.prefix()}`\nКоманды и настройки ниже.",
            view=Panel(), ephemeral=True)

    @app_commands.command(name="сайт", description="Привязка сайта управления (заготовка)")
    @app_commands.rename(address="адрес")
    @app_commands.guild_only()
    @app_commands.default_permissions(administrator=True)
    async def site(self, interaction: discord.Interaction, address: str = None):
        if not is_admin(interaction):
            await deny(interaction)
            return
        if address:
            if not address.startswith("https://") or len(address) > 200:
                await interaction.response.send_message("Нужен адрес, начинающийся с https://", ephemeral=True)
                return
            _settings.put("bot", "site", address)
        saved = _settings.get("bot", "site")
        await interaction.response.send_message(
            f"Адрес сайта: {saved or 'не задан'}\nСайт пока не подключён: это заготовка на будущее, "
            "никакие данные никуда не отправляются.", ephemeral=True)

    # Команды с префиксом
    @commands.command(name="помощь")
    async def help_text(self, ctx: commands.Context):
        await ctx.send(COMMANDS.format(p=_settings.prefix()))

    @commands.command(name="профиль")
    @commands.guild_only()
    @commands.cooldown(1, 5, commands.BucketType.user)
    async def profile(self, ctx: commands.Context):
        from cogs.profile import render
        await ctx.send(file=await render(ctx.author))

    @commands.command(name="ачивки", aliases=["ачивка"])
    @commands.guild_only()
    @commands.cooldown(1, 5, commands.BucketType.user)
    async def achievements(self, ctx: commands.Context):
        from cogs.achievements import Pages
        pages = Pages(ctx.author)
        await ctx.send(file=await pages.file(), view=pages)

    @commands.command(name="магазин")
    @commands.guild_only()
    async def shop(self, ctx: commands.Context):
        from cogs.shop import shop_card
        view, file = shop_card(ctx.guild)
        await ctx.send(view=view, file=file)

    @commands.command(name="топ")
    @commands.guild_only()
    async def top(self, ctx: commands.Context):
        from cogs.top import board
        view, file = board(ctx.guild)
        await ctx.send(view=view, file=file, allowed_mentions=discord.AllowedMentions.none())

    @commands.command(name="баланс")
    @commands.guild_only()
    async def balance(self, ctx: commands.Context):
        from cogs.economy import balance_text
        await ctx.send(balance_text(ctx.guild.id, ctx.author.id))

    @commands.command(name="задания")
    @commands.guild_only()
    async def tasks(self, ctx: commands.Context):
        from cogs.economy import tasks_text
        await ctx.send(tasks_text(ctx.guild.id, ctx.author.id))

    @commands.Cog.listener()
    async def on_command_error(self, ctx: commands.Context, error: commands.CommandError):
        if not isinstance(error, (commands.CommandNotFound, commands.CommandOnCooldown, commands.NoPrivateMessage)):
            print(f"Ошибка команды {ctx.command}: {error}", flush=True)


async def setup(bot: commands.Bot):
    bot.add_view(Panel())
    await bot.add_cog(PanelCog(bot))
