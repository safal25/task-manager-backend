from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import ColumnElement, and_, case, or_, select
from sqlalchemy.orm import Session

from app.auth import require_token
from app.db import get_db
from app.models import Task, TaskStatus
from app.schemas import TaskCreate, TaskGroup, TaskGroupPage, TaskOut, TaskUpdate

router = APIRouter(prefix="/tasks", tags=["tasks"], dependencies=[Depends(require_token)])


def _get_or_404(db: Session, task_id: int) -> Task:
    task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Task not found")
    return task


@router.get("", response_model=list[TaskOut])
def list_tasks(
    on: date | None = Query(None, alias="date", description="Tasks due on this date"),
    from_: date | None = Query(None, alias="from", description="Range start (inclusive)"),
    to: date | None = Query(None, description="Range end (inclusive)"),
    task_status: TaskStatus | None = Query(None, alias="status", description="Filter by status"),
    db: Session = Depends(get_db),
) -> list[Task]:
    stmt = select(Task)
    if on is not None:
        stmt = stmt.where(Task.due_date == on)
    if from_ is not None:
        stmt = stmt.where(Task.due_date >= from_)
    if to is not None:
        stmt = stmt.where(Task.due_date <= to)
    if task_status is not None:
        stmt = stmt.where(Task.status == task_status)
    stmt = stmt.order_by(Task.due_date, Task.created_at)
    return list(db.scalars(stmt))


# --- View endpoints. Declared before /{task_id} so "home" etc. aren't parsed as an id. ---
#
# "today" comes from the client: the server runs in UTC, but the user's day is local.

OPEN_STATUSES = (TaskStatus.BACKLOG, TaskStatus.IN_PROGRESS)


def _today(today: date | None) -> date:
    return today if today is not None else date.today()


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _grouped_page(
    db: Session,
    filters: list[ColumnElement[bool]],
    cursor: date | None,
    limit: int,
    descending: bool,
) -> TaskGroupPage:
    """Paginate by distinct due dates (keyset on the date), returning whole date groups."""
    conds = list(filters)
    if cursor is not None:
        conds.append(Task.due_date < cursor if descending else Task.due_date > cursor)
    order = Task.due_date.desc() if descending else Task.due_date.asc()

    dates = list(
        db.scalars(select(Task.due_date).where(*conds).distinct().order_by(order).limit(limit + 1))
    )
    has_more = len(dates) > limit
    dates = dates[:limit]
    if not dates:
        return TaskGroupPage(groups=[])

    tasks = db.scalars(
        select(Task).where(*filters, Task.due_date.in_(dates)).order_by(Task.created_at)
    )
    by_date: dict[date, list[Task]] = {d: [] for d in dates}
    for t in tasks:
        by_date[t.due_date].append(t)
    return TaskGroupPage(
        groups=[TaskGroup(date=d, tasks=ts) for d, ts in by_date.items()],
        next_cursor=dates[-1] if has_more else None,
    )


@router.get("/home", response_model=list[TaskOut])
def home_tasks(
    today: date | None = Query(None, description="The client's local date"),
    db: Session = Depends(get_db),
) -> list[Task]:
    """Today's tasks plus overdue open tasks: overdue, today open, today completed, cancelled."""
    today = _today(today)
    rank = case(
        (Task.due_date < today, 0),
        (Task.status.in_(OPEN_STATUSES), 1),
        (Task.status == TaskStatus.COMPLETED, 2),
        else_=3,
    )
    stmt = (
        select(Task)
        .where(
            or_(
                and_(Task.due_date < today, Task.status.in_(OPEN_STATUSES)),
                Task.due_date == today,
            )
        )
        .order_by(rank, Task.due_date, Task.created_at)
    )
    return list(db.scalars(stmt))


@router.get("/upcoming", response_model=TaskGroupPage)
def upcoming_tasks(
    today: date | None = Query(None, description="The client's local date"),
    q: str | None = Query(None, max_length=200, description="Case-insensitive title search"),
    on: date | None = Query(None, alias="date", description="Only this (future) date"),
    cursor: date | None = Query(None, description="next_cursor from the previous page"),
    limit: int = Query(7, ge=1, le=31, description="Number of dates per page"),
    db: Session = Depends(get_db),
) -> TaskGroupPage:
    """Future tasks grouped by date, ascending."""
    filters: list[ColumnElement[bool]] = [Task.due_date > _today(today)]
    if q and q.strip():
        filters.append(Task.title.ilike(f"%{_escape_like(q.strip())}%", escape="\\"))
    if on is not None:
        filters.append(Task.due_date == on)
    return _grouped_page(db, filters, cursor, limit, descending=False)


@router.get("/past", response_model=TaskGroupPage)
def past_tasks(
    today: date | None = Query(None, description="The client's local date"),
    cursor: date | None = Query(None, description="next_cursor from the previous page"),
    limit: int = Query(7, ge=1, le=31, description="Number of dates per page"),
    db: Session = Depends(get_db),
) -> TaskGroupPage:
    """Past tasks grouped by date, most recent first."""
    return _grouped_page(db, [Task.due_date < _today(today)], cursor, limit, descending=True)


@router.post("", response_model=TaskOut, status_code=status.HTTP_201_CREATED)
def create_task(body: TaskCreate, db: Session = Depends(get_db)) -> Task:
    task = Task(**body.model_dump())
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


@router.get("/{task_id}", response_model=TaskOut)
def get_task(task_id: int, db: Session = Depends(get_db)) -> Task:
    return _get_or_404(db, task_id)


@router.patch("/{task_id}", response_model=TaskOut)
def update_task(task_id: int, body: TaskUpdate, db: Session = Depends(get_db)) -> Task:
    task = _get_or_404(db, task_id)
    for field, value in body.model_dump(exclude_unset=True).items():
        if field in ("title", "due_date", "status") and value is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"{field} cannot be null")
        setattr(task, field, value)
    db.commit()
    db.refresh(task)
    return task


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(task_id: int, db: Session = Depends(get_db)) -> Response:
    task = _get_or_404(db, task_id)
    db.delete(task)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
