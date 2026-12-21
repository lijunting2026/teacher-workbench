"""今日工作台接口：总览、待办、收集箱与周工作简报。"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import User
from app.schemas.today import (
    InboxConvertOut,
    InboxCreateIn,
    InboxListOut,
    InboxOut,
    TodayOverviewOut,
    TodoCreateIn,
    TodoListOut,
    TodoOut,
    TodoUpdateIn,
    WeeklyBriefOut,
)
from app.services import today_service

router = APIRouter(prefix="/today", tags=["today"])


@router.get("/overview", response_model=TodayOverviewOut)
def get_overview(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return today_service.build_overview(db, user)


@router.get("/todos", response_model=TodoListOut)
def get_todos(
    include_done: bool = Query(default=False),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return today_service.list_todos(db, user, include_done=include_done)


@router.post("/todos", response_model=TodoOut)
def create_todo(
    payload: TodoCreateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return today_service.create_todo(
        db,
        user,
        title=payload.title,
        note=payload.note,
        due_date=payload.due_date,
        priority=payload.priority,
    )


@router.patch("/todos/{todo_id}", response_model=TodoOut)
def update_todo(
    todo_id: str,
    payload: TodoUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    fields = payload.model_dump(exclude_unset=True)
    return today_service.update_todo(
        db,
        user,
        todo_id,
        title=fields.get("title"),
        note=fields.get("note"),
        due_date=fields.get("due_date"),
        due_date_provided="due_date" in fields,
        priority=fields.get("priority"),
        status=fields.get("status"),
    )


@router.delete("/todos/{todo_id}")
def delete_todo(
    todo_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return today_service.delete_todo(db, user, todo_id)


@router.get("/inbox", response_model=InboxListOut)
def get_inbox(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return today_service.list_inbox(db, user)


@router.post("/inbox", response_model=InboxOut)
def create_inbox(
    payload: InboxCreateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return today_service.create_inbox(db, user, content=payload.content)


@router.post("/inbox/{inbox_id}/convert", response_model=InboxConvertOut)
def convert_inbox(
    inbox_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return today_service.convert_inbox(db, user, inbox_id)


@router.delete("/inbox/{inbox_id}")
def delete_inbox(
    inbox_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return today_service.delete_inbox(db, user, inbox_id)


@router.get("/weekly-brief", response_model=WeeklyBriefOut)
def get_weekly_brief(
    week_start: date | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return today_service.build_weekly_brief(db, user, week_start=week_start)
