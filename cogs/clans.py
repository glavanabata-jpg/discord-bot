"""Кланы: создаёт администратор, участников приглашает лидер."""
import discord
from discord import app_commands
from discord.ext import commands

from cogs import _db

MAX_MEMBERS = 20


async def reply(interaction: discord.Interaction, text: str):
    send = interaction.followup.send if interaction.response.is_done() else interaction.response.send_message
    await send(text, ephemeral=True)


async def give_role(member: discord.Member, role_id: int, take: bool = False):
    """Выдать или снять роль клана. False, если не получилось."""
    role = member.guild.get_role(role_id)
    if role is None:
        return False
    try:
        await (member.remove_roles if take else member.add_roles)(role, reason="Клан")
        return True
    except discord.HTTPException:
        return False


def problem_to_join(guild_id: int, user_id: int, clan_id: int):
    if _db.clan_of(guild_id, user_id):
        return "Участник уже состоит в клане."
    if len(_db.clan_members(clan_id)) >= MAX_MEMBERS:
        return f"В клане уже {MAX_MEMBERS} человек, мест нет."
    return None


class Invite(discord.ui.View):
    def __init__(self, leader: discord.Member, invited: discord.Member, clan):
        super().__init__(timeout=600)
        self.leader, self.invited, self.clan = leader, invited, clan

    async def interaction_check(self, interaction: discord.Interaction):
        if interaction.user.id != self.invited.id:
            await reply(interaction, "Это приглашение не для вас.")
            return False
        return True

    async def close(self, interaction: discord.Interaction, text: str):
        self.stop()
        await interaction.response.edit_message(content=text, view=None)

    @discord.ui.button(label="Принять", style=discord.ButtonStyle.success)
    async def accept(self, interaction: discord.Interaction, button: discord.ui.Button):
        clan_id, name, _, role_id = self.clan
        current = _db.clan_of(interaction.guild_id, self.leader.id)
        if not current or current[0] != clan_id or current[2] != self.leader.id:
            await self.close(interaction, "Приглашение больше не действует.")
            return
        problem = problem_to_join(interaction.guild_id, interaction.user.id, clan_id)
        if problem:
            await self.close(interaction, problem)
            return
        _db.join_clan(interaction.guild_id, interaction.user.id, clan_id)
        await self.close(interaction, f"{interaction.user.mention} вступил в клан **{name}**!")
        if not await give_role(interaction.user, role_id):
            await reply(interaction, "Роль клана не выдалась, сообщите администратору.")

    @discord.ui.button(label="Отклонить", style=discord.ButtonStyle.secondary)
    async def decline(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.close(interaction, f"{interaction.user.mention} отклонил приглашение.")


@app_commands.guild_only()
class Clans(commands.GroupCog, group_name="клан", group_description="Кланы"):
    async def find(self, interaction: discord.Interaction, value: str):
        clan = next((c for c in _db.clans(interaction.guild_id) if str(c[0]) == value), None)
        if clan is None:
            await reply(interaction, "Выберите клан из списка.")
        return clan

    async def names(self, interaction: discord.Interaction, current: str):
        return [app_commands.Choice(name=c[1], value=str(c[0]))
                for c in _db.clans(interaction.guild_id) if current.lower() in c[1].lower()][:25]

    async def is_admin(self, interaction: discord.Interaction):
        if interaction.user.guild_permissions.administrator:
            return True
        await reply(interaction, "Эта команда только для администраторов.")
        return False

    @app_commands.rename(name="название", leader="лидер")
    @app_commands.command(name="создать", description="Создать клан (администратор)")
    async def create(self, interaction: discord.Interaction, name: app_commands.Range[str, 2, 30],
                     leader: discord.Member):
        if not await self.is_admin(interaction):
            return
        name = name.strip()
        if leader.bot or _db.clan_of(interaction.guild_id, leader.id):
            await reply(interaction, "Лидером не может быть бот или участник другого клана.")
            return
        if any(c[1].lower() == name.lower() for c in _db.clans(interaction.guild_id)):
            await reply(interaction, "Клан с таким названием уже есть.")
            return
        await interaction.response.defer(ephemeral=True)
        try:
            role = await interaction.guild.create_role(name=name, mentionable=True, reason="Новый клан")
        except discord.HTTPException:
            await reply(interaction, "Не получилось создать роль: дайте боту право «Управление ролями».")
            return
        _db.create_clan(interaction.guild_id, name, leader.id, role.id)
        await give_role(leader, role.id)
        await reply(interaction, f"Клан **{name}** создан, лидер {leader.mention}.")

    @app_commands.rename(clan="клан")
    @app_commands.command(name="удалить", description="Удалить клан (администратор)")
    async def delete(self, interaction: discord.Interaction, clan: str):
        if not await self.is_admin(interaction) or not (found := await self.find(interaction, clan)):
            return
        await interaction.response.defer(ephemeral=True)
        role = interaction.guild.get_role(found[3])
        _db.delete_clan(found[0])
        if role:
            try:
                await role.delete(reason="Клан удалён")
            except discord.HTTPException:
                await reply(interaction, "Клан удалён, а роль удалите вручную.")
                return
        await reply(interaction, f"Клан **{found[1]}** удалён.")

    @app_commands.rename(clan="клан", leader="участник")
    @app_commands.command(name="лидер", description="Сменить лидера клана (администратор)")
    async def set_leader(self, interaction: discord.Interaction, clan: str, leader: discord.Member):
        if not await self.is_admin(interaction) or not (found := await self.find(interaction, clan)):
            return
        current = _db.clan_of(interaction.guild_id, leader.id)
        if leader.bot or not current or current[0] != found[0]:
            await reply(interaction, "Новый лидер должен быть участником этого клана.")
            return
        _db.set_leader(found[0], leader.id)
        await reply(interaction, f"Новый лидер клана **{found[1]}**: {leader.mention}.")

    delete.autocomplete("clan")(names)
    set_leader.autocomplete("clan")(names)

    @app_commands.rename(member="участник")
    @app_commands.command(name="пригласить", description="Пригласить в клан (лидер)")
    async def invite(self, interaction: discord.Interaction, member: discord.Member):
        clan = _db.clan_of(interaction.guild_id, interaction.user.id)
        if not clan or clan[2] != interaction.user.id:
            await reply(interaction, "Приглашать может только лидер клана.")
            return
        problem = "Ботов приглашать нельзя." if member.bot else problem_to_join(interaction.guild_id, member.id, clan[0])
        if problem:
            await reply(interaction, problem)
            return
        await interaction.response.send_message(
            f"{member.mention}, вас приглашают в клан **{clan[1]}**.",
            view=Invite(interaction.user, member, clan))

    @app_commands.rename(member="участник")
    @app_commands.command(name="исключить", description="Исключить из клана (лидер)")
    async def kick(self, interaction: discord.Interaction, member: discord.Member):
        clan = _db.clan_of(interaction.guild_id, interaction.user.id)
        target = _db.clan_of(interaction.guild_id, member.id)
        if not clan or clan[2] != interaction.user.id:
            await reply(interaction, "Исключать может только лидер клана.")
        elif member.id == interaction.user.id or not target or target[0] != clan[0]:
            await reply(interaction, "Выберите участника своего клана.")
        else:
            await interaction.response.defer(ephemeral=True)
            _db.leave_clan(interaction.guild_id, member.id)
            await give_role(member, clan[3], take=True)
            await reply(interaction, f"{member.mention} исключён из клана.")

    @app_commands.command(name="выйти", description="Выйти из клана")
    async def leave(self, interaction: discord.Interaction):
        clan = _db.clan_of(interaction.guild_id, interaction.user.id)
        if not clan:
            await reply(interaction, "Вы не состоите в клане.")
        elif clan[2] == interaction.user.id:
            await reply(interaction, "Лидер не может выйти. Попросите администратора сменить лидера или удалить клан.")
        else:
            await interaction.response.defer(ephemeral=True)
            _db.leave_clan(interaction.guild_id, interaction.user.id)
            await give_role(interaction.user, clan[3], take=True)
            await reply(interaction, f"Вы вышли из клана **{clan[1]}**.")

    @app_commands.rename(member="участник")
    @app_commands.command(name="инфо", description="Состав клана")
    async def info(self, interaction: discord.Interaction, member: discord.Member = None):
        member = member or interaction.user
        clan = _db.clan_of(interaction.guild_id, member.id)
        if not clan:
            await reply(interaction, "Участник не состоит в клане.")
            return
        users = _db.clan_members(clan[0])
        lines = "\n".join(f"<@{u}>" + (" 👑" if u == clan[2] else "") for u in users)
        await reply(interaction, f"**{clan[1]}** ({len(users)}/{MAX_MEMBERS})\n{lines}")

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member):
        clan = _db.clan_of(member.guild.id, member.id)
        if clan and clan[2] != member.id:  # клан без лидера чинит администратор
            _db.leave_clan(member.guild.id, member.id)


async def setup(bot: commands.Bot):
    await bot.add_cog(Clans())
