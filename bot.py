import asyncio
import os
import time
from aiogram import Bot, Dispatcher, F, Router
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.filters import CommandStart
from aiogram.types import (
    CallbackQuery,
    FSInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InputMediaPhoto,
    Message,
)
from fragment_api_lib.v3 import FragmentAPIv3

TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMIN = int(os.getenv("ADMIN_ID", "8355363043"))
SUPPORT_USERNAME = os.getenv("SUPPORT_USERNAME", "NUBvs67").lstrip("@")
CHANNEL_USERNAME = os.getenv("CHANNEL_USERNAME", "pacric176").lstrip("@")
PRICE = float(os.getenv("STAR_PRICE", "1.55"))
MIN_STARS = int(os.getenv("MIN_STARS", "50"))
PAY = os.getenv(
    "PAY_DETAILS",
    "Ozon Банк (СБП): +7 927 007-24-58",
)

# Положи файл image_2a9edf.jpg рядом с bot.py в репо или задай BANNER_FILE / URL / file_id в env
BANNER_FILE = os.getenv("BANNER_FILE", "image_2a9edf.jpg").strip()

TON_SEED = os.getenv("TON_SEED", "").strip()
WALLET_TYPE = os.getenv("WALLET_TYPE", "v5r1").strip()
FRAGMENT_COOKIES = os.getenv("FRAGMENT_COOKIES", "").strip() or None
MAX_TON_PER_ORDER = float(os.getenv("MAX_TON_PER_ORDER", "50"))

if not TOKEN:
    raise RuntimeError("Не задана переменная окружения BOT_TOKEN")

bot = Bot(token=TOKEN)
dp = Dispatcher()
router = Router()

orders: dict[int, dict] = {}
step: dict[int, dict] = {}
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


def buy_stars_sync(username: str, qty: int, order_id: int, ts: int) -> dict:
    api = get_fragment_client()
    return api.buy(
        "stars",
        username.lstrip("@"),
        qty,
        idempotency_key=f"starsbot:{order_id}:{ts}",
    )


def _banner_media(path_or_id: str = BANNER_FILE):
    if path_or_id.startswith(("http://", "https://")):
        return path_or_id
    if os.path.exists(path_or_id):
        return FSInputFile(path_or_id)
    return path_or_id


async def send_screen(
    m: Message,
    text: str,
    kb: InlineKeyboardMarkup | None = None,
    photo: str = BANNER_FILE,
    edit: bool = False,
):
    media = _banner_media(photo)

    if edit:
        try:
            await m.edit_media(
                media=InputMediaPhoto(media=media, caption=text, parse_mode="HTML"),
                reply_markup=kb,
            )
            return
        except TelegramBadRequest as e:
            if "message is not modified" in str(e):
                return
            try:
                await m.delete()
            except Exception:
                pass

    await m.answer_photo(
        photo=media,
        caption=text,
        reply_markup=kb,
        parse_mode="HTML",
    )


async def is_subscribed(uid: int) -> bool:
    try:
        member = await bot.get_chat_member(f"@{CHANNEL_USERNAME}", uid)
        return member.status in {"member", "administrator", "creator"}
    except TelegramForbiddenError:
        return True
    except Exception:
        return False


def sub_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="📢 Подписаться на канал",
                    url=f"https://t.me/{CHANNEL_USERNAME}",
                )
            ],
            [
                InlineKeyboardButton(
                    text="✅ Я подписался, пускайте!",
                    callback_data="check_sub",
                )
            ],
        ]
    )


def sub_text() -> str:
    return (
        "🚧 <b>Стоп-кран! Сначала подписка</b>\n\n"
        "<blockquote>"
        f"Чтобы залетать в магазин звёзд, подпишись на <b>@{CHANNEL_USERNAME}</b>.\n"
        "Там бывают дропы, акции и новости без скучных простыней."
        "</blockquote>\n"
        "Подписался — жми кнопку снизу 👇"
    )


def main_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="⚡ Зарядить звёзды", callback_data="buy")],
            [
                InlineKeyboardButton(text="🎲 Как работает", callback_data="faq"),
                InlineKeyboardButton(text="🆘 Саппорт", callback_data="support"),
            ],
            [
                InlineKeyboardButton(
                    text=f"📢 @{CHANNEL_USERNAME}",
                    url=f"https://t.me/{CHANNEL_USERNAME}",
                )
            ],
        ]
    )


def preset_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="50 ⭐", callback_data="amt_50"),
                InlineKeyboardButton(text="100 ⭐", callback_data="amt_100"),
            ],
            [
                InlineKeyboardButton(text="250 ⭐", callback_data="amt_250"),
                InlineKeyboardButton(text="500 ⭐", callback_data="amt_500"),
            ],
            [InlineKeyboardButton(text="🔥 1 000 ⭐", callback_data="amt_1000")],
            [InlineKeyboardButton(text="‹ В меню", callback_data="back_menu")],
        ]
    )


def welcome_text() -> str:
    return (
        "🌟 <b>Звёздный ларёк · Telegram Stars</b>\n\n"
        "<blockquote>"
        f"• Прайс: <b>{PRICE:.2f} ₽</b> за 1 ⭐\n"
        f"• Минимум: <b>{MIN_STARS} ⭐</b> (можно любое число)\n"
        "• Оплата: <b>Ozon Банк · СБП</b>\n"
        "• Доставка: <b>автоматом после чека</b>"
        "</blockquote>\n"
        "Выбирай пакет или жми «Зарядить звёзды» 🚀"
    )


@router.message(CommandStart())
async def start(m: Message):
    uid = m.from_user.id
    if not await is_subscribed(uid):
        await send_screen(m, sub_text(), sub_kb(), edit=False)
        return
    step.pop(uid, None)
    await send_screen(m, welcome_text(), main_kb(), edit=False)


@router.callback_query(F.data == "check_sub")
async def check_sub(c: CallbackQuery):
    uid = c.from_user.id
    if await is_subscribed(uid):
        step.pop(uid, None)
        await send_screen(c.message, welcome_text(), main_kb(), edit=True)
        await c.answer("Красава, добро пожаловать! ✨")
    else:
        await c.answer(
            f"Пока не вижу подписки на @{CHANNEL_USERNAME} 👀",
            show_alert=True,
        )


@router.callback_query(F.data == "back_menu")
async def back_menu(c: CallbackQuery):
    if not await is_subscribed(c.from_user.id):
        await send_screen(c.message, sub_text(), sub_kb(), edit=True)
        await c.answer()
        return
    step.pop(c.from_user.id, None)
    await send_screen(c.message, welcome_text(), main_kb(), edit=True)
    await c.answer()


@router.callback_query(F.data == "faq")
async def faq(c: CallbackQuery):
    kb = InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="‹ Назад", callback_data="back_menu")]]
    )
    txt = (
        "🎲 <b>Схема максимально простая</b>\n\n"
        "<blockquote>"
        "<b>1.</b> Берёшь готовый пакет или пишешь своё число\n"
        "<b>2.</b> Кидаешь <b>@username</b> (себе или другу)\n"
        "<b>3.</b> Переводишь по СБП на <b>Ozon Банк</b> и шлёшь скрин чека\n"
        "<b>4.</b> Подтверждаем — звёзды улетают сами ✨"
        "</blockquote>"
    )
    await send_screen(c.message, txt, kb, edit=True)
    await c.answer()


@router.callback_query(F.data == "support")
async def support(c: CallbackQuery):
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"Написать @{SUPPORT_USERNAME}",
                    url=f"https://t.me/{SUPPORT_USERNAME}",
                )
            ],
            [InlineKeyboardButton(text="‹ Назад", callback_data="back_menu")],
        ]
    )
    txt = (
        "🆘 <b>Саппорт на связи</b>\n\n"
        "<blockquote>"
        f"Пиши @{SUPPORT_USERNAME}\n"
        "Сразу скинь <b>номер заявки</b> и чек, чтобы не тянуть."
        "</blockquote>"
    )
    await send_screen(c.message, txt, kb, edit=True)
    await c.answer()


@router.callback_query(F.data == "buy")
async def buy(c: CallbackQuery):
    if not await is_subscribed(c.from_user.id):
        await send_screen(c.message, sub_text(), sub_kb(), edit=True)
        await c.answer()
        return
    step[c.from_user.id] = {"stage": "qty"}
    txt = (
        "⚡ <b>Сколько звёзд берём?</b>\n\n"
        "<blockquote>"
        "Жми на готовый пак ниже или просто напиши своё число в чат "
        f"(от <b>{MIN_STARS} ⭐</b>)."
        "</blockquote>"
    )
    await send_screen(c.message, txt, preset_kb(), edit=True)
    await c.answer()


@router.callback_query(F.data.startswith("amt_"))
async def preset_amount(c: CallbackQuery):
    if not await is_subscribed(c.from_user.id):
        await send_screen(c.message, sub_text(), sub_kb(), edit=True)
        await c.answer()
        return
    qty = int(c.data.split("_")[1])
    await ask_username(c.message, c.from_user.id, c.from_user.username, qty, edit=True)
    await c.answer()


@router.message(F.photo)
async def handle_photo(m: Message):
    uid = m.from_user.id
    if not await is_subscribed(uid):
        await send_screen(m, sub_text(), sub_kb(), edit=False)
        return
    st = step.get(uid)
    if not st or st.get("stage") != "pay":
        await m.answer(
            "Чек принят к сведению, но сначала начни заказ через /start 😉",
            parse_mode="HTML",
        )
        return

    st["photo_id"] = m.photo[-1].file_id
    await send_bill(m, uid, st["qty"], st["name"], edit=False)


@router.message(F.text)
async def texts(m: Message):
    uid = m.from_user.id
    if not await is_subscribed(uid):
        await send_screen(m, sub_text(), sub_kb(), edit=False)
        return
    st = step.get(uid)
    if not st:
        return

    if st["stage"] == "qty":
        raw = m.text.strip().replace(" ", "").replace("_", "")
        if not raw.isdigit():
            await m.answer(
                f"Давай просто число, например <code>150</code> (от {MIN_STARS}):",
                parse_mode="HTML",
            )
            return
        qty = int(raw)
        if qty < MIN_STARS:
            await m.answer(
                f"От <b>{MIN_STARS} ⭐</b> минимум, бро. Введи число побольше:",
                parse_mode="HTML",
            )
            return
        await ask_username(m, uid, m.from_user.username, qty, edit=False)
        return

    if st["stage"] == "who":
        name = m.text.strip().lstrip("@")
        if len(name) < 4 or " " in name:
            await m.answer(
                "Нужен нормальный <b>@username</b>, например <code>@durov</code>:",
                parse_mode="HTML",
            )
            return
        await send_bill(m, uid, st["qty"], name, edit=False)
        return

    if st["stage"] == "pay":
        await m.answer(
            "Жду <b>скриншот чека</b> картинкой — тогда откроется кнопка отправки 📸",
            parse_mode="HTML",
        )


async def ask_username(
    m: Message, uid: int, sender_username: str | None, qty: int, edit: bool
):
    step[uid] = {"stage": "who", "qty": qty}
    rows = []
    if sender_username:
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"🎯 Себе (@{sender_username})",
                    callback_data=f"u_{sender_username}",
                )
            ]
        )
    rows.append(
        [
            InlineKeyboardButton(text="‹ Сумма", callback_data="buy"),
            InlineKeyboardButton(text="✖ Отмена", callback_data="cancel"),
        ]
    )
    kb = InlineKeyboardMarkup(inline_keyboard=rows)
    txt = (
        "👤 <b>Кому шлём звёзды?</b>\n\n"
        "<blockquote>"
        f"• Объём: <b>{qty} ⭐</b>\n"
        f"• Итого: <b>{qty * PRICE:.2f} ₽</b>"
        "</blockquote>\n"
        "Напиши <b>@username</b> получателя или жми кнопку ниже:"
    )
    await send_screen(m, txt, kb, edit=edit)


@router.callback_query(F.data.startswith("u_"))
async def who_btn(c: CallbackQuery):
    uid = c.from_user.id
    st = step.get(uid)
    if not st or st.get("stage") != "who":
        await c.answer()
        return
    await send_bill(c.message, uid, st["qty"], c.data[2:], edit=True)
    await c.answer()


@router.callback_query(F.data == "change_who")
async def change_who(c: CallbackQuery):
    uid = c.from_user.id
    st = step.get(uid)
    if not st or "qty" not in st:
        await c.answer()
        return
    await ask_username(c.message, uid, c.from_user.username, st["qty"], edit=True)
    await c.answer()


async def send_bill(m: Message, uid: int, qty: int, name: str, edit: bool):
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
        rows.append(
            [InlineKeyboardButton(text="🚀 Я оплатил", callback_data="paid")]
        )
        status_line = "Чек: <b>прикреплён ✓</b>"
        hint = "Всё готово — жми <b>«Я оплатил»</b>."
    else:
        status_line = "Чек: <b>ждём скрин</b>"
        hint = "Кидай перевод и присылай <b>скриншот чека</b> прямо сюда."

    rows.append(
        [
            InlineKeyboardButton(text="✏️ Другой @username", callback_data="change_who"),
            InlineKeyboardButton(text="✖ Отмена", callback_data="cancel"),
        ]
    )
    kb = InlineKeyboardMarkup(inline_keyboard=rows)

    txt = (
        "🧾 <b>Счёт готов</b>\n\n"
        "<blockquote>"
        f"• Звёзд: <b>{qty} ⭐</b>\n"
        f"• Кому: <code>@{name}</code>\n"
        f"• К оплате: <b>{rub:.2f} ₽</b>\n"
        f"• {status_line}"
        "</blockquote>\n"
        f"🏦 <b>Реквизиты:</b>\n<code>{PAY}</code>\n\n"
        f"{hint}"
    )
    await send_screen(m, txt, kb, edit=edit)


@router.callback_query(F.data == "paid")
async def paid_btn(c: CallbackQuery):
    global num
    uid = c.from_user.id
    if not await is_subscribed(uid):
        await send_screen(c.message, sub_text(), sub_kb(), edit=True)
        await c.answer()
        return

    st = step.get(uid)
    if not st or st.get("stage") != "pay":
        await c.answer()
        return

    photo_id = st.get("photo_id")
    if not photo_id:
        await c.answer("Сначала скинь скриншот чека в чат!", show_alert=True)
        return

    step.pop(uid, None)
    oid = num
    num += 1
    ts = int(time.time())
    orders[oid] = {
        "uid": uid,
        "ts": ts,
        "buyer": f"@{c.from_user.username}" if c.from_user.username else f"ID {uid}",
        "name": st["name"],
        "qty": st["qty"],
        "rub": st["rub"],
        "status": "pending",
    }

    await send_screen(
        c.message,
        f"⏳ <b>Заявка #{oid} улетела на проверку</b>\n\n"
        "<blockquote>"
        f"• Пакет: <b>{st['qty']} ⭐</b>\n"
        f"• Получатель: <code>@{st['name']}</code>\n"
        f"• Сумма: <b>{st['rub']:.2f} ₽</b>"
        "</blockquote>\n"
        "Как только чек ок — звёзды пойдут автоматом.",
        InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="‹ В меню", callback_data="back_menu")]]
        ),
        edit=True,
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
        "<blockquote>"
        f"• Покупатель: <b>{orders[oid]['buyer']}</b> (<code>{uid}</code>)\n"
        f"• Получатель: <code>@{st['name']}</code>\n"
        f"• Объём: <b>{st['qty']} ⭐</b>\n"
        f"• Сумма: <b>{st['rub']:.2f} ₽</b>"
        "</blockquote>"
    )
    await bot.send_photo(
        ADMIN,
        photo=photo_id,
        caption=admin_text,
        reply_markup=kb,
        parse_mode="HTML",
    )
    await c.answer("Отправлено!")


@router.callback_query(F.data == "cancel")
async def cancel_btn(c: CallbackQuery):
    step.pop(c.from_user.id, None)
    await send_screen(
        c.message,
        "Отменили заказ.\n\n" + welcome_text(),
        main_kb(),
        edit=True,
    )
    await c.answer()


@router.callback_query(F.data.startswith("yes_"))
async def yes_btn(c: CallbackQuery):
    if c.from_user.id != ADMIN:
        await c.answer()
        return
    oid = int(c.data.split("_")[1])
    o = orders.get(oid)
    if not o or o["status"] != "pending":
        await c.answer("Уже обработано", show_alert=True)
        return

    o["status"] = "processing"
    await c.answer("Запускаю отправку...")
    await c.message.edit_caption(
        caption=(c.message.caption or "") + "\n\n⏳ <b>Отправка через Fragment...</b>",
        reply_markup=None,
        parse_mode="HTML",
    )

    try:
        res = await asyncio.to_thread(buy_stars_sync, o["name"], o["qty"], oid, o["ts"])
        if not res or not res.get("success"):
            raise RuntimeError(f"Ответ API без success: {res}")

        o["status"] = "done"
        tx_hash = res.get("transaction_hash") or "—"
        orders_info = res.get("orders") or []
        ref_id = (
            orders_info[0].get("ref_id")
            if orders_info and isinstance(orders_info[0], dict)
            else "—"
        )

        await c.message.edit_caption(
            caption=(
                f"✅ <b>Заявка #{oid} · Выдано</b>\n\n"
                "<blockquote>"
                f"• Покупатель: <b>{o['buyer']}</b> (<code>{o['uid']}</code>)\n"
                f"• Получатель: <code>@{o['name']}</code>\n"
                f"• Объём: <b>{o['qty']} ⭐</b>\n"
                f"• Сумма: <b>{o['rub']:.2f} ₽</b>"
                "</blockquote>\n"
                f"• Ref: <code>{ref_id}</code>\n"
                f"• TX: <code>{tx_hash}</code>"
            ),
            reply_markup=None,
            parse_mode="HTML",
        )
        await bot.send_message(
            o["uid"],
            f"🎉 <b>Готово! Заказ #{oid} улетел</b>\n\n"
            "<blockquote>"
            f"<b>{o['qty']} ⭐</b> уже отправлены для <code>@{o['name']}</code>."
            "</blockquote>",
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[
                    [InlineKeyboardButton(text="⚡ Зарядить ещё", callback_data="buy")]
                ]
            ),
            parse_mode="HTML",
        )
    except Exception as e:
        o["status"] = "needs_manual"
        await c.message.edit_caption(
            caption=(
                f"⚠️ <b>Заявка #{oid} · Ошибка автовыдачи</b>\n\n"
                "<blockquote>"
                f"• Покупатель: <b>{o['buyer']}</b> (<code>{o['uid']}</code>)\n"
                f"• Получатель: <code>@{o['name']}</code>\n"
                f"• Объём: <b>{o['qty']} ⭐</b>\n"
                f"• Сумма: <b>{o['rub']:.2f} ₽</b>"
                "</blockquote>\n"
                f"<code>{str(e)[:400]}</code>"
            ),
            reply_markup=None,
            parse_mode="HTML",
        )
        await bot.send_message(
            o["uid"],
            f"⏳ <b>Заявка #{oid} на ручной проверке</b>\n\n"
            "Оплату видим, но автоотправка затупила. "
            f"Напиши в @{SUPPORT_USERNAME} с номером заявки.",
            parse_mode="HTML",
        )


@router.callback_query(F.data.startswith("no_"))
async def no_btn(c: CallbackQuery):
    if c.from_user.id != ADMIN:
        await c.answer()
        return
    oid = int(c.data.split("_")[1])
    o = orders.get(oid)
    if not o or o["status"] != "pending":
        await c.answer("Уже обработано", show_alert=True)
        return
    o["status"] = "rejected"
    await c.message.edit_caption(
        caption=(c.message.caption or "") + "\n\n❌ <b>Отклонено</b>",
        reply_markup=None,
        parse_mode="HTML",
    )
    await bot.send_message(
        o["uid"],
        f"😕 <b>Заявка #{oid} отклонена</b>\n\n"
        f"Если деньги списались — пиши в @{SUPPORT_USERNAME}, разберёмся.",
        parse_mode="HTML",
    )
    await c.answer("Отклонено")


async def main():
    dp.include_router(router)
    print("Бот запущен!")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
