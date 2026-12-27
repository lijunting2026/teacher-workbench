"""S9-6 重练接口：题库、练习篮、同类题生成与 A4 打印衔接。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import User
from app.schemas.evaluation import (
    PracticeBasketAddIn,
    PracticeBasketItemOut,
    PracticeBasketItemUpdateIn,
    PracticeBasketOut,
    PracticeFromWrongIn,
    PracticeGenerateOut,
    PracticeImportExamIn,
    PracticeImportExamOut,
    PracticeToPrintIn,
    QuestionBankItemCreateIn,
    QuestionBankItemOut,
    QuestionBankItemUpdateIn,
)
from app.schemas.teaching import PrintDocumentOut
from app.services import practice_service

router = APIRouter(prefix="/teaching/evaluation/practice", tags=["practice"])


@router.get("/bank", response_model=list[QuestionBankItemOut])
def list_question_bank(
    subject_name: str | None = Query(default=None),
    question_type: str | None = Query(default=None),
    keyword: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    return practice_service.list_bank_items(
        db,
        user=user,
        subject_name=subject_name,
        question_type=question_type,
        keyword=keyword,
    )


@router.post("/bank", response_model=QuestionBankItemOut)
def create_question_bank_item(
    payload: QuestionBankItemCreateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return practice_service.create_bank_item(
        db,
        user=user,
        payload=payload.model_dump(),
    )


@router.post("/bank/import-exam", response_model=PracticeImportExamOut)
def import_exam_questions_to_bank(
    payload: PracticeImportExamIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return practice_service.import_exam_questions(
        db,
        user=user,
        exam_id=payload.exam_id,
    )


@router.patch("/bank/{item_id}", response_model=QuestionBankItemOut)
def update_question_bank_item(
    item_id: str,
    payload: QuestionBankItemUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return practice_service.update_bank_item(
        db,
        user=user,
        item_id=item_id,
        payload=payload.model_dump(exclude_unset=True),
    )


@router.delete("/bank/{item_id}", status_code=204)
def delete_question_bank_item(
    item_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    practice_service.delete_bank_item(db, user=user, item_id=item_id)


@router.get("/basket", response_model=PracticeBasketOut)
def get_practice_basket(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return practice_service.get_basket(db, user=user)


@router.post("/basket/from-wrong-question", response_model=PracticeGenerateOut)
def generate_practice_from_wrong_question(
    payload: PracticeFromWrongIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return practice_service.generate_from_wrong_question(
        db,
        user=user,
        payload=payload.model_dump(),
    )


@router.post("/basket/items", response_model=PracticeBasketItemOut)
def add_practice_basket_item(
    payload: PracticeBasketAddIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return practice_service.add_basket_item(
        db,
        user=user,
        payload=payload.model_dump(),
    )


@router.patch("/basket/items/{item_id}", response_model=PracticeBasketItemOut)
def update_practice_basket_item(
    item_id: str,
    payload: PracticeBasketItemUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return practice_service.update_basket_item(
        db,
        user=user,
        item_id=item_id,
        payload=payload.model_dump(exclude_unset=True),
    )


@router.delete("/basket/items/{item_id}", status_code=204)
def delete_practice_basket_item(
    item_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    practice_service.delete_basket_item(db, user=user, item_id=item_id)


@router.post("/basket/clear", status_code=204)
def clear_practice_basket(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    practice_service.clear_basket(db, user=user)


@router.post("/basket/to-print", response_model=PrintDocumentOut)
def create_practice_print_document(
    payload: PracticeToPrintIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return practice_service.create_print_from_basket(
        db,
        user=user,
        payload=payload.model_dump(),
    )
