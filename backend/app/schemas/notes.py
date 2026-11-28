from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field
from backend.app.models.models import NoteStatus


class NoteCreate(BaseModel):
    title: str = Field(max_length=100)
    description: str | None = None
    deadline_date: datetime | None = None


class NoteView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str | None = None
    deadline_date: datetime | None = None
    status: NoteStatus
