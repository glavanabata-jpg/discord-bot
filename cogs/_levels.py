"""Роли за уровни. Список в levels.json: "уровень": ID роли."""
import discord

from cogs._style import load


async def sync_roles(member: discord.Member, level: int):
    """Оставить только роль текущей ступени, остальные роли уровней снять."""
    roles = {int(need): member.guild.get_role(role_id) for need, role_id in load("levels.json").items()}
    reached = [need for need in roles if need <= level]
    current = roles[max(reached)] if reached else None
    old = [r for r in roles.values() if r is not None and r != current and r in member.roles]
    try:
        # сначала выдаём новую: если не получится, старая останется
        if current is not None and current not in member.roles:
            await member.add_roles(current, reason=f"Уровень {level}")
        if old:
            await member.remove_roles(*old, reason=f"Уровень {level}")
    except discord.HTTPException as error:
        print(f"Не удалось изменить роли за уровень: {error}. Поднимите роль бота выше них.", flush=True)
