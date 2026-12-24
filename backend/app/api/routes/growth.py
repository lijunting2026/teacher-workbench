"""成长与总结模块 API：档案、提醒、教育活动、课后复盘与工作总结。"""

from __future__ import annotations

from urllib.parse import quote

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import User
from app.schemas.growth import (
    ActivityImageOut,
    AfterClassReflectionCreateIn,
    AfterClassReflectionOut,
    AfterClassReflectionUpdateIn,
    EducationActivityCreateIn,
    EducationActivityOut,
    EducationActivityUpdateIn,
    GrowthOverviewOut,
    GrowthRecordCreateIn,
    GrowthRecordOut,
    GrowthRecordUpdateIn,
    GrowthReminderOut,
    SummaryPolishOut,
    WorkSummaryDetailOut,
    WorkSummaryGenerateIn,
    WorkSummaryOut,
    WorkSummaryUpdateIn,
)
from app.services import growth_service

router = APIRouter(prefix="/growth", tags=["growth"])


@router.get("/overview", response_model=GrowthOverviewOut)
def get_overview(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return growth_service.build_overview(db, user=user)


# ---------------------------------------------------------------------------
# 成长档案与提醒
# ---------------------------------------------------------------------------


@router.get("/records", response_model=list[GrowthRecordOut])
def list_records(
    record_type: str | None = Query(default=None),
    verification_status: str | None = Query(default=None),
    search: str = Query(default=""),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    return growth_service.list_records(
        db,
        user=user,
        record_type=record_type,
        verification_status=verification_status,
        search=search,
    )


@router.post("/records", response_model=GrowthRecordOut)
def create_record(
    payload: GrowthRecordCreateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return growth_service.create_record(db, user=user, payload=payload.model_dump())


@router.patch("/records/{record_id}", response_model=GrowthRecordOut)
def update_record(
    record_id: str,
    payload: GrowthRecordUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return growth_service.update_record(
        db,
        user=user,
        record_id=record_id,
        payload=payload.model_dump(exclude_unset=True),
    )


@router.delete("/records/{record_id}")
def delete_record(
    record_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, bool]:
    return growth_service.delete_record(db, user=user, record_id=record_id)


@router.get("/reminders", response_model=list[GrowthReminderOut])
def list_reminders(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    return growth_service.list_reminders(db, user=user, sync_notifications=True)


# ---------------------------------------------------------------------------
# 教育活动与过程图片
# ---------------------------------------------------------------------------


@router.get("/activities", response_model=list[EducationActivityOut])
def list_activities(
    search: str = Query(default=""),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    return growth_service.list_activities(db, user=user, search=search)


@router.post("/activities", response_model=EducationActivityOut)
def create_activity(
    payload: EducationActivityCreateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return growth_service.create_activity(db, user=user, payload=payload.model_dump())


@router.patch("/activities/{activity_id}", response_model=EducationActivityOut)
def update_activity(
    activity_id: str,
    payload: EducationActivityUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return growth_service.update_activity(
        db,
        user=user,
        activity_id=activity_id,
        payload=payload.model_dump(exclude_unset=True),
    )


@router.delete("/activities/{activity_id}")
def delete_activity(
    activity_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, bool]:
    return growth_service.delete_activity(db, user=user, activity_id=activity_id)


@router.post("/activities/{activity_id}/images", response_model=ActivityImageOut)
async def upload_activity_image(
    activity_id: str,
    request: Request,
    filename: str = Query(default="activity-image.jpg"),
    caption: str = Query(default=""),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    content = await request.body()
    return growth_service.upload_activity_image(
        db,
        user=user,
        activity_id=activity_id,
        filename=filename,
        content=content,
        content_type=request.headers.get("content-type", ""),
        caption=caption,
    )


@router.get("/activities/{activity_id}/images/{image_id}/file")
def get_activity_image_file(
    activity_id: str,
    image_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    image, path = growth_service.get_activity_image_file(
        db,
        user=user,
        activity_id=activity_id,
        image_id=image_id,
    )
    return Response(
        content=path.read_bytes(),
        media_type=image.content_type,
        headers={"Cache-Control": "private, max-age=60"},
    )


@router.delete("/activities/{activity_id}/images/{image_id}")
def delete_activity_image(
    activity_id: str,
    image_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, bool]:
    return growth_service.delete_activity_image(
        db,
        user=user,
        activity_id=activity_id,
        image_id=image_id,
    )


# ---------------------------------------------------------------------------
# 课后复盘
# ---------------------------------------------------------------------------


@router.get("/reflections", response_model=list[AfterClassReflectionOut])
def list_reflections(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    return growth_service.list_reflections(db, user=user)


@router.post("/reflections", response_model=AfterClassReflectionOut)
def create_reflection(
    payload: AfterClassReflectionCreateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return growth_service.create_reflection(db, user=user, payload=payload.model_dump())


@router.patch("/reflections/{reflection_id}", response_model=AfterClassReflectionOut)
def update_reflection(
    reflection_id: str,
    payload: AfterClassReflectionUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return growth_service.update_reflection(
        db,
        user=user,
        reflection_id=reflection_id,
        payload=payload.model_dump(exclude_unset=True),
    )


@router.delete("/reflections/{reflection_id}")
def delete_reflection(
    reflection_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, bool]:
    return growth_service.delete_reflection(db, user=user, reflection_id=reflection_id)


# ---------------------------------------------------------------------------
# 工作总结、证据与导出
# ---------------------------------------------------------------------------


@router.get("/summaries", response_model=list[WorkSummaryOut])
def list_summaries(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    return growth_service.list_summaries(db, user=user)


@router.post("/summaries", response_model=WorkSummaryDetailOut)
def generate_summary(
    payload: WorkSummaryGenerateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return growth_service.generate_summary(
        db,
        user=user,
        period_type=payload.period_type,
        period_start=payload.period_start,
        period_end=payload.period_end,
        title=payload.title,
    )


@router.get("/summaries/{summary_id}", response_model=WorkSummaryDetailOut)
def get_summary_detail(
    summary_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return growth_service.get_summary_detail(db, user=user, summary_id=summary_id)


@router.patch("/summaries/{summary_id}", response_model=WorkSummaryDetailOut)
def update_summary(
    summary_id: str,
    payload: WorkSummaryUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return growth_service.update_summary(
        db,
        user=user,
        summary_id=summary_id,
        payload=payload.model_dump(exclude_unset=True),
    )


@router.delete("/summaries/{summary_id}")
def delete_summary(
    summary_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, bool]:
    return growth_service.delete_summary(db, user=user, summary_id=summary_id)


@router.post("/summaries/{summary_id}/polish", response_model=SummaryPolishOut)
def polish_summary(
    summary_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return growth_service.polish_summary_with_ai(
        db,
        user=user,
        summary_id=summary_id,
    )


@router.get("/summaries/{summary_id}/export")
def export_summary(
    summary_id: str,
    file_format: str = Query(default="docx", alias="format"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    content, media_type, filename = growth_service.export_summary(
        db,
        user=user,
        summary_id=summary_id,
        file_format=file_format,
    )
    return Response(
        content=content,
        media_type=media_type,
        headers={
            "Content-Disposition": (
                f"attachment; filename=\"summary.{file_format}\"; "
                f"filename*=UTF-8''{quote(filename)}"
            ),
            "Cache-Control": "no-store",
        },
    )
