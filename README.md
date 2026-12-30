# Discord-бот

## 1. Создать бота в Discord
1. Откройте https://discord.com/developers/applications и нажмите **New Application**.
2. Раздел **Bot** → **Reset Token** → скопируйте токен. Никому его не показывайте.
3. Раздел **OAuth2 → URL Generator**: отметьте `bot` и `applications.commands`, ниже права `Send Messages` и `View Channels`. Откройте полученную ссылку и добавьте бота на сервер.

## 2. Запустить на своём компьютере
1. Установите Python 3.10 или новее с https://python.org (в Windows отметьте **Add Python to PATH**).
2. Откройте терминал в папке `discord-bot` и выполните:

```
python -m venv .venv
.venv\Scripts\activate          (Windows)
source .venv/bin/activate       (macOS и Linux)
pip install -r requirements.txt
```

3. Скопируйте `.env.example` в `.env` и вставьте токен. ID сервера: в Discord включите «Режим разработчика» (Настройки → Расширенные), затем правой кнопкой по серверу → «Копировать ID».
4. Запустите `python bot.py`. На сервере наберите `/ping`.

## Приветствие, роли и магазин
1. На портале разработчика: **Bot → Server Members Intent** — включите, иначе бот не запустится.
2. Дайте боту права `Manage Roles`, `Embed Links`, `Attach Files` и поднимите его роль выше выдаваемых.
3. В `config.json` впишите ID канала приветствий (`welcome_channel_id`), роли новичка (`auto_role_id`, можно оставить 0) и ролей для кнопок.
4. Товары меняются в `products.json`, картинки в папке `assets`.
5. Команды: `/shop`, `/roles_panel` и `/welcome_test` (две последние для администраторов).

После изменения списка ролей перезапустите бота и заново отправьте панель.

## Монеты и покупки
- Команды: `/balance`, `/tasks`, `/give` (администратор), `/shop`.
- Награды, паузу между сообщениями и задания меняйте в `config.json`, раздел `economy`.
- Товар в `products.json`: уникальный `id`, `type` (`role` или `channel`), цена и валюта. Для роли нужен `role_id`. Поле `stock` делает лот лимитированным. У нового выпуска лота должен быть новый `id`.
- Для личных каналов дайте боту права `Manage Channels`, `Move Members` и `Connect`. ID категории для комнат впишите в `rooms_category_id`.
- Балансы лежат в `data/bot.db`. При обновлении бота не удаляйте эту папку.

## Команды администратора
- `/give участник валюта сумма`: монеты (отрицательная сумма забирает).
- `/give_item участник товар`: товар из магазина бесплатно. Лимитированный лот уменьшает остаток.
- `/give_role участник роль`: любая роль ниже вашей и роли бота.

## 3. Добавить новую возможность
Создайте файл в папке `cogs`, например `cogs/dice.py`, и перезапустите бота:

```python
import random

import discord
from discord import app_commands
from discord.ext import commands


class Dice(commands.Cog):
    @app_commands.command(name="roll", description="Бросить кубик")
    async def roll(self, interaction: discord.Interaction):
        await interaction.response.send_message(f"Выпало: {random.randint(1, 6)}")


async def setup(bot: commands.Bot):
    await bot.add_cog(Dice())
```

## Бесплатный сервер 24/7
См. `HOSTING.md`.
