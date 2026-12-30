"""Оповещения в канале: новый участник и новый уровень."""
import discord

from cogs._style import BASE_DIR, load


def card(member: discord.Member, text: str, gif: str):
    """Аватарка и ник сверху, под ними гифка. Отправлять embed вместе с файлом."""
    embed = discord.Embed()
    embed.set_author(name=f"{member.display_name} | {text}"[:256], icon_url=member.display_avatar.url)
    embed.set_image(url=f"attachment://{gif}")
    return embed, discord.File(BASE_DIR / "assets" / gif, filename=gif)


async def announce(member: discord.Member, text: str, gif: str):
    channel = member.guild.get_channel(load("notify.json")["channel_id"])
    if channel is None:
        print("Канал оповещений не найден: проверьте notify.json", flush=True)
        return
    embed, file = card(member, text, gif)
    try:
        await channel.send(embed=embed, file=file)
    except discord.HTTPException as error:
        print(f"Не удалось отправить оповещение: {error}", flush=True)
