import os
import random
from dataclasses import dataclass
from typing import Dict, List, Literal

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes,
)

Answer = Literal["T", "F"]

@dataclass(frozen=True)
class Question:
    text: str
    correct: Answer
    correction: str  # the correct sentence / short explanation

# ----------------------------
# CONFIG
# ----------------------------
QUIZ_TITLE = "Family Members – True/False Practice"
QUESTIONS_PER_RUN = 10

WELCOME = (
    "👋 Welcome!\n"
    "This is a private self-assessment quiz about family members.\n\n"
    f"You will answer {QUESTIONS_PER_RUN} True/False questions.\n"
    "You will get immediate feedback after each answer.\n\n"
    "Tap START to begin."
)

# ----------------------------
# QUESTION BANK (ADD MORE HERE)
# Make sure you have at least 10 total questions.
# ----------------------------
QUESTION_BANK: List[Question] = [
    Question("My sister’s daughter is my nephew.", "F", "My sister’s daughter is my niece."),
    Question("My brother’s son is my nephew.", "T", "My brother’s son is my nephew."),
    Question("My father’s sister is my aunt.", "T", "My father’s sister is my aunt."),
    Question("My uncle’s son is my brother.", "F", "My uncle’s son is my cousin."),
    Question("My mother’s mother is my grandmother.", "T", "My mother’s mother is my grandmother."),
    Question("My brother’s wife is my sister-in-law.", "T", "My brother’s wife is my sister-in-law."),
    Question("My son’s daughter is my niece.", "F", "My son’s daughter is my granddaughter."),
    Question("My aunt’s daughter is my cousin.", "T", "My aunt’s daughter is my cousin."),
    Question("My wife’s father is my father-in-law.", "T", "My wife’s father is my father-in-law."),
    Question("My grandfather’s son is always my father.", "F", "My grandfather’s son can be my father or my uncle."),

    # Extra items (so “Play again” feels different)
    Question("My mother’s brother is my uncle.", "T", "My mother’s brother is my uncle."),
    Question("My father’s brother is my aunt.", "F", "My father’s brother is my uncle."),
    Question("My brother’s daughter is my niece.", "T", "My brother’s daughter is my niece."),
    Question("My sister’s son is my nephew.", "T", "My sister’s son is my nephew."),
    Question("My uncle’s daughter is my cousin.", "T", "My uncle’s daughter is my cousin."),
    Question("My aunt’s son is my nephew.", "F", "My aunt’s son is my cousin."),
    Question("My daughter’s son is my grandson.", "T", "My daughter’s son is my grandson."),
    Question("My husband’s mother is my mother-in-law.", "T", "My husband’s mother is my mother-in-law."),
    Question("My wife’s mother is my sister-in-law.", "F", "My wife’s mother is my mother-in-law."),
    Question("My father’s father is my grandmother.", "F", "My father’s father is my grandfather."),
]

if len(QUESTION_BANK) < QUESTIONS_PER_RUN:
    raise RuntimeError("QUESTION_BANK must contain at least QUESTIONS_PER_RUN questions.")

# ----------------------------
# USER STATE (in-memory, no tracking)
# user_id -> {"i": current_index, "run": [Question, ...]}
# ----------------------------
STATE: Dict[int, Dict[str, object]] = {}

# ----------------------------
# Keyboards
# ----------------------------
def start_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[InlineKeyboardButton("START ▶️", callback_data="start")]])

def tf_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [[
            InlineKeyboardButton("✅ True", callback_data="ans:T"),
            InlineKeyboardButton("❌ False", callback_data="ans:F"),
        ]]
    )

def next_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[InlineKeyboardButton("Next ➡️", callback_data="next")]])

def play_again_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[InlineKeyboardButton("Play again 🔁", callback_data="again")]])

# ----------------------------
# Helpers
# ----------------------------
def new_run_questions() -> List[Question]:
    # Randomly choose 10 questions from the bigger bank
    return random.sample(QUESTION_BANK, k=QUESTIONS_PER_RUN)

def get_state(user_id: int) -> Dict[str, object]:
    if user_id not in STATE:
        STATE[user_id] = {"i": 0, "run": new_run_questions()}
    return STATE[user_id]

def question_text(i: int, run: List[Question]) -> str:
    q = run[i]
    return f"{i+1}️⃣ {q.text}\n\nChoose your answer:"

# ----------------------------
# Handlers
# ----------------------------
async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = update.effective_user.id
    # Create a fresh run on /start
    STATE[user_id] = {"i": 0, "run": new_run_questions()}
    await update.message.reply_text(f"📚 {QUIZ_TITLE}\n\n{WELCOME}", reply_markup=start_keyboard())

async def on_button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    data = query.data or ""

    st = get_state(user_id)
    run: List[Question] = st["run"]  # type: ignore
    i: int = st["i"]  # type: ignore

    if data == "start":
        st["i"] = 0
        st["run"] = new_run_questions()
        run = st["run"]  # type: ignore
        await query.edit_message_text(question_text(0, run), reply_markup=tf_keyboard())
        return

    if data == "again":
        st["i"] = 0
        st["run"] = new_run_questions()
        run = st["run"]  # type: ignore
        await query.edit_message_text(question_text(0, run), reply_markup=tf_keyboard())
        return

    if data == "next":
        i += 1
        st["i"] = i

        if i >= len(run):
            await query.edit_message_text(
                "🎉 You finished!\n\n"
                "Want a different set of questions?",
                reply_markup=play_again_keyboard()
            )
            return

        await query.edit_message_text(question_text(i, run), reply_markup=tf_keyboard())
        return

    if data.startswith("ans:"):
        chosen: Answer = data.split(":")[1]  # "T" or "F"
        q = run[i]

        if chosen == q.correct:
            msg = f"✅ Correct!\n{q.correction}"
        else:
            msg = f"❌ The correct answer is {'TRUE' if q.correct == 'T' else 'FALSE'}.\n{q.correction}"

        await query.edit_message_text(msg, reply_markup=next_keyboard())
        return

async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text("Type /start to begin the quiz in private chat.")

def main() -> None:
    token = os.getenv("BOT_TOKEN")
    if not token:
        raise RuntimeError("Missing BOT_TOKEN env var. Set it before running.")

    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(CallbackQueryHandler(on_button))

    print("Bot is running… Press Ctrl+C to stop.")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()