"""Хранение балансов и прогресса заданий (файл data/bot.db)."""
import sqlite3
from datetime import datetime, timedelta, timezone

from cogs._style import BASE_DIR

(BASE_DIR / "data").mkdir(exist_ok=True)
db = sqlite3.connect(BASE_DIR / "data" / "bot.db")
db.executescript("""
CREATE TABLE IF NOT EXISTS balance(
  guild INTEGER, user INTEGER, currency TEXT, amount INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY(guild, user, currency));
CREATE TABLE IF NOT EXISTS daily(
  guild INTEGER, user INTEGER, day TEXT,
  messages INTEGER NOT NULL DEFAULT 0, voice INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY(guild, user, day));
""")

CURRENCIES = ("MUTE-COIN", "GOLD COIN")
MSK = timezone(timedelta(hours=3))  # задания обновляются в полночь по Москве


def today():
    return datetime.now(MSK).date().isoformat()


def balance(guild, user, currency):
    row = db.execute("SELECT amount FROM balance WHERE guild=? AND user=? AND currency=?",
                     (guild, user, currency)).fetchone()
    return row[0] if row else 0


def add(guild, user, currency, amount):
    """Начислить или списать (amount < 0). Баланс не уходит ниже нуля."""
    with db:
        db.execute("INSERT OR IGNORE INTO balance VALUES(?,?,?,0)", (guild, user, currency))
        db.execute("UPDATE balance SET amount=MAX(0, amount+?) WHERE guild=? AND user=? AND currency=?",
                   (amount, guild, user, currency))


def spend(guild, user, currency, price):
    """Списать цену. False, если монет не хватает."""
    with db:
        cur = db.execute("UPDATE balance SET amount=amount-? "
                         "WHERE guild=? AND user=? AND currency=? AND amount>=?",
                         (price, guild, user, currency, price))
    return cur.rowcount == 1


def progress(guild, user):
    row = db.execute("SELECT messages, voice FROM daily WHERE guild=? AND user=? AND day=?",
                     (guild, user, today())).fetchone()
    return {"messages": row[0] if row else 0, "voice": row[1] if row else 0}


def count(guild, user, kind):
    """+1 к счётчику за сегодня ('messages' или 'voice' в минутах). Возвращает новое значение."""
    assert kind in ("messages", "voice")
    with db:
        db.execute("INSERT OR IGNORE INTO daily(guild,user,day) VALUES(?,?,?)", (guild, user, today()))
        db.execute(f"UPDATE daily SET {kind}={kind}+1 WHERE guild=? AND user=? AND day=?",
                   (guild, user, today()))
    return progress(guild, user)[kind]


db.executescript("""
CREATE TABLE IF NOT EXISTS sales(id INTEGER PRIMARY KEY, guild INTEGER, user INTEGER, product TEXT);
CREATE TABLE IF NOT EXISTS rooms(guild INTEGER, user INTEGER, channel INTEGER, PRIMARY KEY(guild, user));
""")


def sold(guild, product):
    return db.execute("SELECT COUNT(*) FROM sales WHERE guild=? AND product=?", (guild, product)).fetchone()[0]


def add_sale(guild, user, product):
    with db:
        return db.execute("INSERT INTO sales(guild,user,product) VALUES(?,?,?)", (guild, user, product)).lastrowid


def cancel_sale(sale_id):
    with db:
        db.execute("DELETE FROM sales WHERE id=?", (sale_id,))


def room(guild, user):
    row = db.execute("SELECT channel FROM rooms WHERE guild=? AND user=?", (guild, user)).fetchone()
    return row[0] if row else 0


def set_room(guild, user, channel):
    with db:
        db.execute("INSERT OR REPLACE INTO rooms VALUES(?,?,?)", (guild, user, channel))
