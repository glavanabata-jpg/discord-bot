"""Бесплатная выдача товаров и ролей администратором. Монеты выдаются командой /give."""
import discord
from discord import app_commands
from discord.ext import commands

from cogs import _db
from cogs._style import busy, load
from cogs.shop import check, deliver, find, title


class Admin(commands.Cog):
    @app_commands.command(name="give_item", description="Выдать товар из магазина бесплатно")
    @app_commands.guild_only()
    @app_commands.default_permissions(administrator=True)
    async def give_item(self, interaction: discord.Interaction, member: discord.Member, item: str):
        product = find(item)
        if product is None:
            await interaction.response.send_message("Выберите товар из списка.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True)
        key = (interaction.guild_id, member.id)
        if key in busy:
            await interaction.followup.send("Этому участнику уже что-то выдаётся, повторите.")
            return
        busy.add(key)
        try:
            text = check(member, product)
            if text is None:
                # выданный лот тоже уменьшает остаток
                sale = _db.add_sale(interaction.guild_id, member.id, item)
                try:
                    text = await deliver(member, product, f"Выдал {interaction.user}")
                except discord.HTTPException:
                    _db.cancel_sale(sale)
                    text = "Не получилось выдать: проверьте права бота."
        finally:
            busy.discard(key)
        await interaction.followup.send(f"{member.mention}: {text}")

    @give_item.autocomplete("item")
    async def items(self, interaction: discord.Interaction, current: str):
        names = [(title(interaction.guild, p), p["id"]) for p in load("products.json")]
        return [app_commands.Choice(name=n[:100], value=i)
                for n, i in names if current.lower() in n.lower()][:25]

    @app_commands.command(name="give_role", description="Выдать участнику любую роль")
    @app_commands.guild_only()
    @app_commands.default_permissions(administrator=True)
    async def give_role(self, interaction: discord.Interaction, member: discord.Member, role: discord.Role):
        author = interaction.user
        if author != interaction.guild.owner and role >= author.top_role:
            text = "Эта роль не ниже вашей, выдать её нельзя."
        elif not role.is_assignable():
            text = "Бот не может выдать эту роль: поднимите роль бота выше."
        else:
            await interaction.response.defer(ephemeral=True)
            await member.add_roles(role, reason=f"Выдал {author}")
            await interaction.followup.send(f"Роль {role.mention} выдана {member.mention}.")
            return
        await interaction.response.send_message(text, ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(Admin())
