"""Роли за уровни. Список в levels.json: "уровень": ID роли."""
import discord

from cogs._style import load


async def sync_roles(member: discord.Member, level: int, remove_higher: bool = False):
    """Выдать все роли, положенные по уровню. remove_higher забирает роли выше уровня."""
    add, remove = [], []
    for need, role_id in load("levels.json").items():
        role = member.guild.get_role(role_id)
        if role is None:
            continue
        has = role in member.roles
        if int(need) <= level and not has:
            add.append(role)
        elif int(need) > level and has and remove_higher:
            remove.append(role)
    try:
        if add:
            await member.add_roles(*add, reason=f"Уровень {level}")
        if remove:
            await member.remove_roles(*remove, reason=f"Уровень {level}")
    except discord.HTTPException as error:
        print(f"Не удалось изменить роли за уровень: {error}. Поднимите роль бота выше них.", flush=True)
