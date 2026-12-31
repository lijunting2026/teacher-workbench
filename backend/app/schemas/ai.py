"""S9-7 AI 可选增强接口数据结构：草稿请求、状态与统一响应。"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

AiMode = Literal["auto", "prompt", "paste"]
AiCommentTone = Literal["warm", "objective", "concise"]
AiPracticeLayerMode = Literal["same", "layered"]


class AiPrivacyMetaOut(BaseModel):
    strategy: str = "stable_alias"
    desensitized: bool = True
    restored: bool = False
    student_count: int = 0


class AiStatusOut(BaseModel):
    available: bool = False
    provider: str = "deepseek"
    model: str = "deepseek-chat"
    vision_model: str = "deepseek-chat"
    vision_configured: bool = False
    key_source: str = "environment"
    prompt_fallback: bool = True
    privacy_mode: str = "stable_alias"
    message: str = ""


class AiResponseOut(BaseModel):
    available: bool = False
    provider: str = "deepseek"
    model: str = ""
    mode: Literal["api", "prompt", "paste"] = "prompt"
    prompt: str = ""
    draft: dict[str, Any] | None = None
    message: str = ""
    draft_only: bool = True
    degraded: bool = False
    privacy: AiPrivacyMetaOut = Field(default_factory=AiPrivacyMetaOut)


class AiDraftCommonIn(BaseModel):
    mode: AiMode = "auto"
    pasted_result: str = Field(default="", max_length=120_000)


class GradingDraftIn(AiDraftCommonIn):
    paper_id: str = Field(min_length=1)
    student_id: str | None = None
    student_answer_text: str = Field(default="", max_length=40_000)
    image_data_url: str = Field(default="", max_length=8_000_000)
    question_ids: list[str] = Field(default_factory=list)


class LectureOutlineIn(AiDraftCommonIn):
    exam_id: str | None = None
    paper_id: str | None = None
    class_id: str | None = None
    focus: str = Field(default="", max_length=2_000)


class PracticeDraftIn(AiDraftCommonIn):
    question_id: str | None = None
    exam_id: str | None = None
    class_id: str | None = None
    student_id: str | None = None
    count: int = Field(default=3, ge=1, le=6)
    layer_mode: AiPracticeLayerMode = "layered"
    difficulty: Literal["easy", "medium", "hard"] | None = None
    focus: str = Field(default="", max_length=2_000)


class StudentCommentIn(AiDraftCommonIn):
    student_id: str = Field(min_length=1)
    subject_name: str | None = Field(default=None, max_length=80)
    tone: AiCommentTone = "warm"
    extra_notes: str = Field(default="", max_length=4_000)


class TutoringPlanIn(AiDraftCommonIn):
    student_id: str = Field(min_length=1)
    target_id: str | None = None
    exam_id: str | None = None
    subject_name: str | None = Field(default=None, max_length=80)
    focus: str = Field(default="", max_length=2_000)
