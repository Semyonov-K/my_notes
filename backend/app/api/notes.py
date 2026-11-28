from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from core.db import get_session
from models import Note, User
from schemas.notes import NoteView, NoteCreate
from services.users import get_current_user

router = APIRouter()


@router.post("/notes", response_model=NoteView)
async def create_note(
        data_note: NoteCreate,
        session: AsyncSession = Depends(get_session),
        user: User = Depends(get_current_user)
) -> NoteView:
    note = Note(
        user_id=user.telegram_id,
        title=data_note.title,
        description=data_note.description,
        deadline_date=data_note.deadline_date,
    )
    session.add(note)
    await session.commit()
    await session.refresh(note)
    return NoteView.model_validate(note)
