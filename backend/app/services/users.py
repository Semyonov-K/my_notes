import json
from urllib.parse import parse_qsl

from fastapi import Depends, Header
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.db import get_session
from backend.app.models.models import User


def read_telegram_user(init_data: str) -> tuple[int, str | None]:
    """Читаем заголовки. Они приходят строкой, parse_qsl как раз разбирает такие строки на
    ключ-значение."""
    # Сделать жОскую проверку, нужно проверять что конкретно нам пришло, так как можно подделать
    # Курсор предложил хороший вариант, но выглядит захардкожено, нужно разбирать
    parsed = dict(parse_qsl(init_data))
    user_data = json.loads(parsed["user"])
    return int(user_data["id"]), user_data.get("first_name")


async def get_current_user(
    session: AsyncSession = Depends(get_session),
    init_data: str = Header(alias="X-Telegram-Init-Data"),
) -> User:
    """Получаем текущего пользователя. Если такого нет в БД - добавляем.
    Header у аргумента init_data, потому что ищем телеграм-ид в заголовках у запросов,
    телега сама на бэкенд ничего не шлёт. Указанный элиас - какое конкретно поле ищем.
    """
    telegram_id, first_name = read_telegram_user(init_data)
    user = await session.scalar(select(User).where(User.telegram_id == telegram_id))
    if user is None:
        user = User(telegram_id=telegram_id, nickname=first_name)
        session.add(user)
        await session.commit()
    return user
