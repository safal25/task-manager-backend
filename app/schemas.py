import datetime as dt
from datetime import UTC, date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models import TaskStatus


class TaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    notes: str | None = None
    due_date: date
    status: TaskStatus = TaskStatus.BACKLOG


class TaskUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    notes: str | None = None
    due_date: date | None = None
    status: TaskStatus | None = None


class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    notes: str | None
    due_date: date
    status: TaskStatus
    created_at: datetime
    updated_at: datetime

    @field_validator("created_at", "updated_at")
    @classmethod
    def _assume_utc(cls, v: datetime) -> datetime:
        # SQLite drops tzinfo; values are always stored as UTC.
        return v if v.tzinfo else v.replace(tzinfo=UTC)


class LoginRequest(BaseModel):
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TaskGroup(BaseModel):
    date: dt.date
    tasks: list[TaskOut]


class TaskGroupPage(BaseModel):
    groups: list[TaskGroup]
    # Pass back as `cursor` to fetch the next batch of dates; null when there are no more.
    next_cursor: dt.date | None = None
