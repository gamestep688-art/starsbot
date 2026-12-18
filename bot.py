import asyncio
from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import CommandStart
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

TOKEN = "9065704112:AAGV1s73XMwtdwMhg7amLg0NXE_pKjCnuQo"
ADMIN = 8355363043
SUPPORT_USERNAME = "NUBvs67"
PRICE = 1.85
MIN_STARS = 50
PAY = "СБП: +7 999 000-00-00 (Т-Банк)"

bot = Bot(token=TOKEN)
dp = Dispatcher()
router = Router()

orders = {}
step = {}
num = 1


def main_kb():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="⚡ Купить звёзды", callback_data="buy")],
            [
                InlineKeyboardButton(text="💬 Как это работает", callback_data="faq"),
                InlineKeyboardButton(text="🆘 Поддержка", callback_data="support"),
            ],
        ]
    )


def preset_kb():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="⭐ 50", callback_data="amt_50"),
                InlineKeyboardButton(text="⭐ 100", callback_data="amt_100"),
            ],
            [
                InlineKeyboardButton(text="⭐ 250", callback_data="amt_250"),
                InlineKeyboardButton(text="⭐ 500", callback_data="amt_500"),
            ],
            [InlineKeyboardButton(text="⬅️ В меню", callback_data="back_menu")],
        ]
    )


def welcome_text():
    return (
        "✨ <b>Магазин Telegram Stars</b>\n\n"
        f"💸 Прайс: <b>{PRICE} ₽</b> за 1 ⭐\n"
        f"📦 Минимум: <b>{MIN_STARS} ⭐</b>\n"
        "💳 Оплата: перевод по СБП\n\n"
        "Жми кнопку ниже — оформим за пару секунд 👇"
    )


@router.message(CommandStart())
async def start(m: Message):
    step.pop(m.from_user.id, None)
    await m.answer(welcome_text(), reply_markup=main_kb(), parse_mode="HTML")


@router.callback_query(F.data == "back_menu")
async def back_menu(c: CallbackQuery):
    step.pop(c.from_user.id, None)
    await c.message.edit_text(welcome_text(), reply_markup=main_kb(), parse_mode="HTML")


@router.callback_query(F.data == "faq")
async def faq(c: CallbackQuery):
    kb = InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="⬅️ Назад в меню", callback_data="back_menu")]]
    )
    txt = (
        "💬 <b>Как всё устроено:</b>\n\n"
        "1️⃣ Выбираешь пачку звёзд или пишешь своё число.\n"
        "2️⃣ Указываешь <b>@username</b> — себе или другу.\n"
        "3️⃣ Переводишь точную сумму по СБП и <b>обязательно кидаешь скрин чека</b> в чат.\n"
        "4️⃣ Жмёшь <b>«Я оплатил»</b> — после проверки звёзды сразу летят получателю 🚀"
    )
    await c.message.edit_text(txt, reply_markup=kb, parse_mode="HTML")


@router.callback_query(F.data == "support")
async def support(c: CallbackQuery):
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"👨‍💻 Написать @{SUPPORT_USERNAME}",
                    url=f"https://t.me/{SUPPORT_USERNAME}",
                )
            ],
            [InlineKeyboardButton(text="⬅️ Назад в меню", callback_data="back_menu")],
        ]
    )
    txt = (
        "🆘 <b>Поддержка</b>\n\n"
        "Возник вопрос по заказу, оплате или зависла заявка?\n"
        f"Пиши напрямую саппорту: @{SUPPORT_USERNAME}\n\n"
        "💡 Чтобы разобрались быстрее, сразу скинь номер заявки и чек перевода."
    )
    await c.message.edit_text(txt, reply_markup=kb, parse_mode="HTML")


@router.callback_query(F.data == "buy")
async def buy(c: CallbackQuery):
    step[c.from_user.id] = {"stage": "qty"}
    txt = (
        "⚡ <b>Сколько звёзд берём?</b>\n\n"
        "Выбери готовый пакет ниже или просто напиши нужное число в чат "
        f"(от <b>{MIN_STARS} ⭐</b>):"
    )
    await c.message.edit_text(txt, reply_markup=preset_kb(), parse_mode="HTML")


@router.callback_query(F.data.startswith("amt_"))
async def preset_amount(c: CallbackQuery):
    qty = int(c.data.split("_")[1])
    await ask_username(c.message, c.from_user.id, c.from_user.username, qty, edit=True)


@router.message(F.photo)
async def handle_photo(m: Message):
    uid = m.from_user.id
    st = step.get(uid)
    if not st or st.get("stage") != "pay":
        await m.answer("📸 Чтобы прикрепить чек, сначала оформи заказ через /start.")
        return

    st["photo_id"] = m.photo[-1].file_id
    await send_bill(m, uid, st["qty"], st["name"], edit=False)


@router.message()
async def texts(m: Message):
    uid = m.from_user.id
    st = step.get(uid)
    if not st:
        return

    if st["stage"] == "qty":
        if not m.text or not m.text.isdigit():
            await m.answer(
                f"👀 Нужны просто цифры, например <b>100</b> (от {MIN_STARS}):",
                parse_mode="HTML",
            )
            return
        qty = int(m.text)
        if qty < MIN_STARS:
            await m.answer(
                f"🤏 Маловато — минимум <b>{MIN_STARS} ⭐</b>. Напиши число побольше:",
                parse_mode="HTML",
            )
            return
        await ask_username(m, uid, m.from_user.username, qty, edit=False)
        return

    if st["stage"] == "who":
        name = (m.text or "").strip().lstrip("@")
        if len(name) < 4 or " " in name:
            await m.answer(
                "🤔 Что-то не похоже на юзернейм. Скинь <b>@username</b> (например, <code>@durov</code>):",
                parse_mode="HTML",
            )
            return
        await send_bill(m, uid, st["qty"], name, edit=False)
        return

    if st["stage"] == "pay":
        await m.answer(
            "📸 Без скриншота чека заказ не отправить! Пришли <b>фото/скриншот</b> перевода в этот чат:",
            parse_mode="HTML",
        )


async def ask_username(m: Message, uid: int, sender_username: str | None, qty: int, edit: bool):
    step[uid] = {"stage": "who", "qty": qty}
    rows = []
    if sender_username:
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"🙋‍♂️ На свой (@{sender_username})",
                    callback_data=f"u_{sender_username}",
                )
            ]
        )
    rows.append([InlineKeyboardButton(text="⬅️ Изменить количество", callback_data="buy")])
    rows.append([InlineKeyboardButton(text="❌ Отменить", callback_data="cancel")])
    kb = InlineKeyboardMarkup(inline_keyboard=rows)
    txt = (
        f"✨ Выбрано: <b>{qty} ⭐</b>\n\n"
        "Кому отправляем? Напиши <b>@username</b> сообщением или жми кнопку ниже 👇"
    )
    if edit:
        await m.edit_text(txt, reply_markup=kb, parse_mode="HTML")
    else:
        await m.answer(txt, reply_markup=kb, parse_mode="HTML")


@router.callback_query(F.data.startswith("u_"))
async def who_btn(c: CallbackQuery):
    uid = c.from_user.id
    st = step.get(uid)
    if not st or st.get("stage") != "who":
        return
    await send_bill(c.message, uid, st["qty"], c.data[2:], edit=True)


@router.callback_query(F.data == "change_who")
async def change_who(c: CallbackQuery):
    uid = c.from_user.id
    st = step.get(uid)
    if not st or "qty" not in st:
        return
    await ask_username(c.message, uid, c.from_user.username, st["qty"], edit=True)


async def send_bill(m: Message, uid: int, qty: int, name: str, edit: bool):
    await m.bot.send_chat_action(chat_id=m.chat.id, action="typing")
    rub = round(qty * PRICE, 2)
    prev_photo = step.get(uid, {}).get("photo_id")
    step[uid] = {
        "stage": "pay",
        "qty": qty,
        "name": name,
        "rub": rub,
        "photo_id": prev_photo,
    }

    rows = []
    if prev_photo:
        rows.append([InlineKeyboardButton(text="✅ Я оплатил (отправить заявку)", callback_data="paid")])
        photo_block = "📎 Чек: <b>прикреплён ✅</b> (можешь скинуть другое фото, чтобы заменить)\n\n"
        footer = "Всё готово — жми <b>«Я оплатил»</b> 👇"
    else:
        photo_block = "📎 Чек: <b>ожидается фото ❌</b>\n\n"
        footer = "📸 Переведи точную сумму и <b>отправь скриншот чека прямо сюда в чат</b>, чтобы появилась кнопка подтверждения!"

    rows.append([InlineKeyboardButton(text="✏️ Поменять получателя", callback_data="change_who")])
    rows.append([InlineKeyboardButton(text="❌ Отменить", callback_data="cancel")])
    kb = InlineKeyboardMarkup(inline_keyboard=rows)

    txt = (
        "🧾 <b>Счёт на оплату</b>\n\n"
        f"⭐ Объём: <b>{qty} ⭐</b>\n"
        f"👤 Получатель: <b>@{name}</b>\n"
        f"💰 К переводу: <b>{rub} ₽</b>\n"
        f"{photo_block}"
        f"🏦 <b>Куда переводить:</b>\n{PAY}\n\n"
        f"{footer}"
    )
    if edit:
        await m.edit_text(txt, reply_markup=kb, parse_mode="HTML")
    else:
        await m.answer(txt, reply_markup=kb, parse_mode="HTML")


@router.callback_query(F.data == "paid")
async def paid_btn(c: CallbackQuery):
    global num
    uid = c.from_user.id
    st = step.get(uid)
    if not st or st.get("stage") != "pay":
        return

    photo_id = st.get("photo_id")
    if not photo_id:
        await c.answer("Сначала отправь скриншот чека в чат!", show_alert=True)
        return

    step.pop(uid, None)
    oid = num
    num += 1
    orders[oid] = {
        "uid": uid,
        "buyer": f"@{c.from_user.username}" if c.from_user.username else f"ID {uid}",
        "name": st["name"],
        "qty": st["qty"],
        "rub": st["rub"],
        "open": True,
    }
    await c.message.edit_text(
        f"⏳ <b>Заявка #{oid} улетела на проверку!</b>\n\n"
        "Чек передан админу. Как только подтвердим — сразу пришлю уведомление сюда 🔔",
        parse_mode="HTML",
    )
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Подтвердить", callback_data=f"yes_{oid}"),
                InlineKeyboardButton(text="❌ Отклонить", callback_data=f"no_{oid}"),
            ]
        ]
    )
    admin_text = (
        f"🔔 <b>Новая заявка #{oid}</b>\n\n"
        f"👤 Покупатель: <b>{orders[oid]['buyer']}</b> (<code>{uid}</code>)\n"
        f"🎯 Получатель: <b>@{st['name']}</b>\n"
        f"⭐ Звёзд: <b>{st['qty']} ⭐</b>\n"
        f"💰 Сумма: <b>{st['rub']} ₽</b>"
    )

    await bot.send_photo(
        ADMIN,
        photo=photo_id,
        caption=admin_text,
        reply_markup=kb,
        parse_mode="HTML",
    )


@router.callback_query(F.data == "cancel")
async def cancel_btn(c: CallbackQuery):
    step.pop(c.from_user.id, None)
    await c.message.edit_text(
        "👌 Заказ отменён.\n\n" + welcome_text(),
        reply_markup=main_kb(),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("yes_"))
async def yes_btn(c: CallbackQuery):
    if c.from_user.id != ADMIN:
        return
    oid = int(c.data.split("_")[1])
    o = orders.get(oid)
    if not o or not o["open"]:
        await c.answer("Уже обработано", show_alert=True)
        return
    o["open"] = False
    await c.message.edit_caption(
        caption=(c.message.caption or "") + "\n\n✅ <b>ВЫДАНО (тест)</b>",
        parse_mode="HTML",
    )
    await bot.send_message(
        o["uid"],
        f"🚀 <b>Готово!</b>\n\n"
        f"Платёж подтверждён, <b>{o['qty']} ⭐</b> отправлены для <b>@{o['name']}</b> 🎉",
        parse_mode="HTML",
    )
    await c.answer("Подтверждено")


@router.callback_query(F.data.startswith("no_"))
async def no_btn(c: CallbackQuery):
    if c.from_user.id != ADMIN:
        return
    oid = int(c.data.split("_")[1])
    o = orders.get(oid)
    if not o or not o["open"]:
        await c.answer("Уже обработано", show_alert=True)
        return
    o["open"] = False
    await c.message.edit_caption(
        caption=(c.message.caption or "") + "\n\n❌ <b>ОТКЛОНЕНО</b>",
        parse_mode="HTML",
    )
    await bot.send_message(
        o["uid"],
        f"😕 <b>Заявка #{oid} отклонена.</b>\n\n"
        f"Если деньги уже списались, напиши в поддержку @{SUPPORT_USERNAME} — разберёмся!",
        parse_mode="HTML",
    )
    await c.answer("Отклонено")


async def main():
    dp.include_router(router)
    print("Бот запущен!")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())