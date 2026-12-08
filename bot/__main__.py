# -*- coding: utf-8 -*-
"""Демо-бот «AI-поиск запчастей»: eBay + AI-отбор + генерация рекламных текстов."""
import logging
import os

from telegram import (
    InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, Update,
)
from telegram.ext import (
    ApplicationBuilder, CallbackQueryHandler, CommandHandler, ContextTypes,
    MessageHandler, filters,
)

from . import ai, ebay

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Категория → поисковый запрос eBay (EN даёт лучшее покрытие зарубежных лотов)
CATEGORIES = {
    "🚗 Авто в разбор": "salvage car for parts repairable",
    "🔩 Передний ноускат": "front clip nose cut",
    "🛞 Комплект колёс": "set of wheels rims oem",
    "💺 Салон и сиденья": "interior seats leather complete",
    "⚙️ Двигатель и АКПП": "engine transmission complete",
}

MAIN_KEYBOARD = ReplyKeyboardMarkup(
    [[k] for k in CATEGORIES] + [["❓ Помощь"]], resize_keyboard=True
)

# Состояние пользователя: category → (keywords, offset, shown_ids)
_state: dict[int, dict] = {}
# Последняя выдача: user → [Listing] для выбора по номеру
_last_results: dict[int, list] = {}
# Выбранный лот для перегенерации стиля
_pending: dict[int, object] = {}

HELP = (
    "Я ищу автомобили и запчасти на зарубежных площадках (демо: eBay), отбираю "
    "лучшие варианты AI и пишу готовые рекламные тексты.\n\n"
    "1. Выбери категорию.\n"
    "2. Получишь 10 лучших объявлений — «🔁 Искать ещё» без повторений.\n"
    "3. Нажми кнопку с номером объявления (1–10) под выдачей — составлю рекламный текст в выбранном стиле.\n"
    "4. «🔄 Другой стиль» — перепишу текст иначе, характеристики сохраню."
)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🔎 AI-поиск автозапчастей\n\nВыбери категорию — найду и отберу лучшие лоты.",
        reply_markup=MAIN_KEYBOARD,
    )


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(HELP)


def _fmt_listing(i: int, l: ebay.Listing) -> str:
    score = l.raw.get("ai_score")
    tag = f" · AI {score:.0f}/10" if score else ""
    return (
        f"<b>{i}. {l.title}</b>\n"
        f"💰 ${l.price:.0f} {l.currency} · {l.condition or 'б/у'} · 📍{l.location}{tag}\n"
        f"🔗 <a href=\"{l.url}\">открыть</a>"
    )


def _results_keyboard(n: int) -> InlineKeyboardMarkup:
    """Кнопки выбора лота прямо под выдачей: 1..n и «Искать ещё»."""
    row = [InlineKeyboardButton(str(i + 1), callback_data=f"lot:{i + 1}")
           for i in range(min(n, 5))]
    rows = [row]
    if n > 5:
        rows.append([InlineKeyboardButton(str(i + 1), callback_data=f"lot:{i + 1}")
                     for i in range(5, n)])
    rows.append([InlineKeyboardButton("🔁 Искать ещё", callback_data="more")])
    return InlineKeyboardMarkup(rows)


async def _run_search(message, context, user_id: int, st: dict):
    """Поиск и отправка выдачи. Работает и из обычного сообщения, и из callback."""
    # Ищем с запасом, чтобы отсеять уже показанные
    found = []
    offset = st["offset"]
    while len(found) < 10 and offset < 300:
        batch = ebay.search(st["keywords"], limit=25, offset=offset)
        if not batch:
            break
        offset += len(batch)
        for l in batch:
            if l.item_id not in st["shown"]:
                st["shown"].add(l.item_id)
                found.append(l)
    st["offset"] = offset

    if not found:
        await message.reply_text("Новых объявлений не найдено. Попробуй позже или смени категорию.")
        return

    top = ai.score_listings(found)
    _last_results[user_id] = top
    text = "\n\n".join(_fmt_listing(i + 1, l) for i, l in enumerate(top))
    kb = ReplyKeyboardMarkup([["🔁 Искать ещё", "❓ Помощь"]], resize_keyboard=True)
    await message.reply_text(
        f"🏆 Топ-{len(top)} по версии AI:\n\n{text}\n\nНажми номер под сообщением или введи 1–{len(top)} — сделаю рекламный текст.",
        reply_markup=kb, parse_mode="HTML", disable_web_page_preview=True,
    )
    bot = getattr(context, "bot", None)
    chat_id = getattr(message, "chat_id", None)
    if bot is not None and chat_id is not None:
        await bot.send_message(
            chat_id=chat_id,
            text="⬇️ Выбери лот:",
            reply_markup=_results_keyboard(len(top)),
        )


async def _send_results(update: Update, context: ContextTypes.DEFAULT_TYPE, user_id: int, st: dict):
    await _run_search(update.message, context, user_id, st)


async def _send_ad_to(message, user_id: int, listing, style: str):
    listing._style = style
    _pending[user_id] = listing
    ad = ai.generate_ad(listing, style)
    kb = ReplyKeyboardMarkup([["🔄 Другой стиль", "🔁 Искать ещё"], ["🏠 Категории"]], resize_keyboard=True)
    await message.reply_text(ad, reply_markup=kb, disable_web_page_preview=True)


async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    data = query.data or ""

    if data == "more":
        st = _state.get(user_id)
        if not st or not st.get("keywords"):
            await query.message.reply_text("Сначала выбери категорию.", reply_markup=MAIN_KEYBOARD)
            return
        await _run_search(query.message, context, user_id, st)
        return

    if data.startswith("lot:"):
        n = int(data.split(":", 1)[1])
        results = _last_results.get(user_id, [])
        if 1 <= n <= len(results):
            await _send_ad_to(query.message, user_id, results[n - 1], "1")
        else:
            await query.message.reply_text("Список устарел — запроси выдачу заново.")


async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    text = (update.message.text or "").strip()

    if text == "❓ Помощь":
        await update.message.reply_text(HELP)
        return

    if text == "🏠 Категории":
        await update.message.reply_text("Выбери категорию:", reply_markup=MAIN_KEYBOARD)
        return

    if text == "🔄 Другой стиль":
        l = _pending.get(user_id)
        if not l:
            await update.message.reply_text("Сначала выбери объявление по номеру.")
            return
        nxt = str((int(getattr(l, "_style", "1")) % 3) + 1)
        await _send_ad(update, user_id, l, nxt)
        return

    if text in CATEGORIES:
        st = _state.setdefault(user_id, {"shown": set(), "offset": 0})
        st.update(keywords=CATEGORIES[text], offset=0, shown=set())
        _state[user_id] = st
        await update.message.reply_text(f"Ищу: {text}…")
        await _send_results(update, context, user_id, st)
        return

    if text == "🔁 Искать ещё":
        st = _state.get(user_id)
        if not st or not st.get("keywords"):
            await update.message.reply_text("Сначала выбери категорию.", reply_markup=MAIN_KEYBOARD)
            return
        await _send_results(update, context, user_id, st)
        return

    # Выбор объявления по номеру
    if text.isdigit():
        results = _last_results.get(user_id, [])
        n = int(text)
        if 1 <= n <= len(results):
            await _send_ad(update, user_id, results[n - 1], "1")
        else:
            await update.message.reply_text(f"Введи номер от 1 до {len(results)}.")
        return

    await update.message.reply_text("Выбери категорию или введи номер объявления.", reply_markup=MAIN_KEYBOARD)


async def _send_ad(update: Update, user_id: int, listing, style: str):
    await _send_ad_to(update.message, user_id, listing, style)


async def categories(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Выбери категорию:", reply_markup=MAIN_KEYBOARD)


def main():
    app = ApplicationBuilder().token(os.environ["TELEGRAM_BOT_TOKEN"]).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("categories", categories))
    app.add_handler(CallbackQueryHandler(callback_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, message_handler))
    app.run_polling()


if __name__ == "__main__":
    main()
