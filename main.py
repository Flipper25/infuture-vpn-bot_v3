import os
import asyncio
from aiogram import Bot, Dispatcher, types
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils import executor
from db import DB
from pathlib import Path
import shutil

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "REPLACE_TELEGRAM_TOKEN")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "adminpass")
CRYPTOPAY_TOKEN = os.getenv("CRYPTOPAY_TOKEN", "REPLACE_CRYPTOPAY_TOKEN")
TINKOFF_TERMINAL = os.getenv("TINKOFF_TERMINAL", "")
TINKOFF_SECRET = os.getenv("TINKOFF_SECRET", "")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(bot)
db = DB('data.db')

# --- Utilities ---
def main_menu_kb():
    kb = InlineKeyboardMarkup()
    kb.add(InlineKeyboardButton("📜 О VPN", callback_data="info"))
    kb.add(InlineKeyboardButton("💰 Купить подписку", callback_data="buy"))
    kb.add(InlineKeyboardButton("📦 Мои подписки", callback_data="my"))
    kb.add(InlineKeyboardButton("🆘 Поддержка", callback_data="support"))
    kb.add(InlineKeyboardButton("📖 Инструкция подключения", callback_data="instr"))
    return kb

def tariffs_kb():
    kb = InlineKeyboardMarkup()
    kb.add(InlineKeyboardButton("♾️ INFUTURE Standard — 1099₽", callback_data="buy_standard"))
    kb.add(InlineKeyboardButton("♾️ INFUTURE Premium — 2350₽", callback_data="buy_premium"))
    kb.add(InlineKeyboardButton("⬅️ Назад", callback_data="back"))
    return kb

# --- Handlers ---
@dp.message_handler(commands=['start'])
async def cmd_start(message: types.Message):
    text = "Привет! Добро пожаловать в INFUTURE VPN. Выберите действие:"
    await message.answer(text, reply_markup=main_menu_kb())

@dp.message_handler(commands=['admin'])
async def cmd_admin(message: types.Message):
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2 or parts[1] != ADMIN_PASSWORD:
        await message.reply("Неверный пароль. Использование: /admin <password>")
        return
    await message.reply("Вход в админ-панель. Доступные команды:\n/add_file (reply to file) — добавить standard файл\n/add_key <key> — добавить premium ключ\n/list — показать остаток\n/simpay <order_id> — отметить заказ как оплаченный (тест)")

@dp.callback_query_handler(lambda c: c.data == 'info')
async def c_info(cb: types.CallbackQuery):
    text = db.get_info_text()
    await bot.answer_callback_query(cb.id)
    await bot.send_message(cb.from_user.id, text, reply_markup=main_menu_kb())

@dp.callback_query_handler(lambda c: c.data == 'buy')
async def c_buy(cb: types.CallbackQuery):
    await bot.answer_callback_query(cb.id)
    await bot.send_message(cb.from_user.id, "Выберите тариф:", reply_markup=tariffs_kb())

@dp.callback_query_handler(lambda c: c.data.startswith('buy_'))
async def c_buy_tariff(cb: types.CallbackQuery):
    await bot.answer_callback_query(cb.id)
    tariff = cb.data.split('_',1)[1]
    if tariff == 'standard':
        price = 1099
        product = 'standard'
    else:
        price = 2350
        product = 'premium'
    # create pending order
    order_id = db.create_order(cb.from_user.id, product, price)
    # For testing we simulate payment flow: provide button to "simulate" payment
    kb = InlineKeyboardMarkup()
    kb.add(InlineKeyboardButton("Оплатить (тест) — CryptoTest", callback_data=f"pay_sim_{order_id}"))
    kb.add(InlineKeyboardButton("Оплатить через СБП (тест)", callback_data=f"pay_sbp_{order_id}"))
    await bot.send_message(cb.from_user.id, f"Создан заказ #{order_id} — тариф {product}. Выберите способ оплаты:", reply_markup=kb)

@dp.callback_query_handler(lambda c: c.data.startswith('pay_sim_'))
async def c_pay_sim(cb: types.CallbackQuery):
    await bot.answer_callback_query(cb.id)
    order_id = int(cb.data.split('_')[-1])
    order = db.get_order(order_id)
    if not order or order['status'] != 'pending':
        await bot.send_message(cb.from_user.id, "Заказ не найден или уже обработан.")
        return
    # simulate instant payment success
    db.mark_order_paid(order_id, payment_method='cryptotest')
    await bot.send_message(cb.from_user.id, f"Платеж подтверждён (тест). Выполняю выдачу...")
    await give_product(cb.from_user.id, order_id)

@dp.callback_query_handler(lambda c: c.data.startswith('pay_sbp_'))
async def c_pay_sbp(cb: types.CallbackQuery):
    await bot.answer_callback_query(cb.id)
    order_id = int(cb.data.split('_')[-1])
    # In real deployment, this should create a payment via Tinkoff API and wait webhook.
    await bot.send_message(cb.from_user.id, f"СБП (тест) — платёж симулирован. Отметьте /simpay {order_id} в админке для подтверждения.")

async def give_product(user_id, order_id):
    order = db.get_order(order_id)
    if not order:
        await bot.send_message(user_id, "Ошибка: заказ не найден.")
        return
    if order['product'] == 'standard':
        # pop one file
        file_row = db.pop_standard_file()
        if not file_row:
            await bot.send_message(user_id, "Извините, файлы закончились. Свяжитесь с поддержкой.")
            return
        file_path = file_row['path']
        # send file
        await bot.send_document(user_id, open(file_path,'rb'), caption="Ваш конфиг. Используйте команду /help если нужно")
        db.mark_order_done(order_id, file=file_path)
        # send instruction
        await bot.send_message(user_id, db.get_instruction_text('standard'))
    else:
        key = db.pop_premium_key()
        if not key:
            await bot.send_message(user_id, "Извините, ключи закончились. Свяжитесь с поддержкой.")
            return
        await bot.send_message(user_id, f"Ваш Premium ключ:\n{key['key']}")
        db.mark_order_done(order_id, key=key['key'])
        await bot.send_message(user_id, db.get_instruction_text('premium'))

@dp.message_handler(commands=['simpay'])
async def cmd_sim_pay(message: types.Message):
    parts = message.text.split()
    if len(parts) < 2:
        await message.reply("Использование: /simpay <order_id>")
        return
    order_id = int(parts[1])
    # Only admin should use — simple check
    if str(message.from_user.id) != str(db.get_admin_id()):
        await message.reply("Только админ может отмечать платежи в тесте.")
        return
    order = db.get_order(order_id)
    if not order:
        await message.reply("Заказ не найден.")
        return
    db.mark_order_paid(order_id, payment_method='sbp_test')
    await message.reply(f"Заказ {order_id} отмечен как оплаченный. Выполняю выдачу...")
    await give_product(order['user_id'], order_id)

@dp.message_handler(commands=['myorders'])
async def cmd_myorders(message: types.Message):
    rows = db.get_orders_by_user(message.from_user.id)
    if not rows:
        await message.reply("У вас пока нет заказов.")
        return
    text = "Ваши заказы:\n" + "\n".join([f"#{r['id']} {r['product']} {r['status']}" for r in rows])
    await message.reply(text)

# Admin helper endpoints to add files and keys via message handlers
@dp.message_handler(commands=['add_file'])
async def cmd_add_file(message: types.Message):
    # expects a file as a reply
    if not message.reply_to_message or not message.reply_to_message.document:
        await message.reply("Отправьте команду /add_file в ответ на сообщение с файлом (.conf). Только админ.")
        return
    if str(message.from_user.id) != str(db.get_admin_id()):
        await message.reply("Только админ может добавлять файлы.")
        return
    doc = message.reply_to_message.document
    file_path = Path('assets') / doc.file_name
    os.makedirs('assets', exist_ok=True)
    await doc.download(destination_file=str(file_path))
    db.add_standard_file(str(file_path))
    await message.reply(f"Файл добавлен: {file_path}")

@dp.message_handler(commands=['add_key'])
async def cmd_add_key(message: types.Message):
    if str(message.from_user.id) != str(db.get_admin_id()):
        await message.reply("Только админ может добавлять ключи.")
        return
    parts = message.text.split(maxsplit=1)
    if len(parts)<2:
        await message.reply("Использование: /add_key <key_text>")
        return
    key = parts[1].strip()
    db.add_premium_key(key)
    await message.reply("Ключ добавлен.")

@dp.message_handler(commands=['list'])
async def cmd_list(message: types.Message):
    if str(message.from_user.id) != str(db.get_admin_id()):
        await message.reply("Только админ может смотреть список.")
        return
    files = db.list_standard_files()
    keys = db.list_premium_keys()
    await message.reply(f"Standard files: {len(files)}\nPremium keys: {len(keys)}\nOrders total: {db.count_orders()}")

if __name__ == '__main__':
    # copy initial assets to assets/ if not existing
    os.makedirs('assets', exist_ok=True)
    # if change55.conf exists in current dir, move to assets
    if os.path.exists('change55.conf') and not os.path.exists(os.path.join('assets','change55.conf')):
        shutil.copy('change55.conf', os.path.join('assets','change55.conf'))
    # pre-seed DB with assets/premium_keys.txt and assets files
    db.init_defaults(admin_id=os.getenv('ADMIN_ID','0'))
    from aiogram import executor as _exec
    _exec.start_polling(dp, skip_updates=True)
