import discord
from discord import app_commands
from discord.ext import commands


class General(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="пинг", description="Проверить, работает ли бот")
    async def ping(self, interaction: discord.Interaction):
        ms = round(self.bot.latency * 1000)
        await interaction.response.send_message(f"Понг! {ms} мс")

    @app_commands.command(name="привет", description="Поздороваться")
    async def hello(self, interaction: discord.Interaction):
        await interaction.response.send_message(f"Привет, {interaction.user.mention}!")


async def setup(bot: commands.Bot):
    await bot.add_cog(General(bot))
