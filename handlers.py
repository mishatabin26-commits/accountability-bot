from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.filters import CommandStart, Command

import database as db
from config import USER_IDS

router = Router()

# ── Состояния FSM ──────────────────────────────────────────────

class PlanStates(StatesGroup):
    waiting_study  = State()
    waiting_sport  = State()
    waiting_self   = State()

class ReportStates(StatesGroup):
    waiting_study  = State()
    waiting_sport  = State()
    waiting_self   = State()
    waiting_photo  = State()
    waiting_honest = State()

# ── Клавиатуры ─────────────────────────────────────────────────

def yes_no_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✅ Да, всё правда", callback_data="honest_yes"),
        InlineKeyboardButton(text="❌ Нет, схалтурил", callback_data="honest_no"),
    ]])

def start_plan_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="📋 Заполнить план", callback_data="start_plan")
    ]])

def start_report_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="📝 Заполнить отчёт", callback_data="start_report")
    ]])

# ── /start ─────────────────────────────────────────────────────

@router.message(CommandStart())
async def cmd_start(message: Message):
    await db.save_user(
        message.from_user.id,
        message.from_user.username or "",
        message.from_user.first_name or ""
    )
    await message.answer(
        f"👋 Привет, {message.from_user.first_name}!\n\n"
        "Я твой личный контролёр. Каждый день:\n"
        "🌅 <b>Утром</b> — спрошу план на день\n"
        "🌆 <b>Вечером</b> — потребую отчёт + фото\n"
        "📊 <b>В конце месяца</b> — AI проверит твою честность\n\n"
        "Если не ответишь — буду <b>очень настойчив</b> 😈\n\n"
        "Команды:\n"
        "/plan — заполнить план вручную\n"
        "/report — заполнить отчёт вручную\n"
        "/stats — моя статистика\n"
        "/analysis — AI-анализ за месяц",
        parse_mode="HTML"
    )

# ── ПЛАН ───────────────────────────────────────────────────────

@router.message(Command("plan"))
async def cmd_plan(message: Message, state: FSMContext):
    await start_plan_flow(message, state)

@router.callback_query(F.data == "start_plan")
async def cb_start_plan(callback: CallbackQuery, state: FSMContext):
    await callback.message.answer(
        "📚 *УЧЁБА*\nЧто планируешь сделать по учёбе сегодня?\n_(напиши подробно)_",
        parse_mode="Markdown"
    )
    await state.set_state(PlanStates.waiting_study)
    await callback.answer()

async def start_plan_flow(message: Message, state: FSMContext):
    if await db.has_plan_today(message.from_user.id):
        await message.answer("✅ План на сегодня уже заполнен! Увидимся вечером 🌆")
        return
    await message.answer(
        "📚 *УЧЁБА*\nЧто планируешь сделать по учёбе сегодня?\n_(напиши подробно)_",
        parse_mode="Markdown"
    )
    await state.set_state(PlanStates.waiting_study)

@router.message(PlanStates.waiting_study)
async def plan_study(message: Message, state: FSMContext):
    await state.update_data(study=message.text)
    await message.answer(
        "💪 *СПОРТ*\nКакая физическая активность запланирована?\n_(тренировка, пробежка, растяжка и т.д.)_",
        parse_mode="Markdown"
    )
    await state.set_state(PlanStates.waiting_sport)

@router.message(PlanStates.waiting_sport)
async def plan_sport(message: Message, state: FSMContext):
    await state.update_data(sport=message.text)
    await message.answer(
        "🧘 *САМОРАЗВИТИЕ*\nЧто планируешь для саморазвития?\n_(книга, подкаст, медитация, навык и т.д.)_",
        parse_mode="Markdown"
    )
    await state.set_state(PlanStates.waiting_self)

@router.message(PlanStates.waiting_self)
async def plan_self(message: Message, state: FSMContext):
    data = await state.get_data()
    await state.clear()

    study  = data.get("study", "")
    sport  = data.get("sport", "")
    self_d = message.text

    await db.save_plan(message.from_user.id, study, sport, self_d)

    await message.answer(
        "✅ *План принят! Отличный настрой!*\n\n"
        f"📚 Учёба: {study}\n"
        f"💪 Спорт: {sport}\n"
        f"🧘 Саморазвитие: {self_d}\n\n"
        "⏰ Жду тебя вечером с отчётом. Не подведи! 💪",
        parse_mode="Markdown"
    )

# ── ОТЧЁТ ──────────────────────────────────────────────────────

@router.message(Command("report"))
async def cmd_report(message: Message, state: FSMContext):
    await start_report_flow(message, state)

@router.callback_query(F.data == "start_report")
async def cb_start_report(callback: CallbackQuery, state: FSMContext):
    await start_report_flow(callback.message, state, user_id=callback.from_user.id)
    await callback.answer()

async def start_report_flow(message: Message, state: FSMContext, user_id: int = None):
    uid = user_id or message.from_user.id
    if not await db.has_plan_today(uid):
        await message.answer("⚠️ Сначала нужно заполнить утренний план! Напиши /plan")
        return
    if await db.has_report_today(uid):
        await message.answer("✅ Отчёт на сегодня уже сдан! Молодец, до завтра 🌅")
        return
    await message.answer(
        "📝 Время отчёта!\n\n"
        "📚 *УЧЁБА* — Что реально сделал?\n_(опиши подробно что изучил/сделал)_",
        parse_mode="Markdown"
    )
    await state.set_state(ReportStates.waiting_study)

@router.message(ReportStates.waiting_study)
async def report_study(message: Message, state: FSMContext):
    await state.update_data(study=message.text)
    await message.answer(
        "💪 *СПОРТ* — Что реально сделал?\n_(опиши тренировку, километры, упражнения)_",
        parse_mode="Markdown"
    )
    await state.set_state(ReportStates.waiting_sport)

@router.message(ReportStates.waiting_sport)
async def report_sport(message: Message, state: FSMContext):
    await state.update_data(sport=message.text)
    await message.answer(
        "🧘 *САМОРАЗВИТИЕ* — Что реально сделал?",
        parse_mode="Markdown"
    )
    await state.set_state(ReportStates.waiting_self)

@router.message(ReportStates.waiting_self)
async def report_self(message: Message, state: FSMContext):
    await state.update_data(self_dev=message.text)
    await message.answer(
        "📸 *ФОТООТЧЁТ*\n\nПришли фото или видео как доказательство!\n"
        "_(скриншот прогресса, фото с тренировки, страница книги и т.д.)_",
        parse_mode="Markdown"
    )
    await state.set_state(ReportStates.waiting_photo)

@router.message(ReportStates.waiting_photo, F.photo | F.video | F.document)
async def report_photo(message: Message, state: FSMContext):
    if message.photo:
        file_id = message.photo[-1].file_id
    elif message.video:
        file_id = message.video.file_id
    else:
        file_id = message.document.file_id

    await state.update_data(photo_id=file_id)
    await message.answer(
        "🎯 *ПОСЛЕДНИЙ ВОПРОС*\n\n"
        "Клянёшься, что всё написанное выше — правда?\n"
        "Помни: в конце месяца AI проанализирует все твои отчёты на противоречия.\n"
        "Если поймаю на лжи — последствия будут 😈",
        parse_mode="Markdown",
        reply_markup=yes_no_keyboard()
    )
    await state.set_state(ReportStates.waiting_honest)

@router.message(ReportStates.waiting_photo)
async def report_photo_text(message: Message):
    await message.answer("📸 Нужно фото или видео! Просто прикрепи файл к сообщению.")

@router.callback_query(F.data.in_({"honest_yes", "honest_no"}), ReportStates.waiting_honest)
async def report_honest(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    await state.clear()

    honest = callback.data == "honest_yes"

    await db.save_report(
        callback.from_user.id,
        data.get("study", ""),
        data.get("sport", ""),
        data.get("self_dev", ""),
        data.get("photo_id", ""),
        honest
    )

    if honest:
        await callback.message.answer(
            "🏆 *Отчёт принят! Молодец!*\n\n"
            "Держишь слово — это главное. До завтра! 💪\n"
            "Не забудь: в 8:00 жду новый план.",
            parse_mode="Markdown"
        )
    else:
        await callback.message.answer(
            "😔 Спасибо за честность.\n\n"
            "Признать это тоже требует смелости. Завтра — лучше!\n"
            "Разберём что пошло не так и исправим 💪",
            parse_mode="Markdown"
        )
    await callback.answer()

# ── СТАТИСТИКА ─────────────────────────────────────────────────

@router.message(Command("stats"))
async def cmd_stats(message: Message):
    reports = await db.get_monthly_reports(message.from_user.id)
    if not reports:
        await message.answer("📊 Пока нет данных за этот месяц. Начни с /plan!")
        return

    total     = len(reports)
    with_rep  = sum(1 for r in reports if r[4] is not None)
    honest    = sum(1 for r in reports if r[7] == 1)
    study_ok  = sum(1 for r in reports if r[4])
    sport_ok  = sum(1 for r in reports if r[5])

    from datetime import date
    import calendar
    days_in_month = calendar.monthrange(date.today().year, date.today().month)[1]
    streak = 0
    for r in reversed(reports):
        if r[4]: streak += 1
        else: break

    await message.answer(
        f"📊 *Статистика за {date.today().strftime('%B %Y')}*\n\n"
        f"📅 Планов заполнено: {total}/{date.today().day}\n"
        f"📝 Отчётов сдано: {with_rep}/{total}\n"
        f"📚 Учёба выполнена: {study_ok}/{with_rep}\n"
        f"💪 Спорт выполнен: {sport_ok}/{with_rep}\n"
        f"✅ Честных отчётов: {honest}/{with_rep}\n"
        f"🔥 Текущий стрик: {streak} дней",
        parse_mode="Markdown"
    )

# ── AI АНАЛИЗ ──────────────────────────────────────────────────

@router.message(Command("analysis"))
async def cmd_analysis(message: Message):
    from config import ANTHROPIC_API_KEY
    if not ANTHROPIC_API_KEY or ANTHROPIC_API_KEY == "ВСТАВЬ_КЛЮЧ_ИЛИ_ОСТАВЬ_ПУСТЫМ":
        await message.answer("⚠️ AI-анализ не настроен. Добавь ANTHROPIC_API_KEY в config.py")
        return

    reports = await db.get_monthly_reports(message.from_user.id)
    if len(reports) < 5:
        await message.answer("📊 Нужно минимум 5 дней данных для анализа.")
        return

    await message.answer("🤖 Анализирую твои отчёты... (займёт 10-15 секунд)")

    report_text = "\n".join([
        f"День {r[0]}: план учёба='{r[1]}', спорт='{r[2]}' | "
        f"отчёт учёба='{r[4] or 'нет'}', спорт='{r[5] or 'нет'}', честно={r[7]}"
        for r in reports
    ])

    import httpx
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": ANTHROPIC_API_KEY,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json"
            },
            json={
                "model": "claude-opus-4-6",
                "max_tokens": 1024,
                "messages": [{
                    "role": "user",
                    "content": (
                        "Ты — строгий но справедливый аналитик системы личной ответственности. "
                        "Проанализируй отчёты пользователя за месяц и определи:\n"
                        "1. Были ли попытки обмануть систему (сказал 'честно' но очевидно не выполнил)\n"
                        "2. Общая тенденция — прогресс или регресс?\n"
                        "3. Слабые места (что чаще всего не выполняется)\n"
                        "4. Вердикт: заслуживает похвалы или наказания?\n\n"
                        f"Данные:\n{report_text}\n\n"
                        "Отвечай строго, по делу, на русском языке. Не миндальничай."
                    )
                }]
            },
            timeout=30.0
        )
        result = resp.json()
        verdict = result["content"][0]["text"]

    await message.answer(
        f"🤖 *AI-ВЕРДИКТ ЗА МЕСЯЦ*\n\n{verdict}",
        parse_mode="Markdown"
    )
