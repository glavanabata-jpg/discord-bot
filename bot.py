"""Запуск бота. Новые команды добавляйте в папку cogs, этот файл менять не нужно."""
import os
from pathlib import Path

import discord
from discord.ext import commands
from dotenv import load_dotenv

from cogs import _settings

BASE_DIR = Path(__file__).parent
load_dotenv(BASE_DIR / ".env")


class MyBot(commands.Bot):
    def __init__(self, message_content: bool = True):
        intents = discord.Intents.default()
        intents.message_content = message_content  # нужно для команд с префиксом
        intents.members = True  # нужно для приветствия новичков
        super().__init__(
            command_prefix=lambda bot, message: commands.when_mentioned_or(_settings.prefix())(bot, message),
            help_command=None,
            intents=intents,
        )

    async def setup_hook(self):
        # Подключаем все файлы из папки cogs
        for file in sorted((BASE_DIR / "cogs").glob("*.py")):
            if file.name.startswith("_"):
                continue
            await self.load_extension(f"cogs.{file.stem}")
            print(f"Загружен модуль: {file.stem}")

        # Регистрируем слэш-команды в Discord
        guild_id = os.getenv("GUILD_ID")
        if guild_id:
            guild = discord.Object(id=int(guild_id))
            self.tree.copy_global_to(guild=guild)
            synced = await self.tree.sync(guild=guild)
        else:
            synced = await self.tree.sync()
        print(f"Команд зарегистрировано: {len(synced)}")

    async def on_ready(self):
        print(f"Бот запущен как {self.user}")


def main():
    token = os.getenv("DISCORD_TOKEN")
    if not token:
        raise SystemExit("Нет токена: создайте файл .env по образцу .env.example")
    try:
        MyBot().run(token)
    except discord.PrivilegedIntentsRequired:
        print("Включите Message Content Intent на портале Discord, иначе префикс не работает.", flush=True)
        MyBot(message_content=False).run(token)


if __name__ == "__main__":
    main()
