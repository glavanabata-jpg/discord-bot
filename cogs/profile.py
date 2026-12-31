import asyncio
import time

import discord
from discord import app_commands
from discord.ext import commands

from cogs import _db
from cogs._card import draw_profile
from cogs._style import load
from cogs.economy import event, level_of, task_list

def privilege(member: discord.Member):
    """Название привилегии по ролям. Порядок в privileges.json задаёт старшинство."""
    for item in load("privileges.json"):
        if member.get_role(item["role_id"]):
            return item["name"]
    return "Пользователь"


def collect(member: discord.Member) -> dict:
    guild, user = member.guild.id, member.id
    stats = _db.stats(guild, user)
    average, votes = _db.reputation(guild, user)
    place = _db.rank(guild, user)
    tasks = [(t["name"], value, t["goal"]) for t, value in task_list(guild, user)]
    return {
        "name": member.display_name,
        "mute": _db.balance(guild, user, "MUTE-COIN"),
        "gold": _db.balance(guild, user, "GOLD COIN"),
        "privilege": privilege(member),
        "level": level_of(stats["xp"]),
        "joined": member.joined_at.strftime("%d.%m.%Y") if member.joined_at else "—",
        "clan": (_db.clan_of(guild, user) or (0, "Без клана"))[1],
        "online": f"{stats['voice'] // 60} ч",
        "rep": f"{average:.1f}",
        "votes": votes,
        "messages": stats["messages"],
        "top": f"#{place}" if place else "—",
        "tasks": tasks,
        "reset": _db.until_reset(),
    }


class Profile(commands.Cog):
    @app_commands.command(name="profile", description="Профиль участника")
    @app_commands.guild_only()
    async def profile(self, interaction: discord.Interaction, member: discord.Member = None):
        member = member or interaction.user
        started = time.monotonic()
        await interaction.response.defer()
        avatar = await member.display_avatar.replace(size=512, static_format="png").read()
        downloaded = time.monotonic()
        image = await asyncio.to_thread(draw_profile, collect(member), avatar)
        drawn = time.monotonic()
        await interaction.followup.send(file=discord.File(image, "profile.jpg"))
        print(f"/profile: аватар {downloaded - started:.1f} с, рисование {drawn - downloaded:.1f} с, "
              f"отправка {time.monotonic() - drawn:.1f} с", flush=True)

    @app_commands.command(name="rep", description="Поставить участнику оценку от 1 до 5")
    @app_commands.guild_only()
    async def rep(self, interaction: discord.Interaction, member: discord.Member,
                  stars: app_commands.Range[int, 1, 5]):
        if member.bot or member.id == interaction.user.id:
            text = "Себе и ботам оценку ставить нельзя."
        else:
            _db.rate(interaction.guild_id, member.id, interaction.user.id, stars)
            event(interaction.guild_id, interaction.user.id, "rep", member.id)
            text = f"Ваша оценка {member.mention}: {stars}/5."
        await interaction.response.send_message(text, ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(Profile())
