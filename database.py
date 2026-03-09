import aiosqlite
import json
from datetime import date

DB_PATH = "accountability.db"

async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                first_name TEXT,
                registered_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS plans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                date TEXT,
                study_plan TEXT,
                sport_plan TEXT,
                self_plan TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_id, date)
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                date TEXT,
                study_report TEXT,
                sport_report TEXT,
                self_report TEXT,
                photo_file_id TEXT,
                is_honest INTEGER DEFAULT 1,
                ai_verdict TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_id, date)
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS reminders (
                user_id INTEGER,
                date TEXT,
                morning_done INTEGER DEFAULT 0,
                evening_done INTEGER DEFAULT 0,
                PRIMARY KEY (user_id, date)
            )
        """)
        await db.commit()

async def save_user(user_id: int, username: str, first_name: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR IGNORE INTO users (user_id, username, first_name) VALUES (?, ?, ?)",
            (user_id, username, first_name)
        )
        await db.commit()

async def save_plan(user_id: int, study: str, sport: str, self_dev: str):
    today = date.today().isoformat()
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            INSERT OR REPLACE INTO plans (user_id, date, study_plan, sport_plan, self_plan)
            VALUES (?, ?, ?, ?, ?)
        """, (user_id, today, study, sport, self_dev))
        await db.execute("""
            INSERT OR REPLACE INTO reminders (user_id, date, morning_done)
            VALUES (?, ?, 1)
        """, (user_id, today))
        await db.commit()

async def save_report(user_id: int, study: str, sport: str, self_dev: str, photo_id: str, honest: bool):
    today = date.today().isoformat()
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            INSERT OR REPLACE INTO reports 
            (user_id, date, study_report, sport_report, self_report, photo_file_id, is_honest)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (user_id, today, study, sport, self_dev, photo_id, 1 if honest else 0))
        await db.execute("""
            INSERT OR REPLACE INTO reminders (user_id, date, morning_done, evening_done)
            VALUES (?, ?, 
                COALESCE((SELECT morning_done FROM reminders WHERE user_id=? AND date=?), 0),
                1)
        """, (user_id, today, user_id, today))
        await db.commit()

async def has_plan_today(user_id: int) -> bool:
    today = date.today().isoformat()
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT morning_done FROM reminders WHERE user_id=? AND date=?",
            (user_id, today)
        ) as cursor:
            row = await cursor.fetchone()
            return bool(row and row[0])

async def has_report_today(user_id: int) -> bool:
    today = date.today().isoformat()
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT evening_done FROM reminders WHERE user_id=? AND date=?",
            (user_id, today)
        ) as cursor:
            row = await cursor.fetchone()
            return bool(row and row[0])

async def get_monthly_reports(user_id: int):
    from datetime import date
    month = date.today().strftime("%Y-%m")
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("""
            SELECT p.date, p.study_plan, p.sport_plan, p.self_plan,
                   r.study_report, r.sport_report, r.self_report, r.is_honest
            FROM plans p
            LEFT JOIN reports r ON p.user_id = r.user_id AND p.date = r.date
            WHERE p.user_id = ? AND p.date LIKE ?
            ORDER BY p.date
        """, (user_id, f"{month}%")) as cursor:
            return await cursor.fetchall()

async def get_all_users():
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT user_id, first_name FROM users") as cursor:
            return await cursor.fetchall()
