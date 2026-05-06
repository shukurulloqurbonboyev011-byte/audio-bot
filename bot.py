import os
import sqlite3
import threading
from flask import Flask, send_file
from telegram import Update, ReplyKeyboardMarkup
from telegram.ext import Updater, MessageHandler, Filters, CommandHandler, CallbackContext

TOKEN = os.getenv("8107226011:AAE2mJQzxmmMgC_jEpRMWsSxoxgSKG5pcdU")
ADMIN_ID = 7737617252  # o'zingni ID yoz

BASE_URL = os.getenv("BASE_URL")  # Railway beradi

app = Flask(__name__)

conn = sqlite3.connect("data.db", check_same_thread=False)
cursor = conn.cursor()

cursor.execute("CREATE TABLE IF NOT EXISTS users (user_id INTEGER)")
cursor.execute("CREATE TABLE IF NOT EXISTS audios (user_id INTEGER, file_id TEXT, file_path TEXT)")
cursor.execute("CREATE TABLE IF NOT EXISTS banned (user_id INTEGER)")
conn.commit()

if not os.path.exists("files"):
    os.makedirs("files")

def is_admin(user_id):
    return user_id == ADMIN_ID

def is_banned(user_id):
    cursor.execute("SELECT * FROM banned WHERE user_id=?", (user_id,))
    return cursor.fetchone() is not None

@app.route("/")
def home():
    return "Bot ishlayapti!"

@app.route("/audio/<file_id>")
def get_audio(file_id):
    cursor.execute("SELECT file_path FROM audios WHERE file_id=?", (file_id,))
    row = cursor.fetchone()
    if row:
        return send_file(row[0])
    return "Topilmadi"

def start(update: Update, context: CallbackContext):
    user_id = update.message.from_user.id

    if is_banned(user_id):
        return

    cursor.execute("INSERT OR IGNORE INTO users VALUES (?)", (user_id,))
    conn.commit()

    update.message.reply_text("🎧 Audio yubor, link beraman!")

def save_audio(update: Update, context: CallbackContext):
    user_id = update.message.from_user.id

    if is_banned(user_id):
        return

    audio = update.message.audio or update.message.voice
    if audio:
        file = context.bot.getFile(audio.file_id)
        path = f"files/{audio.file_id}.mp3"
        file.download(path)

        cursor.execute("INSERT INTO audios VALUES (?, ?, ?)", (user_id, audio.file_id, path))
        conn.commit()

        link = f"{BASE_URL}/audio/{audio.file_id}"

        update.message.reply_text(f"✅ Saqlandi!\n\n⬇️ Yuklab olish:\n{link}")

def get_audio_cmd(update: Update, context: CallbackContext):
    user_id = update.message.from_user.id

    cursor.execute("SELECT file_id FROM audios WHERE user_id=?", (user_id,))
    audios = cursor.fetchall()

    if not audios:
        update.message.reply_text("❌ Audio yo‘q")
        return

    for a in audios:
        update.message.reply_audio(a[0])

# 🔐 ADMIN PANEL
def admin_panel(update: Update, context: CallbackContext):
    if not is_admin(update.message.from_user.id):
        return

    keyboard = [
        ["📊 Statistika", "📢 Broadcast"],
        ["🚫 Ban", "✅ Unban"],
        ["🗑 Tozalash"]
    ]

    update.message.reply_text("Admin panel", reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True))

def admin_buttons(update: Update, context: CallbackContext):
    if not is_admin(update.message.from_user.id):
        return

    text = update.message.text

    if text == "📊 Statistika":
        cursor.execute("SELECT COUNT(*) FROM users")
        users = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM audios")
        audios = cursor.fetchone()[0]

        update.message.reply_text(f"Users: {users}\nAudios: {audios}")

    elif text == "🗑 Tozalash":
        cursor.execute("DELETE FROM audios")
        conn.commit()
        update.message.reply_text("Tozalandi")

    elif text == "📢 Broadcast":
        update.message.reply_text("Yuborish: /send matn")

    elif text == "🚫 Ban":
        update.message.reply_text("Ban: /ban id")

    elif text == "✅ Unban":
        update.message.reply_text("Unban: /unban id")

def send(update: Update, context: CallbackContext):
    if not is_admin(update.message.from_user.id):
        return

    text = update.message.text.replace("/send ", "")

    cursor.execute("SELECT user_id FROM users")
    users = cursor.fetchall()

    for u in users:
        try:
            context.bot.send_message(u[0], text)
        except:
            pass

    update.message.reply_text("Yuborildi")

def ban(update: Update, context: CallbackContext):
    if not is_admin(update.message.from_user.id):
        return

    user_id = int(context.args[0])
    cursor.execute("INSERT INTO banned VALUES (?)", (user_id,))
    conn.commit()
    update.message.reply_text("Ban qilindi")

def unban(update: Update, context: CallbackContext):
    if not is_admin(update.message.from_user.id):
        return

    user_id = int(context.args[0])
    cursor.execute("DELETE FROM banned WHERE user_id=?", (user_id,))
    conn.commit()
    update.message.reply_text("Unban qilindi")

def run_bot():
    updater = Updater(TOKEN)
    dp = updater.dispatcher

    dp.add_handler(CommandHandler("start", start))
    dp.add_handler(CommandHandler("get", get_audio_cmd))
    dp.add_handler(CommandHandler("admin", admin_panel))
    dp.add_handler(CommandHandler("send", send))
    dp.add_handler(CommandHandler("ban", ban))
    dp.add_handler(CommandHandler("unban", unban))

    dp.add_handler(MessageHandler(Filters.text, admin_buttons))
    dp.add_handler(MessageHandler(Filters.audio | Filters.voice, save_audio))

    updater.start_polling()
    updater.idle()

threading.Thread(target=run_bot).start()

PORT = int(os.environ.get("PORT", 8080))
app.run(host="0.0.0.0", port=PORT)
