from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.db import get_session
from backend.app.models.models import Note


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


async def get_note_from_db(
    note_id: int,
    telegram_id: int,
    session: AsyncSession = Depends(get_session),
) -> Note | None:

    note = await session.scalar(
        select(Note).where(Note.user_id == telegram_id, Note.id == note_id)
    )
    return note

