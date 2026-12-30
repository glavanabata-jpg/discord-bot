"""Монеты: за сообщения, голосовые каналы, задания и выдача администратором."""
import time

import discord
from discord import app_commands
from discord.ext import commands, tasks

from cogs import _db
from cogs._style import coin, load

NAMES = {"messages": "Сообщения", "voice": "Минуты в голосовом"}


def activity(guild: int, user: int, kind: str):
    """Учесть сообщение или минуту в голосовом и выдать награду за задание."""
    value = _db.count(guild, user, kind)
    config = load("config.json")["economy"]
    # опыт для уровня: за засчитанное сообщение и за минуту в голосовом
    _db.add_stat(guild, user, "xp", 5 if kind == "messages" else 2)
    if kind == "voice":
        _db.add_stat(guild, user, "voice")
    if kind == "voice" and value % config["voice_minutes_per_reward"] == 0:
        _db.add(guild, user, "MUTE-COIN", config["voice_reward"])
    for task in config["tasks"]:
        # равенство, чтобы награда выдавалась один раз в день
        if task["type"] == kind and value == task["goal"]:
            _db.add(guild, user, task["currency"], task["reward"])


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
        # пауза между засчитанными сообщениями защищает от спама
        if time.monotonic() - self.last_reward.get(key, float("-inf")) < config["message_cooldown_seconds"]:
            return
        self.last_reward[key] = time.monotonic()
        _db.add(*key, "MUTE-COIN", config["message_reward"])
        activity(*key, "messages")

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
                    activity(guild.id, member.id, "voice")

    @voice_tick.before_loop
    async def wait_ready(self):
        await self.bot.wait_until_ready()

    @app_commands.command(name="balance", description="Мои монеты")
    @app_commands.guild_only()
    async def balance(self, interaction: discord.Interaction):
        lines = [f"{coin(c)} **{c}:** {_db.balance(interaction.guild_id, interaction.user.id, c)}"
                 for c in _db.CURRENCIES]
        await interaction.response.send_message("\n".join(lines), ephemeral=True)

    @app_commands.command(name="tasks", description="Задания на сегодня")
    @app_commands.guild_only()
    async def daily_tasks(self, interaction: discord.Interaction):
        done = _db.progress(interaction.guild_id, interaction.user.id)
        lines = []
        for t in load("config.json")["economy"]["tasks"]:
            value = min(done[t["type"]], t["goal"])
            mark = "✅" if value >= t["goal"] else "⬜"
            lines.append(f"{mark} {NAMES[t['type']]}: {value}/{t['goal']}, награда {coin(t['currency'])} {t['reward']}")
        await interaction.response.send_message("\n".join(lines), ephemeral=True)

    @app_commands.command(name="give", description="Выдать или забрать монеты")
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
