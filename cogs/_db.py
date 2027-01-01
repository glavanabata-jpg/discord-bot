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


db.executescript("""
CREATE TABLE IF NOT EXISTS stats(
  guild INTEGER, user INTEGER, xp INTEGER NOT NULL DEFAULT 0,
  messages INTEGER NOT NULL DEFAULT 0, voice INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY(guild, user));
CREATE TABLE IF NOT EXISTS rep(
  guild INTEGER, target INTEGER, rater INTEGER, stars INTEGER,
  PRIMARY KEY(guild, target, rater));
""")


def add_stat(guild, user, kind, amount=1):
    """Общая статистика за всё время: 'xp', 'messages' или 'voice' (минуты)."""
    assert kind in ("xp", "messages", "voice")
    with db:
        db.execute("INSERT OR IGNORE INTO stats(guild,user) VALUES(?,?)", (guild, user))
        db.execute(f"UPDATE stats SET {kind}={kind}+? WHERE guild=? AND user=?", (amount, guild, user))


def stats(guild, user):
    row = db.execute("SELECT xp, messages, voice FROM stats WHERE guild=? AND user=?",
                     (guild, user)).fetchone() or (0, 0, 0)
    return dict(zip(("xp", "messages", "voice"), row))


def rank(guild, user):
    """Место по опыту. None, если опыта ещё нет."""
    xp = stats(guild, user)["xp"]
    if not xp:
        return None
    return 1 + db.execute("SELECT COUNT(*) FROM stats WHERE guild=? AND xp>?", (guild, xp)).fetchone()[0]


def rate(guild, target, rater, stars):
    with db:
        db.execute("INSERT OR REPLACE INTO rep VALUES(?,?,?,?)", (guild, target, rater, stars))


def reputation(guild, user):
    """Средняя оценка и число оценок."""
    avg, n = db.execute("SELECT AVG(stars), COUNT(*) FROM rep WHERE guild=? AND target=?",
                        (guild, user)).fetchone()
    return avg or 0, n


# задания-события: каждое сообщение или участник засчитывается один раз в день
db.execute("CREATE TABLE IF NOT EXISTS events("
           "guild INTEGER, user INTEGER, day TEXT, kind TEXT, target INTEGER, "
           "PRIMARY KEY(guild, user, day, kind, target))")


def add_event(guild, user, kind, target):
    """Новое значение счётчика или None, если это уже засчитано."""
    day = today()
    with db:
        cur = db.execute("INSERT OR IGNORE INTO events VALUES(?,?,?,?,?)", (guild, user, day, kind, target))
    if not cur.rowcount:
        return None
    return event_count(guild, user, kind)


def event_count(guild, user, kind):
    return db.execute("SELECT COUNT(*) FROM events WHERE guild=? AND user=? AND day=? AND kind=?",
                      (guild, user, today(), kind)).fetchone()[0]


def until_reset():
    """Сколько осталось до новых заданий."""
    now = datetime.now(MSK)
    midnight = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    minutes = int((midnight - now).total_seconds()) // 60
    return f"{minutes // 60} ч {minutes % 60} мин"


db.executescript("""
CREATE TABLE IF NOT EXISTS clans(id INTEGER PRIMARY KEY, guild INTEGER, name TEXT, leader INTEGER, role INTEGER);
CREATE TABLE IF NOT EXISTS clan_members(guild INTEGER, user INTEGER, clan INTEGER, PRIMARY KEY(guild, user));
""")


def clan_of(guild, user):
    """Клан участника: (id, name, leader, role) или None."""
    return db.execute("SELECT c.id, c.name, c.leader, c.role FROM clan_members m JOIN clans c ON c.id=m.clan "
                      "WHERE m.guild=? AND m.user=?", (guild, user)).fetchone()


def clans(guild):
    return db.execute("SELECT id, name, leader, role FROM clans WHERE guild=? ORDER BY name", (guild,)).fetchall()


def clan_members(clan):
    return [row[0] for row in db.execute("SELECT user FROM clan_members WHERE clan=?", (clan,))]


def create_clan(guild, name, leader, role):
    with db:
        clan = db.execute("INSERT INTO clans(guild,name,leader,role) VALUES(?,?,?,?)",
                          (guild, name, leader, role)).lastrowid
        db.execute("INSERT INTO clan_members VALUES(?,?,?)", (guild, leader, clan))
    return clan


def join_clan(guild, user, clan):
    with db:
        db.execute("INSERT INTO clan_members VALUES(?,?,?)", (guild, user, clan))


def leave_clan(guild, user):
    with db:
        db.execute("DELETE FROM clan_members WHERE guild=? AND user=?", (guild, user))


def set_leader(clan, user):
    with db:
        db.execute("UPDATE clans SET leader=? WHERE id=?", (user, clan))


def delete_clan(clan):
    with db:
        db.execute("DELETE FROM clan_members WHERE clan=?", (clan,))
        db.execute("DELETE FROM clans WHERE id=?", (clan,))
        # номер удалённого клана может достаться новому, поэтому очки стираются
        db.execute("DELETE FROM clan_points WHERE clan=?", (clan,))


db.executescript("""
CREATE TABLE IF NOT EXISTS clan_points(clan INTEGER PRIMARY KEY, points INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS boards(channel INTEGER PRIMARY KEY, message INTEGER);
""")


def add_clan_points(clan, points):
    with db:
        db.execute("INSERT OR IGNORE INTO clan_points(clan) VALUES(?)", (clan,))
        db.execute("UPDATE clan_points SET points=points+? WHERE clan=?", (points, clan))


def top_members(guild):
    return db.execute("SELECT user, xp FROM stats WHERE guild=? AND xp>0 ORDER BY xp DESC", (guild,)).fetchall()


def top_clans(guild, limit):
    return db.execute("SELECT c.id, c.name, c.role, COALESCE(p.points, 0) AS total FROM clans c "
                      "LEFT JOIN clan_points p ON p.clan=c.id WHERE c.guild=? ORDER BY total DESC, c.id LIMIT ?",
                      (guild, limit)).fetchall()


def board_message(channel):
    row = db.execute("SELECT message FROM boards WHERE channel=?", (channel,)).fetchone()
    return row[0] if row else 0


def set_board_message(channel, message):
    with db:
        db.execute("INSERT OR REPLACE INTO boards VALUES(?,?)", (channel, message))
