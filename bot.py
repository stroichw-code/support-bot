"""
Telegram-бот технічної підтримки для взуттєвого магазину
"""
import logging
import json
import os
from datetime import datetime
from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup
)
from telegram.ext import (
    Application, CommandHandler, MessageHandler, CallbackQueryHandler,
    ContextTypes, filters
)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
    handlers=[
        logging.FileHandler("bot.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# ─── Config ───────────────────────────────────────────────────────────────────
BOT_TOKEN = os.getenv("BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")
ADMIN_IDS = list(map(int, os.getenv("ADMIN_IDS", "123456789").split(",")))
FAQ_FILE = "faq.json"
TICKETS_FILE = "tickets.json"

# ─── Data helpers ─────────────────────────────────────────────────────────────

def load_faq() -> dict:
    if os.path.exists(FAQ_FILE):
        with open(FAQ_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

def load_tickets() -> list:
    if os.path.exists(TICKETS_FILE):
        with open(TICKETS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return []

def save_tickets(tickets: list):
    with open(TICKETS_FILE, "w", encoding="utf-8") as f:
        json.dump(tickets, f, ensure_ascii=False, indent=2)

def add_ticket(user_id: int, username: str, question: str, category: str) -> dict:
    tickets = load_tickets()
    ticket = {
        "id": len(tickets) + 1,
        "user_id": user_id,
        "username": username or "Невідомий",
        "question": question,
        "category": category,
        "status": "new",
        "created_at": datetime.now().isoformat(),
        "answer": None,
        "answered_at": None
    }
    tickets.append(ticket)
    save_tickets(tickets)
    return ticket

# ─── Keyboards ────────────────────────────────────────────────────────────────

def main_menu_keyboard():
    faq = load_faq()
    buttons = []
    for cat_key, cat_data in faq.items():
        buttons.append([InlineKeyboardButton(
            f"{cat_data['icon']} {cat_data['name']}",
            callback_data=f"cat:{cat_key}"
        )])
    buttons.append([InlineKeyboardButton("📝 Написати оператору", callback_data="new_ticket")])
    buttons.append([InlineKeyboardButton("📋 Мої звернення", callback_data="my_tickets")])
    return InlineKeyboardMarkup(buttons)

def category_keyboard(cat_key: str):
    faq = load_faq()
    cat = faq.get(cat_key, {})
    buttons = []
    for q_key, q_data in cat.get("questions", {}).items():
        buttons.append([InlineKeyboardButton(
            q_data["question"][:60],
            callback_data=f"faq:{cat_key}:{q_key}"
        )])
    buttons.append([InlineKeyboardButton("◀️ Назад", callback_data="main_menu")])
    buttons.append([InlineKeyboardButton("📝 Написати оператору", callback_data="new_ticket")])
    return InlineKeyboardMarkup(buttons)

def answer_keyboard(cat_key: str):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🔁 Ще запитання в цій темі", callback_data=f"cat:{cat_key}")],
        [InlineKeyboardButton("🏠 Головне меню", callback_data="main_menu")],
        [InlineKeyboardButton("📝 Написати оператору", callback_data="new_ticket")],
    ])

# ─── Handlers ─────────────────────────────────────────────────────────────────

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    text = (
        f"👋 Вітаємо, *{user.first_name}*!\n\n"
        "Це бот технічної підтримки взуттєвого магазину.\n"
        "Я допоможу вирішити питання з:\n"
        "• роботою ПК та периферії\n"
        "• програмою 1С / BAS\n"
        "• касовим обладнанням та принтерами\n\n"
        "Оберіть категорію або опишіть проблему ⬇️"
    )
    await update.message.reply_text(
        text,
        parse_mode="Markdown",
        reply_markup=main_menu_keyboard()
    )

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data

    if data == "main_menu":
        await query.edit_message_text(
            "🏠 *Головне меню*\n\nОберіть категорію питань:",
            parse_mode="Markdown",
            reply_markup=main_menu_keyboard()
        )

    elif data.startswith("cat:"):
        cat_key = data.split(":", 1)[1]
        faq = load_faq()
        cat = faq.get(cat_key)
        if not cat:
            await query.edit_message_text("❌ Категорію не знайдено.")
            return
        await query.edit_message_text(
            f"{cat['icon']} *{cat['name']}*\n\n{cat.get('description', 'Оберіть питання:')}\n",
            parse_mode="Markdown",
            reply_markup=category_keyboard(cat_key)
        )

    elif data.startswith("faq:"):
        _, cat_key, q_key = data.split(":", 2)
        faq = load_faq()
        question_data = faq.get(cat_key, {}).get("questions", {}).get(q_key)
        if not question_data:
            await query.edit_message_text("❌ Відповідь не знайдено.")
            return
        text = (
            f"❓ *{question_data['question']}*\n\n"
            f"✅ {question_data['answer']}"
        )
        if question_data.get("steps"):
            text += "\n\n*Кроки:*\n"
            for i, step in enumerate(question_data["steps"], 1):
                text += f"{i}. {step}\n"
        if question_data.get("note"):
            text += f"\n\n💡 *Примітка:* {question_data['note']}"
        await query.edit_message_text(
            text,
            parse_mode="Markdown",
            reply_markup=answer_keyboard(cat_key)
        )

    elif data == "new_ticket":
        context.user_data["waiting_ticket"] = True
        await query.edit_message_text(
            "📝 *Нове звернення до оператора*\n\n"
            "Опишіть вашу проблему докладно. "
            "Оператор відповість найближчим часом.\n\n"
            "Напишіть ваше повідомлення:",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("❌ Скасувати", callback_data="main_menu")]
            ])
        )

    elif data == "my_tickets":
        user_id = query.from_user.id
        tickets = [t for t in load_tickets() if t["user_id"] == user_id]
        if not tickets:
            text = "📋 *Мої звернення*\n\nУ вас ще немає звернень."
        else:
            text = "📋 *Мої звернення:*\n\n"
            for t in tickets[-5:]:
                status_icon = {"new": "🆕", "in_progress": "⏳", "closed": "✅"}.get(t["status"], "❓")
                text += f"{status_icon} *#{t['id']}* — {t['category']}\n"
                text += f"   {t['question'][:60]}...\n"
                if t.get("answer"):
                    text += f"   💬 Відповідь: {t['answer'][:80]}...\n"
                text += "\n"
        await query.edit_message_text(
            text,
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("🏠 Головне меню", callback_data="main_menu")]
            ])
        )

async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    text = update.message.text

    # Handle ticket input
    if context.user_data.get("waiting_ticket"):
        context.user_data["waiting_ticket"] = False
        ticket = add_ticket(
            user_id=user.id,
            username=user.username or user.first_name,
            question=text,
            category="Загальне"
        )
        await update.message.reply_text(
            f"✅ *Звернення #{ticket['id']} прийнято!*\n\n"
            f"Оператор розгляне ваш запит найближчим часом.\n"
            f"Ви можете переглянути статус у розділі «Мої звернення».",
            parse_mode="Markdown",
            reply_markup=main_menu_keyboard()
        )
        # Notify admins
        for admin_id in ADMIN_IDS:
            try:
                await context.bot.send_message(
                    admin_id,
                    f"🆕 *Нове звернення #{ticket['id']}*\n"
                    f"👤 @{ticket['username']}\n"
                    f"💬 {text[:200]}",
                    parse_mode="Markdown"
                )
            except Exception:
                pass
        return

    # Simple keyword search in FAQ
    faq = load_faq()
    best_match = None
    best_score = 0
    keywords = text.lower().split()

    for cat_key, cat_data in faq.items():
        for q_key, q_data in cat_data.get("questions", {}).items():
            q_text = (q_data["question"] + " " + q_data["answer"]).lower()
            score = sum(1 for kw in keywords if kw in q_text)
            if score > best_score:
                best_score = score
                best_match = (cat_key, q_key, q_data)

    if best_match and best_score >= 1:
        cat_key, q_key, q_data = best_match
        answer_text = (
            f"🔍 *Знайдено відповідь:*\n\n"
            f"❓ *{q_data['question']}*\n\n"
            f"✅ {q_data['answer']}"
        )
        if q_data.get("steps"):
            answer_text += "\n\n*Кроки:*\n"
            for i, step in enumerate(q_data["steps"], 1):
                answer_text += f"{i}. {step}\n"
        await update.message.reply_text(
            answer_text,
            parse_mode="Markdown",
            reply_markup=answer_keyboard(cat_key)
        )
    else:
        await update.message.reply_text(
            "🤔 На жаль, я не знайшов готової відповіді на ваше питання.\n\n"
            "Скористайтеся меню або напишіть оператору:",
            reply_markup=main_menu_keyboard()
        )

# ─── Admin commands ────────────────────────────────────────────────────────────

async def admin_tickets(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS:
        return
    tickets = load_tickets()
    new_tickets = [t for t in tickets if t["status"] == "new"]
    if not new_tickets:
        await update.message.reply_text("✅ Нових звернень немає.")
        return
    text = f"📋 *Нові звернення ({len(new_tickets)}):*\n\n"
    for t in new_tickets[-10:]:
        text += (
            f"*#{t['id']}* | @{t['username']}\n"
            f"💬 {t['question'][:100]}\n"
            f"🕐 {t['created_at'][:16]}\n\n"
        )
    await update.message.reply_text(text, parse_mode="Markdown")

async def admin_answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS:
        return
    args = context.args
    if len(args) < 2:
        await update.message.reply_text("Використання: /answer <id> <текст відповіді>")
        return
    ticket_id = int(args[0])
    answer_text = " ".join(args[1:])
    tickets = load_tickets()
    for t in tickets:
        if t["id"] == ticket_id:
            t["status"] = "closed"
            t["answer"] = answer_text
            t["answered_at"] = datetime.now().isoformat()
            save_tickets(tickets)
            try:
                await context.bot.send_message(
                    t["user_id"],
                    f"✅ *Відповідь на ваше звернення #{ticket_id}:*\n\n{answer_text}",
                    parse_mode="Markdown"
                )
            except Exception:
                pass
            await update.message.reply_text(f"✅ Відповідь надіслано на звернення #{ticket_id}.")
            return
    await update.message.reply_text(f"❌ Звернення #{ticket_id} не знайдено.")

# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("tickets", admin_tickets))
    app.add_handler(CommandHandler("answer", admin_answer))
    app.add_handler(CallbackQueryHandler(button_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, message_handler))
    logger.info("Бот запущено...")
    app.run_polling()

if __name__ == "__main__":
    main()
