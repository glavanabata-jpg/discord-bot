"""Команда /ачивка: две страницы по 8 с кнопками."""
import asyncio

import discord
from discord import app_commands
from discord.ext import commands

from cogs import _achievements
from cogs._badges import draw_page

PER_PAGE = 8


class Pages(discord.ui.View):
    def __init__(self, member: discord.Member):
        super().__init__(timeout=300)
        self.member = member
        self.items = _achievements.unlock(member.guild.id, member.id)
        self.pages = max(1, (len(self.items) + PER_PAGE - 1) // PER_PAGE)
        self.page = 0
        self.refresh()

    def refresh(self):
        self.back.disabled = self.page == 0
        self.forward.disabled = self.page == self.pages - 1

    async def file(self):
        shown = self.items[self.page * PER_PAGE:(self.page + 1) * PER_PAGE]
        total = sum(done for _, _, done in self.items)
        image = await asyncio.to_thread(draw_page, shown, total, len(self.items), self.page + 1, self.pages)
        return discord.File(image, f"achievements{self.page + 1}.jpg")

    async def interaction_check(self, interaction: discord.Interaction):
        if interaction.user.id != self.member.id:
            await interaction.response.send_message("Это чужие ачивки. Напишите /ачивка.", ephemeral=True)
            return False
        return True

    async def turn(self, interaction: discord.Interaction, step: int):
        self.page = min(max(self.page + step, 0), self.pages - 1)
        self.refresh()
        await interaction.response.defer()
        await interaction.edit_original_response(attachments=[await self.file()], view=self)

    @discord.ui.button(label="◀ Назад")
    async def back(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.turn(interaction, -1)

    @discord.ui.button(label="Вперёд ▶")
    async def forward(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.turn(interaction, 1)


class Achievements(commands.Cog):
    @app_commands.command(name="ачивка", description="Мои достижения")
    @app_commands.guild_only()
    async def achievements(self, interaction: discord.Interaction):
        await interaction.response.defer()
        pages = Pages(interaction.user)
        await interaction.followup.send(file=await pages.file(), view=pages)


async def setup(bot: commands.Bot):
    await bot.add_cog(Achievements())
