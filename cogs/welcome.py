import discord
from discord import app_commands
from discord.ext import commands

from cogs import _db
from cogs._levels import sync_roles
from cogs._notify import announce, card
from cogs._style import load
from cogs.economy import level_of


class Welcome(commands.Cog):
    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        if member.bot:
            return
        # вернувшийся участник получает роли по сохранённому опыту, новый получает роль 1 уровня
        await sync_roles(member, level_of(_db.stats(member.guild.id, member.id)["xp"])[0])
        await announce(member, load("notify.json")["welcome_title"], "member.gif")
        role = member.guild.get_role(load("config.json")["auto_role_id"])
        if role:
            await member.add_roles(role, reason="Автовыдача новичку")

    @app_commands.command(name="тест_приветствия", description="Показать приветствие")
    @app_commands.default_permissions(administrator=True)
    async def welcome_test(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        embed, file = card(interaction.user, load("notify.json")["welcome_title"], "member.gif")
        await interaction.followup.send(embed=embed, file=file)

    @app_commands.command(name="тест_уровня", description="Показать оповещение об уровне")
    @app_commands.default_permissions(administrator=True)
    async def level_test(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        xp = _db.stats(interaction.guild_id, interaction.user.id)["xp"]
        embed, file = card(interaction.user, str(level_of(xp)[0]), "level.gif")
        await interaction.followup.send(embed=embed, file=file)


async def setup(bot: commands.Bot):
    await bot.add_cog(Welcome())
