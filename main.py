# main.py
import logging
from datetime import datetime, date, timedelta, time as dt_time
from html import escape

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    Defaults,
    ContextTypes,
)
from telegram.request import HTTPXRequest

import config
import database as db

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)

# 🔴 УКАЖИ СВОЙ ПРОКСИ (нужен для работы из России)
# Примеры: socks5://127.0.0.1:10808 (v2rayN / Hiddify / SSH-туннель)
#          http://127.0.0.1:8080   (HTTP-прокси)
PROXY_URL = "socks5://127.0.0.1:10808"

# Время отправки напоминаний (UTC). 10:00 UTC = 13:00 МСК
REMINDER_HOUR_UTC = 10
REMINDER_MINUTE_UTC = 0


# ---------- Клавиатуры ----------
def format_date(date_obj) -> str:
    weekdays = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
    return f"{weekdays[date_obj.weekday()]}, {date_obj.strftime('%d.%m.%Y')}"


def get_main_menu_keyboard() -> InlineKeyboardMarkup:
    keyboard = [
        [InlineKeyboardButton("📅 Записаться", callback_data="menu:signup")],
        [InlineKeyboardButton("✏️ Мои записи", callback_data="menu:my_enrollments")],
        [InlineKeyboardButton("📋 Список участников", callback_data="menu:list")],
    ]
    return InlineKeyboardMarkup(keyboard)


def get_dates_keyboard() -> InlineKeyboardMarkup:
    dates = db.get_upcoming_dates(weeks=4)
    keyboard = []
    for d in dates:
        count = db.count_for_date(str(d))
        status = "🔴 Полн." if count >= config.MAX_PER_DAY else f"({count}/{config.MAX_PER_DAY})"
        label = f"{format_date(d)} {status}"
        keyboard.append([InlineKeyboardButton(label, callback_data=f"date:{d.isoformat()}")])
    keyboard.append([InlineKeyboardButton("⬅️ Назад", callback_data="back:main")])
    return InlineKeyboardMarkup(keyboard)


def get_my_enrollments_keyboard(user_id: int) -> InlineKeyboardMarkup:
    enrollments = db.get_user_enrollments(user_id)
    keyboard = []
    for rec in enrollments:
        d = datetime.strptime(rec["training_date"], "%Y-%m-%d").date()
        name = rec["full_name"] or rec["username"] or "Без имени"
        label = f"{format_date(d)} — {name}"
        keyboard.append([
            InlineKeyboardButton(
                text=f"✖️ Отменить: {label}",
                callback_data=f"cancel:{rec['id']}",
            )
        ])
    keyboard.append([InlineKeyboardButton("⬅️ Назад", callback_data="back:main")])
    return InlineKeyboardMarkup(keyboard)


# ---------- Команды ----------
async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        f"👋 Привет, {escape(update.effective_user.first_name or 'друг')}!\n\n"
        f"Добро пожаловать в бот записи на тренировки.\n\n"
        f"👥 Группа: <b>{config.GROUP_NAME}</b>\n"
        f"📆 Дни: Пн / Ср / Пт в <b>{config.TRAINING_TIME}</b>\n"
        f"👥 Максимум {config.MAX_PER_DAY} человек на занятие\n\n"
        f"Выбери действие:",
        reply_markup=get_main_menu_keyboard(),
    )


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "🆘 <b>Справка</b>\n\n"
        "/start — главное меню\n"
        "/help — эта справка\n"
        "/cancel — отменить текущее действие\n\n"
        "1. Нажми «Записаться» и выбери дату.\n"
        "2. В меню «Мои записи» можно отменить запись.\n"
        "3. «Список участников» покажет всех записавшихся.\n\n"
        "🔔 За день до тренировки бот пришлёт напоминание.",
        reply_markup=get_main_menu_keyboard(),
    )


async def cmd_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    context.user_data.clear()
    await update.message.reply_text(
        "Действие отменено.",
        reply_markup=get_main_menu_keyboard(),
    )


# ---------- Callback-обработчики ----------
async def back_to_main(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    await query.edit_message_text(
        "Выбери действие:",
        reply_markup=get_main_menu_keyboard(),
    )


async def menu_signup(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    await query.edit_message_text(
        "📅 Выбери дату тренировки (запись на месяц вперёд):",
        reply_markup=get_dates_keyboard(),
    )


async def menu_my_enrollments(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    enrollments = db.get_user_enrollments(user_id)

    if not enrollments:
        await query.edit_message_text(
            "😕 У тебя пока нет записей.",
            reply_markup=get_main_menu_keyboard(),
        )
        return

    text = "🔖 <b>Твои записи:</b>\n\n"
    for rec in enrollments:
        d = datetime.strptime(rec["training_date"], "%Y-%m-%d").date()
        text += f"• {format_date(d)} — {config.GROUP_NAME}\n"
    text += "\n👇 Нажми на запись, чтобы отменить её."

    await query.edit_message_text(
        text,
        reply_markup=get_my_enrollments_keyboard(user_id),
    )


async def menu_list(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    enrollments = db.get_all_enrollments()

    if not enrollments:
        await query.edit_message_text(
            "Список пока пуст. Записывайся первым!",
            reply_markup=get_main_menu_keyboard(),
        )
        return

    text = "📋 <b>Общий список записавшихся:</b>\n\n"
    current_date = None
    for rec in enrollments:
        d = rec["training_date"]
        if d != current_date:
            date_obj = datetime.strptime(d, "%Y-%m-%d").date()
            text += f"————— {format_date(date_obj)} —————\n"
            current_date = d
        name = escape(rec["full_name"] or rec["username"] or "Без имени")
        text += f"• {name}\n"

    await query.edit_message_text(
        text,
        reply_markup=get_main_menu_keyboard(),
    )


async def process_date(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()

    date_str = query.data.split(":", 1)[1]
    date_obj = datetime.strptime(date_str, "%Y-%m-%d").date()

    if date_obj < datetime.now().date():
        await query.edit_message_text(
            "⚠️ Эта дата уже прошла. Выбери другую.",
            reply_markup=get_dates_keyboard(),
        )
        return

    if db.count_for_date(date_str) >= config.MAX_PER_DAY:
        await query.edit_message_text(
            "🔴 На эту дату мест больше нет. Выбери другую.",
            reply_markup=get_dates_keyboard(),
        )
        return

    user = query.from_user
    ok, reason = db.enroll_user(user.id, user.username, user.full_name, date_str)

    if ok:
        await query.edit_message_text(
            f"✅ Ты записан!\n\n"
            f"📅 Дата: <b>{format_date(date_obj)}</b>\n"
            f"🕕 Время: <b>{config.TRAINING_TIME}</b>\n"
            f"👥 Группа: <b>{config.GROUP_NAME}</b>\n\n"
            f"Спасибо! До встречи на тренировке 💪",
            reply_markup=get_main_menu_keyboard(),
        )
    else:
        messages = {
            "already": "⚠️ Ты уже записан на эту дату.",
            "day_full": "🔴 На эту дату мест больше нет.",
            "user_limit": (
                f"⚠️ Лимит: у тебя уже есть "
                f"{config.MAX_PER_USER} записей на эту дату."
            ),
            "past": "⚠️ Эта дата уже прошла.",
        }
        await query.edit_message_text(
            messages.get(reason, "⚠️ Не удалось записаться. Попробуй ещё раз."),
            reply_markup=get_dates_keyboard(),
        )


async def process_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()

    record_id = int(query.data.split(":", 1)[1])
    if db.cancel_enrollment(record_id):
        await query.edit_message_text(
            "✖️ Запись отменена.",
            reply_markup=get_main_menu_keyboard(),
        )
    else:
        await query.edit_message_text(
            "⚠️ Запись не найдена. Возможно, она уже отменена.",
            reply_markup=get_main_menu_keyboard(),
        )


# ---------- Напоминания ----------
async def send_reminders(context: ContextTypes.DEFAULT_TYPE) -> None:
    """Отправляет напоминания всем, кто записан на завтрашнюю тренировку."""
    tomorrow = date.today() + timedelta(days=1)

    # Проверяем, что завтра — день тренировки (Пн/Ср/Пт)
    if tomorrow.weekday() not in config.TRAINING_WEEKDAYS:
        logging.info("Напоминания: завтра нет тренировки, пропускаем.")
        return

    tomorrow_str = tomorrow.strftime("%Y-%m-%d")
    enrollments = db.get_enrollments_by_date(tomorrow_str)

    if not enrollments:
        logging.info(f"Напоминания: на {tomorrow_str} никто не записан.")
        return

    weekdays = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
    date_label = f"{weekdays[tomorrow.weekday()]}, {tomorrow.strftime('%d.%m')}"

    text = (
        f"🔔 <b>Напоминание о тренировке</b>\n\n"
        f"📅 Завтра: <b>{date_label}</b>\n"
        f"🕕 Время: <b>{config.TRAINING_TIME}</b>\n"
        f"👥 Группа: <b>{config.GROUP_NAME}</b>\n\n"
        f"Не забудь форму и хорошее настроение! 💪"
    )

    sent = 0
    for rec in enrollments:
        try:
            await context.bot.send_message(
                chat_id=rec["user_id"],
                text=text,
            )
            sent += 1
        except Exception as e:
            logging.warning(
                f"Не удалось отправить напоминание user_id={rec['user_id']}: {e}"
            )

    logging.info(f"Напоминания отправлены: {sent} из {len(enrollments)}")


# ---------- Запуск ----------
def main() -> None:
    db.init_db()

    request = HTTPXRequest(
        proxy=PROXY_URL,
        connect_timeout=30,
        read_timeout=30,
        write_timeout=30,
    )

    defaults = Defaults(parse_mode=ParseMode.HTML)

    application = (
        Application.builder()
        .token(config.BOT_TOKEN)
        .defaults(defaults)
        .request(request)
        .build()
    )

    application.add_handler(CommandHandler("start", cmd_start))
    application.add_handler(CommandHandler("help", cmd_help))
    application.add_handler(CommandHandler("cancel", cmd_cancel))

    application.add_handler(CallbackQueryHandler(back_to_main, pattern=r"^back:main$"))
    application.add_handler(CallbackQueryHandler(menu_signup, pattern=r"^menu:signup$"))
    application.add_handler(CallbackQueryHandler(menu_my_enrollments, pattern=r"^menu:my_enrollments$"))
    application.add_handler(CallbackQueryHandler(menu_list, pattern=r"^menu:list$"))
    application.add_handler(CallbackQueryHandler(process_date, pattern=r"^date:"))
    application.add_handler(CallbackQueryHandler(process_cancel, pattern=r"^cancel:"))

    # --- Планировщик напоминаний ---
    # Если job_queue недоступен — значит, не установлен пакет [job-queue].
    if application.job_queue is None:
        logging.warning(
            "JobQueue недоступен! Установи: pip install \"python-telegram-bot[job-queue]\""
        )
    else:
        application.job_queue.run_daily(
            send_reminders,
            time=dt_time(hour=REMINDER_HOUR_UTC, minute=REMINDER_MINUTE_UTC),
            days=(0, 1, 2, 3, 4, 5, 6),  # проверка дня тренировки внутри функции
            name="daily_reminder",
        )
        logging.info(
            f"Напоминания запланированы на "
            f"{REMINDER_HOUR_UTC:02d}:{REMINDER_MINUTE_UTC:02d} UTC "
            f"({REMINDER_HOUR_UTC + 3:02d}:{REMINDER_MINUTE_UTC:02d} МСК)"
        )

    logging.info("Бот запущен!")
    application.run_polling(allowed_updates=["message", "callback_query"])


if __name__ == "__main__":
    main()