import asyncio
import os
from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import CommandStart
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from fragment_api_lib.v3 import FragmentAPIv3

TOKEN = os.getenv("BOT_TOKEN", "9065704112:AAGV1s73XMwtdwMhg7amLg0NXE_pKjCnuQo")
ADMIN = int(os.getenv("ADMIN_ID", "8355363043"))
SUPPORT_USERNAME = "NUBvs67"
PRICE = 1.85
MIN_STARS = 50
PAY = "СБП: +7 999 000-00-00 (Т-Банк)"

TON_SEED = os.getenv("TON_SEED", "").strip()
WALLET_TYPE = os.getenv("WALLET_TYPE", "v5r1").strip()
FRAGMENT_COOKIES = os.getenv("FRAGMENT_COOKIES", "").strip() or None
MAX_TON_PER_ORDER = float(os.getenv("MAX_TON_PER_ORDER", "50"))

bot = Bot(token=TOKEN)
dp = Dispatcher()
router = Router()

orders = {}
step = {}
num = 1


def get_fragment_client() -> FragmentAPIv3:
    if not TON_SEED:
        raise RuntimeError("Не задана переменная окружения TON_SEED")
    return FragmentAPIv3(
        mnemonic=TON_SEED,
        wallet_type=WALLET_TYPE,
        fragment_cookies=FRAGMENT_COOKIES,
        trust={"max_ton_per_order": MAX_TON_PER_ORDER},
    )


def buy_stars_sync(username: str, qty: int, order_id: int) -> dict:
    api = get_fragment_client()
    return api.buy(
        "stars",
        username.lstrip("@"),
        qty,
        idempotency_key=f"starsbot:{order_id}",
    )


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
        "✨ <b>Магазин Telegram Stars</b>\n"
        "<code>автовыдача после проверки чека</code>\n\n"
        f"• Прайс: <b>{PRICE} ₽</b> / 1 ⭐\n"
        f"• Минимум: <b>{MIN_STARS} ⭐</b>\n"
        "• Оплата: <b>СБП</b>\n\n"
        "Выбери действие ниже 👇"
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
        "💬 <b>Как всё устроено</b>\n\n"
        "1. Выбираешь пакет или своё число звёзд.\n"
        "2. Указываешь <b>@username</b> получателя.\n"
        "3. Переводишь по СБП и присылаешь <b>скрин чека</b>.\n"
        "4. После подтверждения админом звёзды улетают автоматом 🚀"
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
        f"Связь: @{SUPPORT_USERNAME}\n"
        "В сообщении сразу укажи <b>номер заявки</b> и приложи чек."
    )
    await c.message.edit_text(txt, reply_markup=kb, parse_mode="HTML")


@router.callback_query(F.data == "buy")
async def buy(c: CallbackQuery):
    step[c.from_user.id] = {"stage": "qty"}
    txt = (
        "⚡ <b>Выбор объёма</b>\n\n"
        "Нажми на готовый пакет или отправь число сообщением "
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
                f"🤏 Минимум <b>{MIN_STARS} ⭐</b>. Введи число побольше:",
                parse_mode="HTML",
            )
            return
        await ask_username(m, uid, m.from_user.username, qty, edit=False)
        return

    if st["stage"] == "who":
        name = (m.text or "").strip().lstrip("@")
        if len(name) < 4 or " " in name:
            await m.answer(
                "🤔 Укажи корректный <b>@username</b> (например, <code>@durov</code>):",
                parse_mode="HTML",
            )
            return
        await send_bill(m, uid, st["qty"], name, edit=False)
        return

    if st["stage"] == "pay":
        await m.answer(
            "📸 Пришли <b>скриншот чека</b> фото-сообщением, чтобы появилась кнопка отправки.",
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
        f"✨ Пакет: <b>{qty} ⭐</b>\n\n"
        "Кому отправляем? Напиши <b>@username</b> или выбери кнопку ниже 👇"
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
        photo_block = "📎 Чек: <b>прикреплён ✅</b> (можно заменить другим фото)\n\n"
        footer = "Жми <b>«Я оплатил»</b> для отправки заявки 👇"
    else:
        photo_block = "📎 Чек: <b>ожидается фото ❌</b>\n\n"
        footer = "📸 Переведи сумму и отправь <b>скриншот чека</b> в этот чат."

    rows.append([InlineKeyboardButton(text="✏️ Поменять получателя", callback_data="change_who")])
    rows.append([InlineKeyboardButton(text="❌ Отменить", callback_data="cancel")])
    kb = InlineKeyboardMarkup(inline_keyboard=rows)

    txt = (
        "🧾 <b>Счёт на оплату</b>\n\n"
        f"• Объём: <b>{qty} ⭐</b>\n"
        f"• Получатель: <code>@{name}</code>\n"
        f"• К оплате: <b>{rub} ₽</b>\n"
        f"{photo_block}"
        f"🏦 <b>Реквизиты:</b>\n<code>{PAY}</code>\n\n"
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
        "status": "pending",
    }
    await c.message.edit_text(
        f"⏳ <b>Заявка #{oid} отправлена на проверку</b>\n\n"
        "После подтверждения оплаты звёзды уйдут автоматически 🔔",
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
        f"🔔 <b>Заявка #{oid}</b>\n\n"
        f"• Покупатель: <b>{orders[oid]['buyer']}</b> (<code>{uid}</code>)\n"
        f"• Получатель: <code>@{st['name']}</code>\n"
        f"• Объём: <b>{st['qty']} ⭐</b>\n"
        f"• Сумма: <b>{st['rub']} ₽</b>"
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
    if not o or o["status"] != "pending":
        await c.answer("Уже обработано", show_alert=True)
        return

    o["status"] = "processing"
    await c.answer("Отправляю звёзды...")
    await c.message.edit_caption(
        caption=(c.message.caption or "") + "\n\n⏳ <b>Отправка через Fragment API...</b>",
        parse_mode="HTML",
    )

    try:
        res = await asyncio.to_thread(buy_stars_sync, o["name"], o["qty"], oid)
        if not res or not res.get("success"):
            raise RuntimeError(f"Ответ API без success: {res}")

        o["status"] = "done"
        tx_hash = res.get("transaction_hash") or "—"
        orders_info = res.get("orders") or []
        ref_id = orders_info[0].get("ref_id") if orders_info and isinstance(orders_info[0], dict) else "—"

        await c.message.edit_caption(
            caption=(
                f"🔔 <b>Заявка #{oid}</b>\n\n"
                f"• Покупатель: <b>{o['buyer']}</b> (<code>{o['uid']}</code>)\n"
                f"• Получатель: <code>@{o['name']}</code>\n"
                f"• Объём: <b>{o['qty']} ⭐</b>\n"
                f"• Сумма: <b>{o['rub']} ₽</b>\n\n"
                f"✅ <b>ВЫДАНО АВТОМАТОМ</b>\n"
                f"• Ref: <code>{ref_id}</code>\n"
                f"• TX: <code>{tx_hash}</code>"
            ),
            parse_mode="HTML",
        )
        await bot.send_message(
            o["uid"],
            f"🚀 <b>Готово!</b>\n\n"
            f"Платёж по заявке <b>#{oid}</b> подтверждён, "
            f"<b>{o['qty']} ⭐</b> отправлены для <code>@{o['name']}</code> 🎉",
            parse_mode="HTML",
        )
    except Exception as e:
        o["status"] = "needs_manual"
        await c.message.edit_caption(
            caption=(
                f"🔔 <b>Заявка #{oid}</b>\n\n"
                f"• Покупатель: <b>{o['buyer']}</b> (<code>{o['uid']}</code>)\n"
                f"• Получатель: <code>@{o['name']}</code>\n"
                f"• Объём: <b>{o['qty']} ⭐</b>\n"
                f"• Сумма: <b>{o['rub']} ₽</b>\n\n"
                f"⚠️ <b>ОШИБКА АВТОВЫДАЧИ (нужна ручная проверка)</b>\n"
                f"<code>{str(e)[:400]}</code>"
            ),
            parse_mode="HTML",
        )
        await bot.send_message(
            o["uid"],
            f"⏳ <b>Заявка #{oid} на доп. проверке.</b>\n\n"
            f"Платёж принят, но автоотправка сейчас задержалась. Напиши в @{SUPPORT_USERNAME} с номером заявки.",
            parse_mode="HTML",
        )


@router.callback_query(F.data.startswith("no_"))
async def no_btn(c: CallbackQuery):
    if c.from_user.id != ADMIN:
        return
    oid = int(c.data.split("_")[1])
    o = orders.get(oid)
    if not o or o["status"] != "pending":
        await c.answer("Уже обработано", show_alert=True)
        return
    o["status"] = "rejected"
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

