"""Монеты: за сообщения, голосовые каналы, задания и выдача администратором."""
import time

import discord
from discord import app_commands
from discord.ext import commands, tasks

from cogs import _achievements, _db
from cogs._levels import sync_roles
from cogs._notify import announce
from cogs._style import coin, load

def level_of(xp: int):
    """Уровень, опыт внутри уровня и сколько нужно до следующего."""
    level = 1
    while xp >= level * 100:
        xp -= level * 100
        level += 1
    return level, xp, level * 100


def reward(guild: int, user: int, kind: str, value: int):
    """Выдать награду, когда задание только что выполнено."""
    for task in load("tasks.json"):
        # равенство, чтобы награда выдавалась один раз в день
        if task["type"] == kind and value == task["goal"]:
            _db.add(guild, user, task["currency"], task["reward"])


def event(guild: int, user: int, kind: str, target: int):
    """Реакция, ответ или оценка."""
    value = _db.add_event(guild, user, kind, target)
    if value is not None:
        reward(guild, user, kind, value)


def task_list(guild: int, user: int):
    """Задания на сегодня: (задание, сколько сделано)."""
    counters = _db.progress(guild, user)
    result = []
    for task in load("tasks.json"):
        kind = task["type"]
        value = counters[kind] if kind in counters else _db.event_count(guild, user, kind)
        result.append((task, min(value, task["goal"])))
    return result


def activity(guild: int, user: int, kind: str):
    """Учесть сообщение или минуту в голосовом и выдать награду за задание.

    Возвращает новый уровень, если он только что повысился, иначе None.
    """
    before = level_of(_db.stats(guild, user)["xp"])[0]
    value = _db.count(guild, user, kind)
    config = load("config.json")["economy"]
    # опыт для уровня: за засчитанное сообщение и за минуту в голосовом
    points = 5 if kind == "messages" else 2
    _db.add_stat(guild, user, "xp", points)
    clan = _db.clan_of(guild, user)
    if clan:  # активность участника идёт в счёт клана
        _db.add_clan_points(clan[0], points)
    if kind == "voice":
        _db.add_stat(guild, user, "voice")
    if kind == "voice" and value % config["voice_minutes_per_reward"] == 0:
        _db.add(guild, user, "MUTE-COIN", config["voice_reward"])
    reward(guild, user, kind, value)
    after = level_of(_db.stats(guild, user)["xp"])[0]
    return after if after > before else None


def balance_text(guild: int, user: int):
    return "\n".join(f"{coin(c)} **{c}:** {_db.balance(guild, user, c)}" for c in _db.CURRENCIES)


def tasks_text(guild: int, user: int):
    lines = []
    for t, value in task_list(guild, user):
        mark = "✅" if value >= t["goal"] else "⬜"
        lines.append(f"{mark} {t['name']}: {value}/{t['goal']}, награда {coin(t['currency'])} {t['reward']}")
    lines.append(f"Обновятся через {_db.until_reset()}")
    return "\n".join(lines)


class Economy(commands.Cog):
    def __init__(self):
        self.last_reward = {}

    async def cog_load(self):
        self.voice_tick.start()

    async def cog_unload(self):
        self.voice_tick.cancel()

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or message.guild is None:
            return
        config = load("config.json")["economy"]
        key = (message.guild.id, message.author.id)
        _db.add_stat(*key, "messages")  # в профиле считаются все сообщения
        replied = message.reference and message.reference.resolved
        if isinstance(replied, discord.Message) and not replied.author.bot and replied.author != message.author:
            event(*key, "replies", replied.id)
        # пауза между засчитанными сообщениями защищает от спама
        if time.monotonic() - self.last_reward.get(key, float("-inf")) < config["message_cooldown_seconds"]:
            return
        self.last_reward[key] = time.monotonic()
        _db.add(*key, "MUTE-COIN", config["message_reward"])
        level = activity(*key, "messages")
        await sync_roles(message.author, level_of(_db.stats(*key)["xp"])[0])
        _achievements.unlock(*key)
        if level:
            await announce(message.author, str(level), "level.gif")

    @commands.Cog.listener()
    async def on_raw_reaction_add(self, payload: discord.RawReactionActionEvent):
        if payload.guild_id and payload.member and not payload.member.bot:
            event(payload.guild_id, payload.user_id, "reactions", payload.message_id)

    @tasks.loop(minutes=1)
    async def voice_tick(self):
        for guild in self.bot.guilds:
            for channel in guild.voice_channels:
                if channel == guild.afk_channel:
                    continue
                people = [m for m in channel.members
                          if not m.bot and not m.voice.self_deaf and not m.voice.deaf]
                if len(people) < 2:  # за сидение в одиночку монеты не даются
                    continue
                for member in people:
                    level = activity(guild.id, member.id, "voice")
                    await sync_roles(member, level_of(_db.stats(guild.id, member.id)["xp"])[0])
                    _achievements.unlock(guild.id, member.id)
                    if level:
                        await announce(member, str(level), "level.gif")

    @voice_tick.before_loop
    async def wait_ready(self):
        await self.bot.wait_until_ready()

    @app_commands.command(name="баланс", description="Мои монеты")
    @app_commands.guild_only()
    async def balance(self, interaction: discord.Interaction):
        await interaction.response.send_message(
            balance_text(interaction.guild_id, interaction.user.id), ephemeral=True)

    @app_commands.command(name="задания", description="Задания на сегодня")
    @app_commands.guild_only()
    async def daily_tasks(self, interaction: discord.Interaction):
        await interaction.response.send_message(
            tasks_text(interaction.guild_id, interaction.user.id), ephemeral=True)

    @app_commands.rename(member="участник", currency="валюта", amount="количество")
    @app_commands.command(name="выдать_монеты", description="Выдать или забрать монеты")
    @app_commands.guild_only()
    @app_commands.default_permissions(administrator=True)
    @app_commands.choices(currency=[app_commands.Choice(name=c, value=c) for c in _db.CURRENCIES])
    async def give(self, interaction: discord.Interaction, member: discord.Member,
                   currency: str, amount: app_commands.Range[int, -1000000, 1000000]):
        _db.add(interaction.guild_id, member.id, currency, amount)
        total = _db.balance(interaction.guild_id, member.id, currency)
        await interaction.response.send_message(
            f"Баланс {member.mention}: {total} {currency}", ephemeral=True)


async def setup(bot: commands.Bot):
    cog = Economy()
    cog.bot = bot
    await bot.add_cog(cog)
