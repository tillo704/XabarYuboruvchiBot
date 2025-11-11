import telebot
from telebot import types
import sqlite3
import threading
import time
from datetime import datetime

# =====================================================
# 🔑 TOKEN VA BAZA
# =====================================================
BOT_TOKEN = "7886018735:AAFigsMcFYUk_v9HXpM1DxOkwgwFFqkhg2U"  # ← bu yerga tokeningizni yozing
DB_PATH = "autobot.db"
bot = telebot.TeleBot(BOT_TOKEN)


# =====================================================
# 🗂️ BAZA YARATISH
# =====================================================
def init_db():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS users(
            chat_id INTEGER PRIMARY KEY,
            type TEXT,
            username TEXT,
            title TEXT
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS scheduled(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            target_id INTEGER,
            text TEXT,
            send_time TEXT,
            sent INTEGER DEFAULT 0
        )
    """)
    conn.commit()
    conn.close()


init_db()


# =====================================================
# 👥 FOYDALANUVCHI VA GURUHLARNI SAQLASH
# =====================================================
def add_user(chat_id, user_type, username=None, title=None):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        "INSERT OR REPLACE INTO users(chat_id, type, username, title) VALUES (?, ?, ?, ?)",
        (chat_id, user_type, username, title)
    )
    conn.commit()
    conn.close()


def get_groups():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT chat_id, title FROM users WHERE type='group'")
    result = cur.fetchall()
    conn.close()
    return result


def get_users():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT chat_id, username FROM users WHERE type='user'")
    result = cur.fetchall()
    conn.close()
    return result


# =====================================================
# 🚀 /start BUYRUG‘I
# =====================================================
@bot.message_handler(commands=['start'])
def start(message):
    chat = message.chat

    if chat.type == "private":
        add_user(chat.id, "user", chat.username)

    elif chat.type in ["group", "supergroup"]:
        add_user(chat.id, "group", chat.username, chat.title)

    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.add("📢 Guruhlarga yuborish", "💬 Foydalanuvchilarga yuborish")
    bot.send_message(chat.id, "Xabar yuborish turini tanlang 👇", reply_markup=markup)


# =====================================================
# 📢 GURUHLARNI KO‘P TANLASH
# =====================================================
selected_groups = {}  # {admin_id: [group_ids]}
selected_users = {}   # {admin_id: [user_ids]}


@bot.message_handler(func=lambda message: message.text == "📢 Guruhlarga yuborish")
def select_groups(message):
    groups = get_groups()
    if not groups:
        bot.send_message(message.chat.id, "Siz hech bir guruhda a'zo emassiz 😔")
        return

    selected_groups[message.chat.id] = []
    markup = types.InlineKeyboardMarkup(row_width=2)
    for gid, title in groups:
        markup.add(types.InlineKeyboardButton(
            text=f"☑️ {title}" if gid in selected_groups[message.chat.id] else f"⬜️ {title}",
            callback_data=f"select_group_{gid}"
        ))
    markup.add(types.InlineKeyboardButton("✅ Tayyor", callback_data="groups_done"))
    bot.send_message(message.chat.id, "Yuboriladigan guruhlarni tanlang 👇", reply_markup=markup)


# =====================================================
# 💬 FOYDALANUVCHILARNI KO‘P TANLASH
# =====================================================
@bot.message_handler(func=lambda message: message.text == "💬 Foydalanuvchilarga yuborish")
def select_users(message):
    users = get_users()
    if not users:
        bot.send_message(message.chat.id, "Foydalanuvchilar ro‘yxati bo‘sh 😔")
        return

    selected_users[message.chat.id] = []
    markup = types.InlineKeyboardMarkup(row_width=2)
    for uid, uname in users:
        name = f"@{uname}" if uname else f"ID: {uid}"
        markup.add(types.InlineKeyboardButton(
            text=f"☑️ {name}" if uid in selected_users[message.chat.id] else f"⬜️ {name}",
            callback_data=f"select_user_{uid}"
        ))
    markup.add(types.InlineKeyboardButton("✅ Tayyor", callback_data="users_done"))
    bot.send_message(message.chat.id, "Yuboriladigan foydalanuvchilarni tanlang 👇", reply_markup=markup)


# =====================================================
# 🎯 CALLBACK — TANLASH HOLATI
# =====================================================
@bot.callback_query_handler(func=lambda call: call.data.startswith("select_group_") or call.data.startswith("select_user_"))
def toggle_selection(call):
    user_id = call.from_user.id

    if call.data.startswith("select_group_"):
        gid = int(call.data.split("_")[2])
        selected = selected_groups.get(user_id, [])
        if gid in selected:
            selected.remove(gid)
        else:
            selected.append(gid)
        selected_groups[user_id] = selected
        update_selection_markup(call, "group")

    elif call.data.startswith("select_user_"):
        uid = int(call.data.split("_")[2])
        selected = selected_users.get(user_id, [])
        if uid in selected:
            selected.remove(uid)
        else:
            selected.append(uid)
        selected_users[user_id] = selected
        update_selection_markup(call, "user")

    bot.answer_callback_query(call.id)


def update_selection_markup(call, mode):
    markup = types.InlineKeyboardMarkup(row_width=2)
    if mode == "group":
        groups = get_groups()
        selected = selected_groups.get(call.from_user.id, [])
        for gid, title in groups:
            markup.add(types.InlineKeyboardButton(
                text=f"☑️ {title}" if gid in selected else f"⬜️ {title}",
                callback_data=f"select_group_{gid}"
            ))
        markup.add(types.InlineKeyboardButton("✅ Tayyor", callback_data="groups_done"))
        bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=markup)

    elif mode == "user":
        users = get_users()
        selected = selected_users.get(call.from_user.id, [])
        for uid, uname in users:
            name = f"@{uname}" if uname else f"ID: {uid}"
            markup.add(types.InlineKeyboardButton(
                text=f"☑️ {name}" if uid in selected else f"⬜️ {name}",
                callback_data=f"select_user_{uid}"
            ))
        markup.add(types.InlineKeyboardButton("✅ Tayyor", callback_data="users_done"))
        bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=markup)


# =====================================================
# ✅ TAYYOR BOSILGANDA — XABAR YUBORISH BOSQICHIGA O‘TISH
# =====================================================
@bot.callback_query_handler(func=lambda call: call.data in ["groups_done", "users_done"])
def selection_done(call):
    bot.answer_callback_query(call.id)
    user_id = call.from_user.id

    if call.data == "groups_done":
        targets = selected_groups.get(user_id, [])
        if not targets:
            bot.send_message(user_id, "❌ Hech qanday guruh tanlanmadi.")
            return
        bot.send_message(user_id, f"✍️ Endi xabarni kiriting ({len(targets)} ta guruhga yuboriladi):")
        bot.register_next_step_handler_by_chat_id(user_id, lambda msg: ask_schedule_time_for_multiple(msg, targets))

    elif call.data == "users_done":
        targets = selected_users.get(user_id, [])
        if not targets:
            bot.send_message(user_id, "❌ Hech qanday foydalanuvchi tanlanmadi.")
            return
        bot.send_message(user_id, f"✍️ Endi xabarni kiriting ({len(targets)} ta foydalanuvchiga yuboriladi):")
        bot.register_next_step_handler_by_chat_id(user_id, lambda msg: ask_schedule_time_for_multiple(msg, targets))


# =====================================================
# 🕒 KO‘P TARGETLARGA XABARNI REJALASHTIRISH
# =====================================================
def ask_schedule_time_for_multiple(message, targets):
    text = message.text
    bot.send_message(
        message.chat.id,
        "🕒 Qachon yuborilsin? Format: `YYYY-MM-DD HH:MM`\n\nMasalan: `2025-11-02 19:30`",
        parse_mode="Markdown"
    )
    bot.register_next_step_handler(message, lambda msg: save_scheduled_for_multiple(msg, targets, text))


def save_scheduled_for_multiple(message, targets, text):
    send_time = message.text.strip()
    try:
        datetime.strptime(send_time, "%Y-%m-%d %H:%M")
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        for target_id in targets:
            cur.execute("INSERT INTO scheduled(target_id, text, send_time) VALUES (?, ?, ?)",
                        (target_id, text, send_time))
        conn.commit()
        conn.close()
        bot.send_message(message.chat.id, f"✅ Xabar {len(targets)} ta joyga {send_time} da yuborilishga rejalashtirildi.")
    except ValueError:
        bot.send_message(message.chat.id, "❌ Noto‘g‘ri format! Qayta urinib ko‘ring.")


# =====================================================
# 🔄 XABAR YUBORISH FONDA
# =====================================================
def schedule_sender():
    while True:
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("SELECT id, target_id, text FROM scheduled WHERE send_time <= ? AND sent = 0", (now,))
        rows = cur.fetchall()

        for row in rows:
            msg_id, target_id, text = row
            try:
                bot.send_message(target_id, text)
                cur.execute("UPDATE scheduled SET sent = 1 WHERE id = ?", (msg_id,))
                conn.commit()
                print(f"✅ Xabar {target_id} ga yuborildi.")
            except Exception as e:
                print(f"❌ Xatolik {target_id} ga yuborishda: {e}")

        conn.close()
        time.sleep(10)


# =====================================================
# 🧵 FONDA ISHGA TUSHIRISH
# =====================================================
threading.Thread(target=schedule_sender, daemon=True).start()


# =====================================================
# 🤖 STABIL POLLING
# =====================================================
def polling_loop():
    while True:
        try:
            bot.polling(none_stop=True, interval=1, timeout=20, allowed_updates=['message', 'callback_query'])
        except Exception as e:
            print(f"[XATO] {e}")
            time.sleep(5)


print("🤖 Bot ishga tushdi va fon jarayonlar yoqilgan...")
polling_loop()  