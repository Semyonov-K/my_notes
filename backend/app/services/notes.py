from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.db import get_session
from models import Note


async def get_notes_from_db(
    telegram_id: int,
    session: AsyncSession = Depends(get_session),
) -> list[Note]:
    notes = (
        await session.scalars(
            select(Note).where(Note.user_id == telegram_id)
        )
    ).all()
    return list(notes)
