import discord
from discord import app_commands
from discord.ext import commands

from cogs._style import load, panel


def welcome_card(member: discord.Member):
    config = load("config.json")
    text = config["welcome_text"].replace("{user}", member.mention)
    return panel("Новый участник", text, "welcome.jpg")


class Welcome(commands.Cog):
    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        if member.bot:
            return
        config = load("config.json")
        channel = member.guild.get_channel(config["welcome_channel_id"])
        if channel:
            embed, file = welcome_card(member)
            await channel.send(content=member.mention, embed=embed, file=file)
        role = member.guild.get_role(config["auto_role_id"])
        if role:
            await member.add_roles(role, reason="Автовыдача новичку")

    @app_commands.command(name="welcome_test", description="Показать приветствие")
    @app_commands.default_permissions(administrator=True)
    async def welcome_test(self, interaction: discord.Interaction):
        embed, file = welcome_card(interaction.user)
        await interaction.response.send_message(embed=embed, file=file, ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(Welcome())
