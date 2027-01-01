import discord
from discord import app_commands
from discord.ext import commands

from cogs._style import load, panel


class RoleButton(discord.ui.Button):
    def __init__(self, item: dict, index: int):
        super().__init__(label=item["label"], emoji=item["emoji"], custom_id=f"role:{index}")
        self.role_id = item["role_id"]

    async def callback(self, interaction: discord.Interaction):
        role = interaction.guild.get_role(self.role_id)
        if role is None:
            text = "Роль не настроена: проверьте role_id в config.json."
        else:
            try:
                if role in interaction.user.roles:
                    await interaction.user.remove_roles(role)
                    text = f"Роль {role.mention} снята."
                else:
                    await interaction.user.add_roles(role)
                    text = f"Роль {role.mention} выдана."
            except discord.Forbidden:
                text = "Нет прав: дайте боту «Управление ролями» и поднимите его роль выше выдаваемых."
        await interaction.response.send_message(text, ephemeral=True)


def role_card():
    items = load("config.json")["roles"]
    lines = "\n".join(f"{i['emoji']} — {i['label']}" for i in items)
    buttons = [RoleButton(item, index) for index, item in enumerate(items[:5])]
    return panel("welcome.jpg", "## Выбор ролей\nНажмите кнопку, чтобы получить или снять роль.",
                 None, lines, discord.ui.ActionRow(*buttons))


class Roles(commands.Cog):
    @app_commands.command(name="панель_ролей", description="Отправить панель выбора ролей")
    @app_commands.default_permissions(administrator=True)
    async def roles_panel(self, interaction: discord.Interaction):
        view, file = role_card()
        await interaction.channel.send(view=view, file=file)
        await interaction.response.send_message("Панель отправлена.", ephemeral=True)


async def setup(bot: commands.Bot):
    bot.add_view(role_card()[0])
    await bot.add_cog(Roles())
