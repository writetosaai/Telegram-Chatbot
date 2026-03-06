import sqlite3
from datetime import datetime, timedelta
from telegram import Update
from telegram.ext import ApplicationBuilder, MessageHandler, CommandHandler, ContextTypes, filters
import re

TOKEN = "8732759532:AAGGmJOZTzq4neqm62EacqPpCEH8u6JAudQ"

conn = sqlite3.connect("classes.db", check_same_thread=False)
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT,
    student TEXT
)
""")
conn.commit()

def extract_names(text):
    text = text.lower()
    text = re.sub(r"today i taught", "", text)
    names = re.split(r",|and", text)
    names = [n.strip().capitalize() for n in names if n.strip()]
    return list(set(names))

async def log_classes(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    names = extract_names(text)

    today = datetime.now().strftime("%Y-%m-%d")

    for name in names:
        cursor.execute("INSERT INTO logs (date, student) VALUES (?,?)", (today, name))
    conn.commit()

    cursor.execute("SELECT COUNT(*) FROM logs WHERE date=?", (today,))
    total = cursor.fetchone()[0]

    await update.message.reply_text(
        f"Logged: {', '.join(names)}\nTotal classes today: {total}"
    )

async def today(update: Update, context: ContextTypes.DEFAULT_TYPE):
    today = datetime.now().strftime("%Y-%m-%d")
    cursor.execute("SELECT student FROM logs WHERE date=?", (today,))
    rows = cursor.fetchall()

    if not rows:
        await update.message.reply_text("No classes logged today.")
        return

    students = [r[0] for r in rows]

    text = "Today's classes\n\n"
    text += "\n".join(students)
    text += f"\nTotal: {len(students)}"

    await update.message.reply_text(text)

async def week(update: Update, context: ContextTypes.DEFAULT_TYPE):
    start = datetime.now() - timedelta(days=7)

    cursor.execute("SELECT student FROM logs WHERE date >= ?", (start.strftime("%Y-%m-%d"),))
    rows = cursor.fetchall()

    counts = {}
    for r in rows:
        counts[r[0]] = counts.get(r[0], 0) + 1

    if not counts:
        await update.message.reply_text("No classes logged this week.")
        return

    text = "Last 7 days\n\n"
    for k, v in counts.items():
        text += f"{k} – {v}\n"

    await update.message.reply_text(text)

async def month(update: Update, context: ContextTypes.DEFAULT_TYPE):
    now = datetime.now()
    start = now.replace(day=1)

    cursor.execute("SELECT student FROM logs WHERE date >= ?", (start.strftime("%Y-%m-%d"),))
    rows = cursor.fetchall()

    counts = {}
    for r in rows:
        counts[r[0]] = counts.get(r[0], 0) + 1

    if not counts:
        await update.message.reply_text("No classes logged this month.")
        return

    text = f"Teaching Summary – {now.strftime('%B')}\n\n"

    for k, v in counts.items():
        text += f"{k} – {v} classes\n"

    await update.message.reply_text(text)

async def undo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    cursor.execute("SELECT id, student FROM logs ORDER BY id DESC LIMIT 1")
    row = cursor.fetchone()

    if not row:
        await update.message.reply_text("Nothing to undo.")
        return

    cursor.execute("DELETE FROM logs WHERE id=?", (row[0],))
    conn.commit()

    await update.message.reply_text(f"Last entry removed: {row[1]}")

async def delete(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Usage: /delete NAME")
        return

    name = context.args[0].capitalize()
    today = datetime.now().strftime("%Y-%m-%d")

    cursor.execute(
        "SELECT id FROM logs WHERE student=? AND date=? ORDER BY id DESC LIMIT 1",
        (name, today),
    )

    row = cursor.fetchone()

    if not row:
        await update.message.reply_text(f"No entry for {name} today.")
        return

    cursor.execute("DELETE FROM logs WHERE id=?", (row[0],))
    conn.commit()

    await update.message.reply_text(f"Removed 1 class for {name} today.")

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Send student names to log classes.\n\n"
        "/today - show today's classes\n"
        "/week - show last 7 days\n"
        "/month - show monthly summary\n"
        "/undo - remove last entry\n"
        "/delete NAME - delete today's entry for a student"
    )

app = ApplicationBuilder().token(TOKEN).build()

app.add_handler(CommandHandler("today", today))
app.add_handler(CommandHandler("week", week))
app.add_handler(CommandHandler("month", month))
app.add_handler(CommandHandler("undo", undo))
app.add_handler(CommandHandler("delete", delete))
app.add_handler(CommandHandler("help", help_command))

app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, log_classes))

print("Bot running...")
app.run_polling()