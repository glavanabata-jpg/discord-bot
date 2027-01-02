"""Ачивки: прогресс считается по статистике, полученная ачивка остаётся навсегда."""
from cogs import _db
from cogs._style import load

_db.db.execute("CREATE TABLE IF NOT EXISTS achievements("
               "guild INTEGER, user INTEGER, key TEXT, PRIMARY KEY(guild, user, key))")


def _count(sql, *args):
    return _db.db.execute(sql, args).fetchone()[0]


def _value(kind, guild, user):
    stats = _db.stats(guild, user)
    if kind == "messages":
        return stats["messages"]
    if kind == "voice":
        return stats["voice"] // 60
    if kind == "level":
        from cogs.economy import level_of
        return level_of(stats["xp"])[0]
    if kind in ("mute", "gold"):
        return _db.balance(guild, user, "MUTE-COIN" if kind == "mute" else "GOLD COIN")
    if kind == "cases":
        return _count("SELECT COUNT(*) FROM sales WHERE guild=? AND user=? AND product='case'", guild, user)
    if kind == "roles":
        return _count("SELECT COUNT(DISTINCT product) FROM sales WHERE guild=? AND user=? "
                      "AND product LIKE 'role%'", guild, user)
    if kind in ("reactions", "replies"):
        return _count("SELECT COUNT(*) FROM events WHERE guild=? AND user=? AND kind=?", guild, user, kind)
    average, votes = _db.reputation(guild, user)
    return votes if average >= 4.5 else 0


def unlock(guild, user):
    """Обновить и вернуть список: (ачивка, прогресс, получена)."""
    have = {r[0] for r in _db.db.execute("SELECT key FROM achievements WHERE guild=? AND user=?", (guild, user))}
    result = []
    for item in load("achievements.json"):
        done = item["key"] in have
        # прогресс полученных ачивок не пересчитывается: он всегда равен цели
        value = item["goal"] if done else _value(item["kind"], guild, user)
        if not done and value >= item["goal"]:
            with _db.db:
                _db.db.execute("INSERT OR IGNORE INTO achievements VALUES(?,?,?)", (guild, user, item["key"]))
            done = True
        result.append((item, min(value, item["goal"]), done))
    return result
