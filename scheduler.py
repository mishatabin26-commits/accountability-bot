from apscheduler.schedulers.asyncio import AsyncIOScheduler
from aiogram import Bot
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

import database as db
from config import USER_IDS, MORNING_HOUR, EVENING_HOUR, REMINDER_INTERVAL_MINUTES

MORNING_MESSAGES = [
    "🌅 Доброе утро! Время заполнить план на день. Нажми кнопку ниже 👇",
    "⏰ Уже {min} минут не отвечаешь. ПЛАН. СЕЙЧАС. 😤",
    "🔔 Эй! Бот ждёт твой план. Не заставляй его злиться 😠",
    "😡 ТЫ ЕЩЁ НЕ ЗАПОЛНИЛ ПЛАН?! Это саботаж!",
    "🚨 ВНИМАНИЕ! ПЛАН НЕ ЗАПОЛНЕН! Ты серьёзно собираешься так начать день?!",
    "💀 Последнее предупреждение. После этого начинаю отправлять сообщения каждые 5 минут.",
]

EVENING_MESSAGES = [
    "🌆 День подходит к концу. Время отчёта! Нажми кнопку ниже 👇",
    "📝 {min} минут прошло — отчёт не сдан. Что случилось? 🤔",
    "😒 Всё ещё нет отчёта. Напоминаю: фото тоже нужно.",
    "😤 ОТЧЁТ. СЕЙЧАС. Или буду напоминать каждые 5 минут.",
    "🚨 КРИТИЧЕСКОЕ НАПОМИНАНИЕ! Без отчёта день не считается выполненным!",
    "💢 Ладно. Ты сам это выбрал. Начинаю спам-режим 😈",
]

def make_plan_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="📋 Заполнить план", callback_data="start_plan")
    ]])

def make_report_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="📝 Заполнить отчёт", callback_data="start_report")
    ]])

def setup_scheduler(scheduler: AsyncIOScheduler, bot: Bot):
    # Утреннее сообщение
    scheduler.add_job(
        morning_ping, "cron",
        hour=MORNING_HOUR, minute=0,
        args=[bot]
    )
    # Вечернее сообщение
    scheduler.add_job(
        evening_ping, "cron",
        hour=EVENING_HOUR, minute=0,
        args=[bot]
    )
    # Проверка и напоминания каждые N минут
    scheduler.add_job(
        check_and_remind, "interval",
        minutes=REMINDER_INTERVAL_MINUTES,
        args=[bot]
    )
    # Месячный анализ (1-го числа в 10:00)
    scheduler.add_job(
        monthly_summary, "cron",
        day=1, hour=10, minute=0,
        args=[bot]
    )

async def morning_ping(bot: Bot):
    users = await db.get_all_users()
    for user_id, name in users:
        try:
            await bot.send_message(
                user_id,
                f"☀️ Доброе утро, {name}!\n\n{MORNING_MESSAGES[0]}",
                reply_markup=make_plan_keyboard()
            )
        except Exception as e:
            print(f"Не удалось отправить утреннее сообщение {user_id}: {e}")

async def evening_ping(bot: Bot):
    users = await db.get_all_users()
    for user_id, name in users:
        try:
            await bot.send_message(
                user_id,
                f"🌆 {name}, рабочий день окончен!\n\n{EVENING_MESSAGES[0]}",
                reply_markup=make_report_keyboard()
            )
        except Exception as e:
            print(f"Не удалось отправить вечернее сообщение {user_id}: {e}")

async def check_and_remind(bot: Bot):
    from datetime import datetime
    now = datetime.now()
    hour = now.hour

    users = await db.get_all_users()
    for user_id, name in users:
        try:
            # Утреннее напоминание (с 8 до 13)
            if MORNING_HOUR <= hour < 13:
                if not await db.has_plan_today(user_id):
                    mins_passed = (hour - MORNING_HOUR) * 60 + now.minute
                    idx = min(mins_passed // REMINDER_INTERVAL_MINUTES, len(MORNING_MESSAGES) - 1)
                    msg = MORNING_MESSAGES[idx].format(min=mins_passed)

                    # После 5-го напоминания — каждые 5 минут
                    if idx >= 5 and now.minute % 5 != 0:
                        continue

                    await bot.send_message(
                        user_id, f"⚡ {name}!\n\n{msg}",
                        reply_markup=make_plan_keyboard()
                    )

            # Вечернее напоминание (с 21 до 24)
            elif EVENING_HOUR <= hour < 24:
                if not await db.has_report_today(user_id):
                    mins_passed = (hour - EVENING_HOUR) * 60 + now.minute
                    idx = min(mins_passed // REMINDER_INTERVAL_MINUTES, len(EVENING_MESSAGES) - 1)
                    msg = EVENING_MESSAGES[idx].format(min=mins_passed)

                    if idx >= 5 and now.minute % 5 != 0:
                        continue

                    await bot.send_message(
                        user_id, f"🌙 {name}!\n\n{msg}",
                        reply_markup=make_report_keyboard()
                    )
        except Exception as e:
            print(f"Ошибка напоминания для {user_id}: {e}")

async def monthly_summary(bot: Bot):
    users = await db.get_all_users()
    for user_id, name in users:
        try:
            reports = await db.get_monthly_reports(user_id)
            total = len(reports)
            if total == 0:
                continue
            with_rep = sum(1 for r in reports if r[4] is not None)
            honest   = sum(1 for r in reports if r[7] == 1)
            dishonest_pct = round((1 - honest/max(with_rep,1)) * 100)

            verdict = ""
            if dishonest_pct > 30:
                verdict = "🚨 *ВНИМАНИЕ: Высокий процент нечестных отчётов!* Запускаю детальный AI-анализ..."
            elif dishonest_pct > 10:
                verdict = "⚠️ Есть подозрительные отчёты. Рекомендую честный разговор с собой."
            else:
                verdict = "✅ Отличная честность! Ты молодец."

            await bot.send_message(
                user_id,
                f"📅 *ИТОГИ МЕСЯЦА, {name}!*\n\n"
                f"📋 Планов: {total}\n"
                f"📝 Отчётов: {with_rep}\n"
                f"❌ Нечестных: {total - honest} ({dishonest_pct}%)\n\n"
                f"{verdict}\n\n"
                "Используй /analysis для полного AI-разбора 🤖",
                parse_mode="Markdown"
            )
        except Exception as e:
            print(f"Ошибка месячного отчёта для {user_id}: {e}")
