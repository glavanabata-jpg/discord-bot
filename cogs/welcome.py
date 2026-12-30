import discord
from discord import app_commands
from discord.ext import commands

from cogs._style import load, panel


def welcome_card(member: discord.Member):
    config = load("config.json")
    text = config["welcome_text"].replace("{user}", member.mention)
    return panel("welcome.jpg", "## Новый участник", None, text)


class Welcome(commands.Cog):
    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        if member.bot:
            return
        config = load("config.json")
        channel = member.guild.get_channel(config["welcome_channel_id"])
        if channel:
            view, file = welcome_card(member)
            await channel.send(view=view, file=file)
        role = member.guild.get_role(config["auto_role_id"])
        if role:
            await member.add_roles(role, reason="Автовыдача новичку")

    @app_commands.command(name="welcome_test", description="Показать приветствие")
    @app_commands.default_permissions(administrator=True)
    async def welcome_test(self, interaction: discord.Interaction):
        view, file = welcome_card(interaction.user)
        await interaction.response.send_message(view=view, file=file, ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(Welcome())
