# Установка на бесплатный сервер Oracle Cloud

Нужна банковская карта для проверки. Свободных мест в регионе может не быть. Условия бесплатного тарифа проверьте на сайте Oracle.

1. Зарегистрируйтесь на https://www.oracle.com/cloud/free/
2. Создайте виртуальную машину (Compute → Instances) с образом **Ubuntu** и пометкой **Always Free eligible**. Сохраните приватный SSH-ключ.
3. На своём компьютере, в папке с ключом и архивом:

```
scp -i ключ.key discord-bot.zip ubuntu@IP_СЕРВЕРА:~
ssh -i ключ.key ubuntu@IP_СЕРВЕРА
```

4. На сервере:

```
sudo apt update && sudo apt install -y python3-venv unzip
unzip discord-bot.zip && cd discord-bot
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env
nano .env
```

5. Автозапуск:

```
sudo tee /etc/systemd/system/discordbot.service >/dev/null <<UNIT
[Unit]
Description=Discord bot
After=network-online.target
Wants=network-online.target

[Service]
User=ubuntu
WorkingDirectory=/home/ubuntu/discord-bot
ExecStart=/home/ubuntu/discord-bot/.venv/bin/python -u bot.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
UNIT
sudo systemctl enable --now discordbot
```

Журнал: `journalctl -u discordbot -f`. После изменений: `sudo systemctl restart discordbot`.

Oracle может забрать простаивающий бесплатный сервер, поэтому иногда скачивайте копию `data/bot.db`.
