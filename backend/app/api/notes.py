from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.db import get_session
from backend.app.models.models import Note, User, NoteStatus
from backend.app.schemas.notes import NoteView, NoteCreate
from backend.app.services.notes import get_note_from_db, get_notes_from_db
from backend.app.services.users import get_current_user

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


@router.get("/notes", response_model=list[NoteView])
async def get_notes(
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user)
) -> list[NoteView]:

    notes = await get_notes_from_db(session=session, telegram_id=user.telegram_id)
    return [NoteView.model_validate(note) for note in notes]


@router.get("/notes/{note_id}", response_model=NoteView)
async def get_note(
    note_id: int,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user)
) -> NoteView:

    note = await get_note_from_db(note_id=note_id, session=session, telegram_id=user.telegram_id)
    if note is None:
        raise HTTPException(status_code=404, detail="Заметка не найдена")
    return NoteView.model_validate(note)


@router.patch("/notes/{note_id}", response_model=NoteView)
async def patch_note(
    note_id: int,
    data_note: NoteCreate,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user)
) -> NoteView:

    note = await get_note_from_db(note_id=note_id, session=session, telegram_id=user.telegram_id)
    if note is None:
        raise HTTPException(status_code=404, detail="Заметка не найдена")

    note.title = data_note.title
    note.description = data_note.description
    note.deadline_date = data_note.deadline_date
    await session.commit()
    await session.refresh(note)
    return NoteView.model_validate(note)


@router.post("/notes/{note_id}/done", response_model=NoteView)
async def done_note(
    note_id: int,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user)
) -> NoteView:

    note = await get_note_from_db(note_id=note_id, session=session, telegram_id=user.telegram_id)
    if note is None:
        raise HTTPException(status_code=404, detail="Заметка не найдена")

    note.status = NoteStatus.done
    await session.commit()
    await session.refresh(note)
    return NoteView.model_validate(note)

