"""Команда /top: топ участников и кланов одним сообщением."""
import discord
from discord import app_commands
from discord.ext import commands

from cogs import _db
from cogs._style import load, panel
from cogs.economy import level_of


def number(value: int):
    return f"{value:,}".replace(",", " ")


def place(index: int):
    return {1: "🥇", 2: "🥈", 3: "🥉"}.get(index, f"**{index}.**")


def board(guild: discord.Guild):
    """Сообщение с обоими топами. Возвращает view и файл с баннером."""
    config = load("top.json")
    members = []
    for user, xp in _db.top_members(guild.id):
        if guild.get_member(user) is None:  # ушедшие с сервера не показываются
            continue
        members.append(f"{place(len(members) + 1)} <@{user}> — **{level_of(xp)[0]}** уровень · {number(xp)} XP")
        if len(members) == config["members"]:
            break
    clans = []
    for i, (clan, name, role_id, points) in enumerate(_db.top_clans(guild.id, config["clans"]), 1):
        role = guild.get_role(role_id)
        clans.append(f"{place(i)} {role.mention if role else name} — **{number(points)}** очков · "
                     f"{len(_db.clan_members(clan))}/20 чел.")
    return panel(
        "top.jpg",
        "## 🏆 Топ участников\nЛучшие по опыту. Пишите в чат и сидите в голосовых, чтобы подняться.",
        None, "\n".join(members) or "Пока никто не набрал опыт.", None,
        "## ⚔️ Топ кланов\nОчки приносит активность участников клана.",
        "\n".join(clans) or "Кланов пока нет.")


class Top(commands.Cog):
    @app_commands.command(name="топ", description="Топ участников и кланов")
    @app_commands.guild_only()
    async def top(self, interaction: discord.Interaction):
        await interaction.response.defer()
        view, file = board(interaction.guild)
        await interaction.followup.send(view=view, file=file,
                                        allowed_mentions=discord.AllowedMentions.none())  # никого не пинговать


async def setup(bot: commands.Bot):
    await bot.add_cog(Top())
