# -*- coding: utf-8 -*-
"""
Bot: MillionDO23 Navigator
Features:
- Two-level menu: Main -> Materials (6 sections)
- Section texts with Teletype links + practice + CTA to channel
- SQLite users storage
- Admin stats (/stats) and broadcast to all users:
    • Text broadcast: /broadcast Ваш текст
    • Photo broadcast: ответьте командой /broadcast на сообщение с фото (опционально с подписью)
Requirements:
    pip install aiogram==3.4.1 aiosqlite==0.20.0
Run:
    python bot.py
"""

import asyncio
import logging
import os
from typing import Dict, List

import aiosqlite
from aiogram import Bot, Dispatcher, F, Router
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup, InlineKeyboardButton,
    InputMediaPhoto,
)

# ====== CONFIG ======
BOT_TOKEN = ""  # Provided by user
# Admin (set by user)
ADMIN_ID = int(os.environ.get("ADMIN_ID", "6258371389"))  # default to user's id

DB_PATH = "users.db"
CHANNEL_URL = "https://t.me/milliondo23"

# Teletype article links
TT_LINKS = {
    "mindset": "https://teletype.in/@milliondo23/fCRHmVW-2io",
    "discipline": "https://teletype.in/@milliondo23/PFHkKYRDPff",
    "focus": "https://teletype.in/@milliondo23/pSU2vMcwoce",
    "money": "https://teletype.in/@milliondo23/uuLmRFAq2Qq",
    "network": "https://teletype.in/@milliondo23/zyGiyETiqr5",
    "identity": "https://teletype.in/@milliondo23/7RyMLIifFSh",
}

# Section texts (title, body)
SECTIONS: Dict[str, Dict[str, str]] = {
    "discipline": {
        "title": "⚡ Дисциплина и привычки",
        "body": (
            "👉 Статья: {link}\n\n"
            "Практика:\n"
            "1) Один подъём и отбой (±15 минут) каждый день.\n"
            "2) Первые 90 минут — спорт/план/чтение (без отвлечений).\n"
            "3) Рабочие блоки 3×90 минут; вечером — 15 минут анализа.\n\n"
            "➡️ Полная база материалов: {ch}"
        ),
    },
    "mindset": {
        "title": "🧠 Мышление миллионеров",
        "body": (
            "👉 Статья: {link}\n\n"
            "Практика:\n"
            "1) Замечай «я не могу» → меняй на «как могу».\n"
            "2) Три альтернативных варианта для каждой задачи.\n"
            "3) Вечером фиксируй, где был создателем, а где жертвой.\n\n"
            "➡️ Больше разборов и практик: {ch}"
        ),
    },
    "focus": {
        "title": "🔋 Фокус и энергия",
        "body": (
            "👉 Статья: {link}\n\n"
            "Практика:\n"
            "1) Отключи лишние уведомления. Работай в одном окне.\n"
            "2) Блоки 50–90 минут + короткий перерыв.\n"
            "3) 10 минут тишины ежедневно. Раз в неделю — цифровой детокс.\n\n"
            "➡️ Ещё практики и протоколы: {ch}"
        ),
    },
    "money": {
        "title": "💰 Деньги и инвестиции",
        "body": (
            "👉 Статья: {link}\n\n"
            "Практика:\n"
            "1) Деление трат: потребление vs вложение.\n"
            "2) Мин. 20% дохода — в рост (активы/навыки/бизнес).\n"
            "3) Веди учёт: доход/расход/ROI.\n\n"
            "➡️ Разборы и чек-листы: {ch}"
        ),
    },
    "network": {
        "title": "🤝 Окружение и связи",
        "body": (
            "👉 Статья: {link}\n\n"
            "Практика:\n"
            "1) Список: кто даёт энергию, кто забирает.\n"
            "2) +1 сильный контакт в неделю. Сначала польза — потом просьбы.\n"
            "3) Минимизируй токсичное общение.\n\n"
            "➡️ Гайды по нетворкингу: {ch}"
        ),
    },
    "identity": {
        "title": "🔑 Самоидентичность и внутренний голос",
        "body": (
            "👉 Статья: {link}\n\n"
            "Практика:\n"
            "1) Каждый день фиксируй 3 действия создателя.\n"
            "2) Переписывай негативные мысли в рабочие формулировки.\n"
            "3) Раз в месяц — аудит процессов и систем.\n\n"
            "➡️ Ещё материалы: {ch}"
        ),
    },
}


# ====== Keyboards ======
def kb_main() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📚 Получить материалы", callback_data="materials")],
        [InlineKeyboardButton(text="🚀 Перейти в канал", url=CHANNEL_URL)],
    ])


def kb_sections() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🧠 Мышление", callback_data="sec:mindset")],
        [InlineKeyboardButton(text="⚡ Дисциплина", callback_data="sec:discipline")],
        [InlineKeyboardButton(text="🔋 Фокус и энергия", callback_data="sec:focus")],
        [InlineKeyboardButton(text="💰 Деньги и инвестиции", callback_data="sec:money")],
        [InlineKeyboardButton(text="🤝 Окружение", callback_data="sec:network")],
        [InlineKeyboardButton(text="🔑 Самоидентичность", callback_data="sec:identity")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="back")],
    ])




# ====== Storage ======
CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    first_name TEXT,
    username TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""

async def add_user(user_id: int, first_name: str, username: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(CREATE_TABLE_SQL)
        await db.execute(
            "INSERT OR IGNORE INTO users (user_id, first_name, username) VALUES (?, ?, ?)",
            (user_id, first_name, username)
        )
        await db.commit()

async def get_all_user_ids() -> List[int]:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(CREATE_TABLE_SQL)
        cur = await db.execute("SELECT user_id FROM users")
        rows = await cur.fetchall()
        return [r[0] for r in rows]

async def get_user_count() -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(CREATE_TABLE_SQL)
        cur = await db.execute("SELECT COUNT(*) FROM users")
        (count,) = await cur.fetchone()
        return int(count)


# ====== Handlers ======
router = Router()

WELCOME_TEXT = (
    "Привет.\n"
    "Когда-то я зарабатывал нестабильно: один месяц что-то было, другой — ноль.\n\n"
    "Перелом случился тогда, когда я системно начал изучать, как думают и действуют богатые люди.\n\n"
    "📌 Через полгода я вышел на стабильный доход 300 000₽ в месяц — не за счёт удачи, а благодаря дисциплине, новым привычкам и окружению.\n\n"
    "В этом боте собраны материалы, которые помогли мне пройти путь. Это не мотивация, а конкретные инструменты.\n\n"
    "Выбирай, что тебе нужно 👇"
)

@router.message(CommandStart())
async def cmd_start(message: Message):
    await add_user(message.from_user.id, message.from_user.first_name or "", message.from_user.username or "")
    await message.answer(WELCOME_TEXT, reply_markup=kb_main())

@router.message(Command("start"))
async def cmd_start_alias(message: Message):
    await cmd_start(message)

@router.callback_query(F.data == "materials")
async def cb_materials(callback: CallbackQuery):
    await add_user(callback.from_user.id, callback.from_user.first_name or "", callback.from_user.username or "")
    try:
        await callback.message.edit_text("Выбери раздел:", reply_markup=kb_sections())
    except TelegramBadRequest:
        pass
    await callback.answer()

@router.callback_query(F.data == "back")
async def cb_back(callback: CallbackQuery):
    try:
        await callback.message.edit_text(WELCOME_TEXT, reply_markup=kb_main())
    except TelegramBadRequest:
        pass
    await callback.answer()

@router.callback_query(F.data.startswith("sec:"))
async def cb_section(callback: CallbackQuery):
    key = callback.data.split(":")[1]
    sec = SECTIONS.get(key)
    if not sec:
        await callback.answer("Раздел в разработке", show_alert=True)
        return
    text = f"{sec['title']}\n\n" + sec["body"].format(link=TT_LINKS[key], ch=CHANNEL_URL)
    try:
        await callback.message.edit_text(text, reply_markup=kb_sections(), parse_mode=ParseMode.HTML)
    except TelegramBadRequest:
        pass
    await callback.answer()


# ====== Admin: /stats and /broadcast ======
def is_admin(message: Message) -> bool:
    return message.from_user and message.from_user.id == ADMIN_ID

@router.message(Command("stats"))
async def cmd_stats(message: Message):
    if not is_admin(message):
        return
    count = await get_user_count()
    await message.answer(f"Пользователей в боте: {count}")

@router.message(Command("broadcast"))
async def cmd_broadcast(message: Message, bot: Bot):
    if not is_admin(message):
        return
    user_ids = await get_all_user_ids()

    # If replying to a media message, detect media type and broadcast accordingly.
    if message.reply_to_message:
        r = message.reply_to_message
        caption = ""
        parts = message.text.split(maxsplit=1) if message.text else []
        if len(parts) > 1:
            caption = parts[1]

        sent = 0
        # Photo
        if r.photo:
            media_id = r.photo[-1].file_id
            for uid in user_ids:
                try:
                    await bot.send_photo(uid, photo=media_id, caption=caption, parse_mode=ParseMode.HTML)
                    sent += 1
                except Exception as e:
                    logging.warning(f"Broadcast photo to {uid} failed: {e}")
            await message.answer(f"Фото-рассылка завершена. Доставлено: {sent}/{len(user_ids)}")
            return

        # Video
        if r.video:
            media_id = r.video.file_id
            for uid in user_ids:
                try:
                    await bot.send_video(uid, video=media_id, caption=caption, parse_mode=ParseMode.HTML)
                    sent += 1
                except Exception as e:
                    logging.warning(f"Broadcast video to {uid} failed: {e}")
            await message.answer(f"Видео-рассылка завершена. Доставлено: {sent}/{len(user_ids)}")
            return

        # Document
        if r.document:
            media_id = r.document.file_id
            for uid in user_ids:
                try:
                    await bot.send_document(uid, document=media_id, caption=caption, parse_mode=ParseMode.HTML)
                    sent += 1
                except Exception as e:
                    logging.warning(f"Broadcast document to {uid} failed: {e}")
            await message.answer(f"Документ-рассылка завершена. Доставлено: {sent}/{len(user_ids)}")
            return

    # Mode 2: Text broadcast via /broadcast Your text
    parts = message.text.split(maxsplit=1) if message.text else []
    if len(parts) < 2:
        await message.answer(
            "Использование:\n"
            "• Текст: /broadcast ТЕКСТ\n"
            "• Фото/Видео/Документ: ответьте /broadcast на сообщение с медиа "
            "(подпись можно указать после команды)"
        )
        return
    text_msg = parts[1]
    sent = 0
    for uid in user_ids:
        try:
            await bot.send_message(uid, text_msg, disable_web_page_preview=True)
            sent += 1
        except Exception as e:
            logging.warning(f"Broadcast text to {uid} failed: {e}")
    await message.answer(f"Текстовая рассылка завершена. Доставлено: {sent}/{len(user_ids)}")



# ====== Runner ======
async def on_startup():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(CREATE_TABLE_SQL)
        await db.commit()

async def main():
    logging.basicConfig(level=logging.INFO)
    await on_startup()
    bot = Bot(BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher()
    dp.include_router(router)
    await dp.start_polling(bot)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        print("Bot stopped.")
