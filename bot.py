import telebot
from telebot import types
import sqlite3
import threading
from flask import Flask

TOKEN = "8198191638:AAHAsnILlsd75p7ujaLX9ZEcu1NtOR6FMvI"
ADMIN_ID = 8198378709  # O'zingning telegram ID

bot = telebot.TeleBot(TOKEN)
app = Flask(__name__)

# ================= DATABASE =================
conn = sqlite3.connect("shop.db", check_same_thread=False)
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT,
    price TEXT,
    description TEXT,
    photo TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    product_id INTEGER
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    product_id INTEGER,
    rating INTEGER
)
""")

conn.commit()

# ================= MENU =================
def main_menu(user_id):
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.add("🛍 Tovarlar", "📦 Buyurtmalarim")
    if user_id == ADMIN_ID:
        markup.add("➕ Tovar qo'shish")
        markup.add("📢 Broadcast")
        markup.add("📦 Admin panel")
    return markup

# ================= START =================
@bot.message_handler(commands=['start'])
def start(message):
    cursor.execute("INSERT OR IGNORE INTO users (user_id) VALUES (?)",
                   (message.from_user.id,))
    conn.commit()

    bot.send_message(
        message.chat.id,
        "Shop botga xush kelibsiz 😎",
        reply_markup=main_menu(message.from_user.id)
    )

# ================= SHOW PRODUCTS =================
@bot.message_handler(func=lambda m: m.text == "🛍 Tovarlar")
def show_products(message):
    cursor.execute("SELECT * FROM products")
    products = cursor.fetchall()

    if not products:
        bot.send_message(message.chat.id, "Hozircha tovar yo‘q.")
        return

    for p in products:
        cursor.execute("SELECT AVG(rating) FROM reviews WHERE product_id = ?", (p[0],))
        avg = cursor.fetchone()[0]
        rating_text = f"⭐ {round(avg,1)}" if avg else "⭐ Reyting yo‘q"

        markup = types.InlineKeyboardMarkup()
        markup.add(types.InlineKeyboardButton("🛒 Buyurtma berish", callback_data=f"buy_{p[0]}"))
        markup.add(types.InlineKeyboardButton("⭐ Baholash", callback_data=f"rate_{p[0]}"))

        bot.send_photo(
            message.chat.id,
            p[4],
            caption=f"📦 {p[1]}\n💰 {p[2]}\n{rating_text}\n\n{p[3]}",
            reply_markup=markup
        )

# ================= BUY PRODUCT =================
@bot.callback_query_handler(func=lambda call: call.data.startswith("buy_"))
def buy_product(call):
    product_id = call.data.split("_")[1]

    cursor.execute("INSERT INTO orders (user_id, product_id) VALUES (?, ?)",
                   (call.from_user.id, product_id))
    conn.commit()

    bot.answer_callback_query(call.id, "Buyurtma qabul qilindi 😎")

# ================= RATE =================
@bot.callback_query_handler(func=lambda call: call.data.startswith("rate_"))
def rate_product(call):
    product_id = call.data.split("_")[1]

    markup = types.InlineKeyboardMarkup()
    for i in range(1, 6):
        markup.add(types.InlineKeyboardButton(f"{i} ⭐", callback_data=f"star_{product_id}_{i}"))

    bot.send_message(call.message.chat.id, "Necha yulduz berasiz?", reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith("star_"))
def save_rating(call):
    _, product_id, rating = call.data.split("_")

    cursor.execute("INSERT INTO reviews (user_id, product_id, rating) VALUES (?, ?, ?)",
                   (call.from_user.id, product_id, rating))
    conn.commit()

    bot.answer_callback_query(call.id, "Rahmat baho uchun 😎")

# ================= MY ORDERS =================
@bot.message_handler(func=lambda m: m.text == "📦 Buyurtmalarim")
def my_orders(message):
    cursor.execute("""
    SELECT products.name, products.price FROM orders
    JOIN products ON products.id = orders.product_id
    WHERE orders.user_id = ?
    """, (message.from_user.id,))
    data = cursor.fetchall()

    if not data:
        bot.send_message(message.chat.id, "Sizda buyurtma yo‘q.")
        return

    text = "📦 Buyurtmalaringiz:\n\n"
    for d in data:
        text += f"- {d[0]} | {d[1]}\n"

    bot.send_message(message.chat.id, text)

# ================= ADMIN ADD PRODUCT =================
@bot.message_handler(func=lambda m: m.text == "➕ Tovar qo'shish")
def add_product_start(message):
    if message.from_user.id != ADMIN_ID:
        return
    msg = bot.send_message(message.chat.id, "Tovar nomini yubor:")
    bot.register_next_step_handler(msg, get_name)

def get_name(message):
    global pname
    pname = message.text
    msg = bot.send_message(message.chat.id, "Narxini yubor:")
    bot.register_next_step_handler(msg, get_price)

def get_price(message):
    global pprice
    pprice = message.text
    msg = bot.send_message(message.chat.id, "Tavsif yubor:")
    bot.register_next_step_handler(msg, get_desc)

def get_desc(message):
    global pdesc
    pdesc = message.text
    msg = bot.send_message(message.chat.id, "Rasm yubor:")
    bot.register_next_step_handler(msg, get_photo)

def get_photo(message):
    if not message.photo:
        bot.send_message(message.chat.id, "Rasm yubor bro.")
        return

    photo_id = message.photo[-1].file_id

    cursor.execute("""
    INSERT INTO products (name, price, description, photo)
    VALUES (?, ?, ?, ?)
    """, (pname, pprice, pdesc, photo_id))
    conn.commit()

    bot.send_message(message.chat.id, "Tovar qo‘shildi 😎")

# ================= BROADCAST =================
@bot.message_handler(func=lambda m: m.text == "📢 Broadcast")
def broadcast_start(message):
    if message.from_user.id != ADMIN_ID:
        return
    msg = bot.send_message(message.chat.id, "Yuboriladigan xabarni yoz:")
    bot.register_next_step_handler(msg, send_broadcast)

def send_broadcast(message):
    cursor.execute("SELECT user_id FROM users")
    users = cursor.fetchall()

    count = 0
    for u in users:
        try:
            bot.send_message(u[0], message.text)
            count += 1
        except:
            pass

    bot.send_message(message.chat.id, f"Yuborildi: {count} ta userga 😎")

# ================= ADMIN PANEL =================
@bot.message_handler(func=lambda m: m.text == "📦 Admin panel")
def admin_panel(message):
    if message.from_user.id != ADMIN_ID:
        return

    cursor.execute("""
    SELECT orders.user_id, products.name, products.price
    FROM orders
    JOIN products ON products.id = orders.product_id
    """)

    data = cursor.fetchall()

    if not data:
        bot.send_message(message.chat.id, "Buyurtma yo‘q.")
        return

    text = "📦 Buyurtmalar:\n\n"
    for d in data:
        text += f"👤 {d[0]} | 📦 {d[1]} | 💰 {d[2]}\n"

    bot.send_message(message.chat.id, text)

# ================= RENDER SUPPORT =================
@app.route("/")
def home():
    return "Bot ishlayapti 😎"

def run_bot():
    bot.infinity_polling(skip_pending=True)

if __name__ == "__main__":
    t = threading.Thread(target=run_bot)
    t.start()
    app.run(host="0.0.0.0", port=10000)