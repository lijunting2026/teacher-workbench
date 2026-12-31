"""S9-7 AI 可选增强服务：DeepSeek 草稿生成、隐私脱敏与提示词降级。"""

from __future__ import annotations

import base64
from datetime import date
from decimal import Decimal, InvalidOperation
import json
import os
import re
from typing import Any, Literal
import urllib.error as urllib_error
import urllib.request as urllib_request

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    AssessmentPaper,
    AssessmentQuestion,
    Exam,
    Student,
    StudentTarget,
    User,
)
from app.services import comparison_service, evaluation_service
from app.services.ai_privacy import (
    AliasMap,
    build_student_alias_map,
    desensitize_text,
    desensitize_value,
    privacy_meta,
    restore_value,
)
from app.services.errors import TeachingError
from app.services.grading_engine import (
    GradeQuestion,
    GradingError,
    allocate_part_scores,
    grade_question,
    normalize_question_type,
    parse_sub_scores,
)

DEFAULT_BASE_URL = "https://api.deepseek.com"
DEFAULT_MODEL = "deepseek-chat"
MAX_IMAGE_BYTES = 5 * 1024 * 1024
IMAGE_DATA_URL_RE = re.compile(
    r"^data:(image/(?:png|jpe?g|webp));base64,([A-Za-z0-9+/=\s]+)$",
    re.IGNORECASE | re.DOTALL,
)
DIFFICULTIES = {"easy", "medium", "hard"}
COMMENT_TONES = {"warm", "objective", "concise"}
DRAFT_ONLY_NOTE = "AI 结果仅为草稿，需教师核对确认后才写入正式数据。"
PROMPT_FALLBACK_NOTE = (
    "未调用 DeepSeek API。可复制提示词到网页版 AI，使用后将返回的 JSON 粘贴回填；"
    "核心功能不受影响。"
)


def _clean_text(value: Any, *, max_len: int | None = None) -> str:
    text = str(value).strip() if value is not None else ""
    return text[:max_len] if max_len is not None else text


def _clean_list(value: Any, *, max_items: int = 30, max_len: int = 500) -> list[str]:
    if not isinstance(value, list):
        return []
    result: list[str] = []
    seen: set[str] = set()
    for item in value:
        text = _clean_text(item, max_len=max_len)
        key = text.lower()
        if text and key not in seen:
            seen.add(key)
            result.append(text)
        if len(result) >= max_items:
            break
    return result


def _to_float(
    value: Any,
    *,
    default: float | None = None,
    minimum: float | None = None,
    maximum: float | None = None,
) -> float | None:
    if value is None or str(value).strip() == "":
        return default
    try:
        number = Decimal(str(value).strip())
    except (InvalidOperation, ValueError, AttributeError):
        return default
    if not number.is_finite():
        return default
    result = float(number)
    if minimum is not None and result < minimum:
        result = minimum
    if maximum is not None and result > maximum:
        result = maximum
    return round(result, 2)


def _strip_code_fence(text: str) -> str:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def _parse_json_object(text: str) -> dict[str, Any]:
    cleaned = _strip_code_fence(str(text or ""))
    if not cleaned:
        raise ValueError("empty ai response")
    try:
        data = json.loads(cleaned)
    except ValueError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start < 0 or end <= start:
            raise
        data = json.loads(cleaned[start : end + 1])
    if not isinstance(data, dict):
        raise ValueError("ai response is not a json object")
    return data


def _ai_config() -> tuple[str, str, str, str]:
    api_key = os.getenv("DEEPSEEK_API_KEY", "").strip()
    base_url = (
        os.getenv("DEEPSEEK_BASE_URL", DEFAULT_BASE_URL).strip() or DEFAULT_BASE_URL
    ).rstrip("/")
    model = os.getenv("DEEPSEEK_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
    vision_model = os.getenv("DEEPSEEK_VISION_MODEL", "").strip()
    return api_key, base_url, model, vision_model


def ai_status() -> dict[str, Any]:
    api_key, _base_url, model, vision_model = _ai_config()
    available = bool(api_key)
    vision_configured = bool(vision_model)
    if not available:
        message = (
            "未配置 DeepSeek API Key；核心教学功能仍可完整使用，"
            "AI 入口会自动切换为提示词复制与回填模式。"
        )
    elif not vision_configured:
        message = (
            "DeepSeek 文本能力已配置；答卷图片辅助识别需额外设置支持视觉的 "
            "DEEPSEEK_VISION_MODEL。"
        )
    else:
        message = "DeepSeek 已配置；学生姓名默认脱敏，所有 AI 输出均为待教师确认的草稿。"
    return {
        "available": available,
        "provider": "deepseek",
        "model": model,
        "vision_model": vision_model or model,
        "vision_configured": vision_configured,
        "key_source": "environment",
        "prompt_fallback": True,
        "privacy_mode": "stable_alias",
        "message": message,
    }


def _alias_context(db: Session, user: User) -> AliasMap:
    students = list(
        db.scalars(
            select(Student).where(
                Student.owner_id == user.id,
                Student.deleted_at.is_(None),
            )
        ).all()
    )
    return build_student_alias_map(students)


def _envelope(
    *,
    available: bool,
    mode: Literal["api", "prompt", "paste"],
    model: str,
    prompt: str,
    draft: dict[str, Any] | None,
    aliases: AliasMap,
    restored: bool,
    message: str = "",
) -> dict[str, Any]:
    if not message:
        if mode == "prompt":
            message = PROMPT_FALLBACK_NOTE
        elif mode == "paste":
            message = "已解析粘贴结果并还原姓名，请教师核对后再使用。"
        else:
            message = "已生成 AI 草稿，请教师逐项核对后再保存。"
    return {
        "available": available,
        "provider": "deepseek",
        "model": model,
        "mode": mode,
        "prompt": prompt,
        "draft": draft,
        "message": message,
        "draft_only": True,
        "degraded": mode != "api",
        "privacy": privacy_meta(aliases, restored=restored),
    }


def _http_error_hint(exc: urllib_error.HTTPError, *, image: bool) -> str:
    if exc.code in {401, 403}:
        return "请检查 DEEPSEEK_API_KEY 是否有效。"
    if exc.code == 429:
        return "请求过于频繁或额度不足，请稍后重试。"
    if image and exc.code in {400, 404, 415, 422}:
        return (
            "当前模型可能不支持图片输入，请配置支持视觉的 DEEPSEEK_VISION_MODEL，"
            "或改用粘贴学生作答文本。"
        )
    return "请检查网络、模型配置后重试，或改用提示词复制模式。"


def _call_deepseek(
    *,
    api_key: str,
    base_url: str,
    model: str,
    system: str,
    prompt: str,
    image_data_url: str = "",
) -> tuple[str, str]:
    use_model = model
    if image_data_url:
        messages = [
            {"role": "system", "content": system},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": image_data_url}},
                ],
            },
        ]
        request_data: dict[str, Any] = {
            "model": use_model,
            "messages": messages,
            "temperature": 0.1,
        }
    else:
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ]
        request_data = {
            "model": use_model,
            "messages": messages,
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
        }
    payload = json.dumps(request_data, ensure_ascii=False).encode("utf-8")
    request = urllib_request.Request(
        f"{base_url}/chat/completions",
        data=payload,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib_request.urlopen(
            request,
            timeout=45 if image_data_url else 30,
        ) as response:
            body = response.read()
    except urllib_error.HTTPError as exc:
        raise TeachingError(
            f"AI 请求失败（HTTP {exc.code}）。{_http_error_hint(exc, image=bool(image_data_url))}",
            502,
        ) from exc
    except (urllib_error.URLError, TimeoutError, OSError) as exc:
        raise TeachingError(
            "AI 请求失败，请检查网络或代理后重试；也可改用提示词复制模式。",
            502,
        ) from exc
    try:
        response_data = json.loads(body.decode("utf-8"))
        content = response_data["choices"][0]["message"]["content"]
        if not isinstance(content, str) or not content.strip():
            raise ValueError("empty content")
    except (KeyError, IndexError, TypeError, ValueError, UnicodeDecodeError) as exc:
        raise TeachingError(
            "AI 响应格式无法解析，请重试或改用提示词复制模式。",
            502,
        ) from exc
    return content, use_model


def _execute_ai(
    *,
    mode: str,
    pasted_result: str,
    system: str,
    prompt: str,
    aliases: AliasMap,
    image_data_url: str = "",
) -> dict[str, Any]:
    api_key, base_url, model, vision_model = _ai_config()
    available = bool(api_key)
    used_model = (vision_model or model) if image_data_url else model
    if mode == "prompt" or (mode == "auto" and not available):
        return {
            "available": available,
            "mode": "prompt",
            "model": used_model,
            "data": None,
            "prompt": prompt,
        }
    if mode == "paste":
        if not pasted_result.strip():
            raise TeachingError("请先粘贴 AI 返回的 JSON 结果", 400)
        try:
            parsed = _parse_json_object(pasted_result)
        except ValueError as exc:
            raise TeachingError(
                "粘贴内容无法解析为 JSON 对象，请确认已完整复制 AI 返回结果。",
                400,
            ) from exc
        return {
            "available": available,
            "mode": "paste",
            "model": used_model,
            "data": desensitize_value(parsed, aliases),
            "prompt": prompt,
        }
    try:
        content, used_model = _call_deepseek(
            api_key=api_key,
            base_url=base_url,
            model=used_model,
            system=system,
            prompt=prompt,
            image_data_url=image_data_url,
        )
    except TeachingError:
        raise
    try:
        parsed = _parse_json_object(content)
    except ValueError as exc:
        raise TeachingError(
            "AI 返回格式无法解析，请重试或改用提示词复制模式。",
            502,
        ) from exc
    return {
        "available": available,
        "mode": "api",
        "model": used_model,
        "data": desensitize_value(parsed, aliases),
        "prompt": prompt,
    }


def _validate_image_data_url(value: str) -> str:
    cleaned = _clean_text(value)
    if not cleaned:
        return ""
    match = IMAGE_DATA_URL_RE.match(cleaned)
    if not match:
        raise TeachingError("仅支持 PNG、JPG、WebP 答卷图片，请重新选择图片。", 400)
    mime = match.group(1).lower()
    if mime == "image/jpg":
        mime = "image/jpeg"
    encoded = re.sub(r"\s+", "", match.group(2))
    if not encoded:
        raise TeachingError("答卷图片内容为空，请重新选择图片。", 400)
    if len(encoded) * 3 // 4 > MAX_IMAGE_BYTES + 4:
        raise TeachingError("答卷图片不能超过 5 MB，请压缩或裁剪后再上传。", 400)
    try:
        decoded = base64.b64decode(encoded, validate=True)
    except (ValueError, TypeError) as exc:
        raise TeachingError("答卷图片编码无效，请重新选择图片。", 400) from exc
    if not decoded:
        raise TeachingError("答卷图片内容为空，请重新选择图片。", 400)
    if len(decoded) > MAX_IMAGE_BYTES:
        raise TeachingError("答卷图片不能超过 5 MB，请压缩或裁剪后再上传。", 400)
    if mime == "image/png" and not decoded.startswith(b"\x89PNG\r\n\x1a\n"):
        raise TeachingError("图片内容与 PNG 格式不一致，请重新选择图片。", 400)
    if mime == "image/jpeg" and not decoded.startswith(b"\xff\xd8\xff"):
        raise TeachingError("图片内容与 JPG 格式不一致，请重新选择图片。", 400)
    if mime == "image/webp" and not (
        decoded.startswith(b"RIFF") and decoded[8:12] == b"WEBP"
    ):
        raise TeachingError("图片内容与 WebP 格式不一致，请重新选择图片。", 400)
    return f"data:{mime};base64,{encoded}"


def _json_strings(raw: str | None, *, max_items: int = 30) -> list[str]:
    try:
        data = json.loads(raw or "[]")
    except (TypeError, ValueError):
        return []
    if not isinstance(data, list):
        return []
    result: list[str] = []
    for item in data[:max_items]:
        text = _clean_text(item)
        if text:
            result.append(text)
    return result


def _paper_or_404(db: Session, user: User, paper_id: str | None) -> AssessmentPaper:
    if not paper_id:
        raise TeachingError("请选择试卷", 400)
    paper = db.get(AssessmentPaper, paper_id)
    if paper is None or paper.owner_id != user.id:
        raise TeachingError("试卷不存在", 404)
    return paper


def _exam_or_404(db: Session, user: User, exam_id: str | None) -> Exam:
    if not exam_id:
        raise TeachingError("请选择考试", 400)
    exam = db.get(Exam, exam_id)
    if exam is None or exam.owner_id != user.id:
        raise TeachingError("考试记录不存在", 404)
    return exam


def _student_or_404(db: Session, user: User, student_id: str) -> Student:
    student = db.get(Student, student_id)
    if (
        student is None
        or student.owner_id != user.id
        or student.deleted_at is not None
    ):
        raise TeachingError("学生不存在", 404)
    return student


def _target_or_404(db: Session, user: User, target_id: str) -> StudentTarget:
    target = db.get(StudentTarget, target_id)
    if target is None or target.owner_id != user.id:
        raise TeachingError("目标生记录不存在", 404)
    return target


def _question_with_paper(
    db: Session,
    user: User,
    question_id: str,
) -> tuple[AssessmentQuestion, AssessmentPaper]:
    question = db.get(AssessmentQuestion, question_id)
    if question is None or question.owner_id != user.id:
        raise TeachingError("题目不存在", 404)
    paper = db.get(AssessmentPaper, question.paper_id)
    if paper is None or paper.owner_id != user.id:
        raise TeachingError("题目所属试卷不存在", 404)
    return question, paper


def _paper_questions(
    db: Session,
    user: User,
    paper_id: str,
    *,
    question_ids: list[str] | None = None,
) -> list[AssessmentQuestion]:
    questions = list(
        db.scalars(
            select(AssessmentQuestion)
            .where(
                AssessmentQuestion.owner_id == user.id,
                AssessmentQuestion.paper_id == paper_id,
            )
            .order_by(AssessmentQuestion.sequence, AssessmentQuestion.id)
        ).all()
    )
    if not question_ids:
        return questions
    by_id = {question.id: question for question in questions}
    selected: list[AssessmentQuestion] = []
    seen: set[str] = set()
    for question_id in question_ids:
        cleaned = _clean_text(question_id)
        if cleaned in seen:
            continue
        if cleaned not in by_id:
            raise TeachingError("所选题目不属于当前试卷", 400)
        seen.add(cleaned)
        selected.append(by_id[cleaned])
    return selected


def _question_context(question: AssessmentQuestion) -> dict[str, Any]:
    return {
        "question_id": question.id,
        "question_no": question.question_no or str(question.sequence),
        "question_type": question.question_type,
        "prompt": question.prompt,
        "options": _json_strings(question.options_json, max_items=10),
        "reference_answer": question.answer,
        "full_score": float(question.score),
        "sub_scores": question.sub_scores,
        "multi_rule": question.multi_rule,
        "blank_rule": question.blank_rule,
        "blank_count": int(question.blank_count),
        "partial_score": question.partial_score,
        "knowledge_points": _json_strings(question.knowledge_points_json),
        "difficulty": question.difficulty,
        "explanation": question.explanation,
    }


def _system_prompt(role: str) -> str:
    return (
        f"你是中学教师工作台的{role}。只能依据用户提供的材料作答，不得编造学生、成绩、"
        "错题、日期、荣誉或题目事实；信息不足时在 cautions 或 warnings 中明确写“需教师补充”。"
        "不要复述材料的隐私号码；如遇到学生标识，只能沿用给定的学生编号。"
        "只输出一个合法 JSON 对象，不要输出 Markdown 代码块，不要输出 JSON 以外的解释。"
    )


def _grading_schema_text() -> str:
    return (
        '{"recognized_text":"识别到的作答文本",'
        '"items":[{"question_id":"题目ID","question_no":"题号","student_answer":"学生作答",'
        '"awarded_parts":[2,3],"reason":"给分或识别依据","confidence":"high|medium|low",'
        '"needs_review":true}],'
        '"note":"整体备注","warnings":["需教师补充之处"]}'
    )


def _normalize_confidence(value: Any) -> str:
    cleaned = _clean_text(value).lower()
    if cleaned in {"high", "medium", "low"}:
        return cleaned
    if cleaned in {"高", "较高"}:
        return "high"
    if cleaned in {"低", "较低"}:
        return "low"
    return "medium"


def _coerce_grading_items(payload: dict[str, Any]) -> list[dict[str, Any]]:
    for key in ("items", "questions", "results", "grades"):
        value = payload.get(key)
        if isinstance(value, list):
            return [item for item in value if isinstance(item, dict)]
        if isinstance(value, dict):
            result: list[dict[str, Any]] = []
            for question_key, item in value.items():
                if isinstance(item, dict):
                    result.append({"question_id": str(question_key), **item})
            if result:
                return result
    if payload.get("question_id") or payload.get("question_no"):
        return [payload]
    result = []
    for key, value in payload.items():
        if isinstance(value, dict) and (
            "student_answer" in value or "awarded_parts" in value
        ):
            result.append({"question_id": str(key), **value})
    return result


def _match_question(
    raw: dict[str, Any],
    questions: list[AssessmentQuestion],
) -> AssessmentQuestion | None:
    by_id = {question.id: question for question in questions}
    candidate_id = _clean_text(raw.get("question_id") or raw.get("id"))
    if candidate_id in by_id:
        return by_id[candidate_id]
    candidate_no = _clean_text(
        raw.get("question_no") or raw.get("question_number") or raw.get("no")
    )
    if not candidate_no:
        candidate_no = candidate_id
    if candidate_no:
        normalized = candidate_no.lower().replace("第", "").replace("题", "").strip()
        for question in questions:
            labels = {
                question.question_no.strip().lower(),
                str(question.sequence),
            }
            if normalized in labels or candidate_no.lower() in labels:
                return question
    return None


def _coerce_numbers(value: Any) -> list[float] | None:
    if not isinstance(value, list):
        return None
    numbers: list[float] = []
    for item in value:
        if item is None or str(item).strip() == "":
            return None
        try:
            number = Decimal(str(item).strip())
        except (InvalidOperation, ValueError, AttributeError):
            return None
        if not number.is_finite():
            return None
        numbers.append(float(number))
    return numbers


def _solution_part_maximums(question: AssessmentQuestion) -> list[float]:
    try:
        parsed = parse_sub_scores(question.sub_scores)
        count = len(parsed) if parsed else 1
        return allocate_part_scores(float(question.score), count, question.sub_scores)
    except GradingError:
        return [float(question.score)]


def _normalize_grading_draft(
    data: dict[str, Any],
    questions: list[AssessmentQuestion],
    paper: AssessmentPaper,
    *,
    fallback_text: str,
) -> dict[str, Any]:
    warnings = _clean_list(data.get("warnings"))
    items: list[dict[str, Any]] = []
    seen: set[str] = set()
    for raw in _coerce_grading_items(data):
        question = _match_question(raw, questions)
        if question is None:
            warnings.append("AI 返回了无法匹配到本试卷的题目，已忽略。")
            continue
        if question.id in seen:
            continue
        seen.add(question.id)
        student_answer = _clean_text(
            raw.get("student_answer")
            or raw.get("answer")
            or raw.get("recognized_answer")
        )
        confidence = _normalize_confidence(raw.get("confidence"))
        reason = _clean_text(
            raw.get("reason") or raw.get("explanation") or raw.get("feedback")
        )
        needs_review = bool(raw.get("needs_review")) or confidence != "high"
        grade_question_snapshot = GradeQuestion(
            question_type=question.question_type,
            score=float(question.score),
            answer=question.answer,
            sub_scores=question.sub_scores,
            multi_rule=question.multi_rule,
            blank_rule=question.blank_rule,
            blank_count=int(question.blank_count),
            partial_score=question.partial_score,
            wrong_threshold=float(paper.wrong_threshold),
        )
        awarded_parts: list[float] = []
        suggested_score: float | None = None
        is_blank = not student_answer
        score_detail = ""
        try:
            if question.question_type == "solution":
                part_maximums = _solution_part_maximums(question)
                part_values = _coerce_numbers(
                    raw.get("awarded_parts")
                    or raw.get("part_scores")
                    or raw.get("part_awarded")
                )
                if part_values is None and len(part_maximums) == 1:
                    single = _to_float(
                        raw.get("suggested_score", raw.get("score")),
                        minimum=0,
                        maximum=float(question.score),
                    )
                    if single is not None:
                        part_values = [single]
                if part_values is not None:
                    if len(part_values) != len(part_maximums):
                        warnings.append(
                            f"第 {question.question_no or question.sequence} 题分问得分数量不匹配，已标记人工复核。"
                        )
                        needs_review = True
                    else:
                        clamped: list[float] = []
                        for index, value in enumerate(part_values):
                            upper = part_maximums[index]
                            if value < 0 or value > upper + 0.005:
                                warnings.append(
                                    f"第 {question.question_no or question.sequence} 题第 {index + 1} 问得分超出范围，已按边界处理。"
                                )
                                needs_review = True
                            clamped.append(round(max(0.0, min(value, upper)), 2))
                        result = grade_question(
                            grade_question_snapshot,
                            student_answer,
                            awarded_parts=clamped,
                        )
                        awarded_parts = [round(float(part), 2) for part in result.part_scores]
                        suggested_score = float(result.score)
                        is_blank = result.is_blank
                        score_detail = result.detail
                if suggested_score is None:
                    needs_review = True
                    warnings.append(
                        f"第 {question.question_no or question.sequence} 题解答题尚未获得完整分问得分，请人工评分。"
                    )
            else:
                result = grade_question(grade_question_snapshot, student_answer)
                suggested_score = float(result.score)
                is_blank = result.is_blank
                score_detail = result.detail
                if result.needs_grading:
                    needs_review = True
                    warnings.append(
                        f"第 {question.question_no or question.sequence} 题参考答案或学生作答不足，需教师核对。"
                    )
        except GradingError as exc:
            needs_review = True
            score_detail = str(exc)
            warnings.append(
                f"第 {question.question_no or question.sequence} 题判分参数异常，需人工复核。"
            )
        if not student_answer:
            needs_review = True
        items.append(
            {
                "question_id": question.id,
                "question_no": question.question_no or str(question.sequence),
                "question_type": question.question_type,
                "student_answer": student_answer,
                "awarded_parts": awarded_parts,
                "suggested_score": suggested_score,
                "full_score": float(question.score),
                "is_blank": is_blank,
                "confidence": confidence,
                "reason": reason,
                "score_detail": score_detail,
                "needs_review": needs_review,
            }
        )
    order = {question.id: index for index, question in enumerate(questions)}
    items.sort(key=lambda item: order.get(str(item["question_id"]), 9999))
    recognized_text = _clean_text(
        data.get("recognized_text") or data.get("text") or fallback_text
    )
    return {
        "paper_id": paper.id,
        "paper_title": paper.title,
        "recognized_text": recognized_text,
        "items": items,
        "note": _clean_text(data.get("note") or data.get("summary")),
        "warnings": _clean_list(warnings),
    }


def build_grading_draft(
    db: Session,
    *,
    user: User,
    payload: dict[str, Any],
) -> dict[str, Any]:
    paper = _paper_or_404(db, user, payload.get("paper_id"))
    questions = _paper_questions(
        db,
        user,
        paper.id,
        question_ids=payload.get("question_ids") or None,
    )
    if not questions:
        raise TeachingError("当前试卷还没有题目，无法生成批改草稿", 400)
    aliases = _alias_context(db, user)
    aliases.alias_for("")
    student_id = _clean_text(payload.get("student_id"))
    if student_id:
        student = _student_or_404(db, user, student_id)
        if student.class_id and paper.class_id and student.class_id != paper.class_id:
            raise TeachingError("该学生不属于当前试卷班级", 400)
        aliases.alias_for(student.name)
    answer_text = desensitize_text(payload.get("student_answer_text") or "", aliases)
    image_data_url = _validate_image_data_url(payload.get("image_data_url") or "")
    mode = _clean_text(payload.get("mode")) or "auto"
    context = {
        "paper_title": paper.title,
        "subject_name": paper.subject_name,
        "wrong_threshold": float(paper.wrong_threshold),
        "questions": [_question_context(question) for question in questions],
        "student_answer_text": answer_text,
        "has_answer_image": bool(image_data_url),
    }
    prompt = (
        "请根据题目、参考答案和评分规则，识别学生作答并生成批改草稿。"
        "客观题只识别作答，由系统按参考答案与规则自动判分；解答题按 sub_scores 给出分问得分。"
        "若附有答卷图片，图片中如出现姓名、学号、手机号等身份信息，请忽略且不要转写。"
        "不确定的作答或步骤请在 needs_review 标记并在 warnings 说明。"
        f"输出结构：{_grading_schema_text()}\n\n材料："
        + json.dumps(context, ensure_ascii=False)
    )
    result = _execute_ai(
        mode=mode,
        pasted_result=str(payload.get("pasted_result") or ""),
        system=_system_prompt("阅卷与批改辅助助手"),
        prompt=prompt,
        aliases=aliases,
        image_data_url=image_data_url,
    )
    if result["data"] is None:
        return _envelope(
            available=result["available"],
            mode="prompt",
            model=result["model"],
            prompt=prompt,
            draft=None,
            aliases=aliases,
            restored=False,
        )
    draft = _normalize_grading_draft(
        result["data"],
        questions,
        paper,
        fallback_text=answer_text,
    )
    if not draft["items"]:
        raise TeachingError(
            "未识别到可匹配本试卷题目的批改结果，请重试或改用提示词复制模式。",
            502 if result["mode"] == "api" else 400,
        )
    draft = restore_value(draft, aliases)
    return _envelope(
        available=result["available"],
        mode=result["mode"],
        model=result["model"],
        prompt=prompt,
        draft=draft,
        aliases=aliases,
        restored=True,
    )


def _analysis_context(
    analysis: dict[str, Any],
    *,
    limit_questions: int = 8,
    limit_points: int = 8,
) -> dict[str, Any]:
    summary = analysis.get("summary") or {}
    summary_view = {
        key: summary.get(key, 0)
        for key in (
            "paper_count",
            "record_count",
            "student_count",
            "question_count",
            "attempts",
            "wrong_count",
            "wrong_rate",
            "score_rate",
            "knowledge_point_count",
            "untagged_attempts",
        )
    }
    wrong_questions = sorted(
        [
            item
            for item in analysis.get("by_question") or []
            if int(item.get("wrong_count") or 0) > 0
        ],
        key=lambda item: (
            -float(item.get("wrong_rate") or 0),
            -int(item.get("wrong_count") or 0),
        ),
    )[:limit_questions]
    questions_view = [
        {
            "question_id": item.get("question_id"),
            "question_no": item.get("question_no") or "",
            "question_type": item.get("question_type") or "",
            "prompt": _clean_text(item.get("prompt"), max_len=500),
            "knowledge_points": item.get("knowledge_points") or [],
            "attempts": item.get("attempts", 0),
            "wrong_count": item.get("wrong_count", 0),
            "wrong_rate": item.get("wrong_rate", 0),
            "score_rate": item.get("score_rate", 0),
            "common_errors": [
                {
                    "answer": _clean_text(error.get("answer"), max_len=160),
                    "count": error.get("count", 0),
                }
                for error in (item.get("common_errors") or [])[:3]
            ],
        }
        for item in wrong_questions
    ]
    points = sorted(
        analysis.get("by_knowledge_point") or [],
        key=lambda item: (
            -float(item.get("wrong_rate") or 0),
            -int(item.get("wrong_count") or 0),
        ),
    )[:limit_points]
    points_view = [
        {
            "name": item.get("full_path") or item.get("name") or "",
            "attempts": item.get("attempts", 0),
            "wrong_count": item.get("wrong_count", 0),
            "wrong_rate": item.get("wrong_rate", 0),
            "score_rate": item.get("score_rate", 0),
            "question_count": item.get("question_count", 0),
        }
        for item in points
    ]
    return {
        "summary": summary_view,
        "weak_questions": questions_view,
        "weak_knowledge_points": points_view,
    }


def _normalize_lecture_outline(
    data: dict[str, Any],
    *,
    fallback_title: str,
) -> dict[str, Any]:
    common_errors: list[dict[str, Any]] = []
    for item in data.get("common_errors") or []:
        if isinstance(item, dict):
            common_errors.append(
                {
                    "question_no": _clean_text(item.get("question_no"), max_len=40),
                    "knowledge_points": _clean_list(item.get("knowledge_points")),
                    "error_pattern": _clean_text(
                        item.get("error_pattern")
                        or item.get("error")
                        or item.get("mistake"),
                        max_len=500,
                    ),
                    "teaching_strategy": _clean_text(
                        item.get("teaching_strategy")
                        or item.get("strategy")
                        or item.get("tip"),
                        max_len=600,
                    ),
                }
            )
        elif _clean_text(item):
            common_errors.append(
                {
                    "question_no": "",
                    "knowledge_points": [],
                    "error_pattern": _clean_text(item, max_len=500),
                    "teaching_strategy": "",
                }
            )
    structure: list[dict[str, Any]] = []
    source_structure = (
        data.get("structure")
        or data.get("teaching_process")
        or data.get("stages")
        or data.get("steps")
        or []
    )
    if isinstance(source_structure, list):
        for index, item in enumerate(source_structure, start=1):
            if isinstance(item, dict):
                structure.append(
                    {
                        "stage": _clean_text(
                            item.get("stage")
                            or item.get("name")
                            or f"环节{index}",
                            max_len=80,
                        ),
                        "minutes": int(_to_float(item.get("minutes"), default=0) or 0),
                        "content": _clean_text(
                            item.get("content")
                            or item.get("activity")
                            or item.get("detail"),
                            max_len=1000,
                        ),
                        "interaction": _clean_text(
                            item.get("interaction") or item.get("check"),
                            max_len=400,
                        ),
                    }
                )
            elif _clean_text(item):
                structure.append(
                    {
                        "stage": f"环节{index}",
                        "minutes": 0,
                        "content": _clean_text(item, max_len=1000),
                        "interaction": "",
                    }
                )
    return {
        "title": _clean_text(data.get("title"), max_len=160) or fallback_title,
        "overview": _clean_text(
            data.get("overview") or data.get("summary") or data.get("intro"),
            max_len=1200,
        ),
        "objectives": _clean_list(data.get("objectives") or data.get("goals")),
        "key_points": _clean_list(
            data.get("key_points") or data.get("focus_points")
        ),
        "common_errors": common_errors,
        "structure": structure,
        "board_design": _clean_text(
            data.get("board_design") or data.get("blackboard"),
            max_len=1200,
        ),
        "homework": _clean_list(
            data.get("homework") or data.get("after_class")
        ),
        "remediation": _clean_list(
            data.get("remediation") or data.get("follow_up")
        ),
        "cautions": _clean_list(
            data.get("cautions") or data.get("warnings")
        ),
    }


def build_lecture_outline(
    db: Session,
    *,
    user: User,
    payload: dict[str, Any],
) -> dict[str, Any]:
    paper_id = _clean_text(payload.get("paper_id")) or None
    exam_id = _clean_text(payload.get("exam_id")) or None
    class_id = _clean_text(payload.get("class_id")) or None
    if not paper_id and not exam_id:
        raise TeachingError("请先选择考试或试卷", 400)
    if paper_id:
        _paper_or_404(db, user, paper_id)
    if exam_id:
        _exam_or_404(db, user, exam_id)
    aliases = _alias_context(db, user)
    analysis = evaluation_service.build_evaluation_analysis(
        db,
        user=user,
        paper_id=paper_id,
        exam_id=exam_id,
        class_id=class_id,
    )
    if int((analysis.get("summary") or {}).get("attempts") or 0) == 0:
        raise TeachingError("当前范围还没有正式批改数据，无法生成讲评提纲。", 400)
    context = _analysis_context(analysis)
    context["teacher_focus"] = desensitize_text(payload.get("focus") or "", aliases)
    prompt = (
        "请根据本次考试的正式错题统计，生成可直接用于课堂的讲评提纲。"
        "优先讲错误率高且涉及多个知识点的题目，按“错因分析—方法归纳—变式巩固—当堂检测”组织。"
        "必须引用给定题目与统计，不得虚构未提供的作答。"
        '输出结构：{"title":"讲评标题","overview":"学情概述",'
        '"objectives":["目标"],"key_points":["重点"],'
        '"common_errors":[{"question_no":"题号","knowledge_points":["知识点"],'
        '"error_pattern":"典型错因","teaching_strategy":"讲评策略"}],'
        '"structure":[{"stage":"环节","minutes":8,"content":"内容","interaction":"互动或检测"}],'
        '"board_design":"板书设计","homework":["课后作业"],"remediation":["个别辅导"],'
        '"cautions":["需教师补充"]}\n\n材料：'
        + json.dumps(context, ensure_ascii=False)
    )
    result = _execute_ai(
        mode=_clean_text(payload.get("mode")) or "auto",
        pasted_result=str(payload.get("pasted_result") or ""),
        system=_system_prompt("错题讲评提纲助手"),
        prompt=prompt,
        aliases=aliases,
    )
    if result["data"] is None:
        return _envelope(
            available=result["available"],
            mode="prompt",
            model=result["model"],
            prompt=prompt,
            draft=None,
            aliases=aliases,
            restored=False,
        )
    draft = _normalize_lecture_outline(result["data"], fallback_title="错题讲评提纲")
    has_content = bool(
        draft["overview"]
        or draft["objectives"]
        or draft["key_points"]
        or draft["common_errors"]
        or draft["structure"]
    )
    if not has_content:
        raise TeachingError(
            "AI 未返回可用的讲评内容，请重试或改用提示词复制模式。",
            502 if result["mode"] == "api" else 400,
        )
    draft = restore_value(draft, aliases)
    return _envelope(
        available=result["available"],
        mode=result["mode"],
        model=result["model"],
        prompt=prompt,
        draft=draft,
        aliases=aliases,
        restored=True,
    )


def _normalize_difficulty(value: Any, *, fallback: str = "medium") -> str:
    cleaned = _clean_text(value).lower()
    if cleaned in {"easy", "简单", "容易"}:
        return "easy"
    if cleaned in {"hard", "困难", "较难", "难"}:
        return "hard"
    if cleaned in DIFFICULTIES:
        return cleaned
    return fallback if fallback in DIFFICULTIES else "medium"


def _coerce_variants(payload: dict[str, Any]) -> list[dict[str, Any]]:
    for key in ("variants", "items", "questions", "results", "exercises"):
        value = payload.get(key)
        if isinstance(value, list):
            return [item for item in value if isinstance(item, dict)]
    if payload.get("prompt"):
        return [payload]
    return []


def _normalize_practice_draft(
    data: dict[str, Any],
    source: AssessmentQuestion,
    *,
    layer_mode: str,
    fallback_difficulty: str,
) -> dict[str, Any]:
    warnings = _clean_list(data.get("warnings"))
    variants: list[dict[str, Any]] = []
    source_points = _json_strings(source.knowledge_points_json)
    layer_labels = ["基础巩固", "能力提升", "拓展迁移"]
    for raw in _coerce_variants(data):
        prompt = _clean_text(raw.get("prompt") or raw.get("question") or raw.get("stem"))
        if not prompt:
            warnings.append("AI 返回了一道缺少题干的题目，已忽略。")
            continue
        try:
            question_type = normalize_question_type(
                raw.get("question_type") or raw.get("type") or source.question_type
            )
        except GradingError:
            question_type = source.question_type
        if question_type == "fill":
            question_type = "blank"
        if question_type not in {"choice", "multi", "judge", "blank", "solution"}:
            question_type = "solution"
        difficulty = _normalize_difficulty(
            raw.get("difficulty") or fallback_difficulty or source.difficulty,
            fallback=source.difficulty,
        )
        layer = _clean_text(raw.get("layer") or raw.get("level"), max_len=40)
        if not layer:
            if layer_mode == "layered":
                layer = layer_labels[len(variants) % len(layer_labels)]
            else:
                layer = "同类变式"
        options = _clean_list(raw.get("options"), max_items=10, max_len=240)
        if question_type in {"choice", "multi"} and len(options) < 2:
            warnings.append("部分选择题选项不足，请教师在加入练习篮后补充。")
        score = _to_float(
            raw.get("score"),
            default=float(source.score) if float(source.score) > 0 else 5.0,
            minimum=0.5,
            maximum=1000,
        )
        variants.append(
            {
                "prompt": prompt,
                "question_type": question_type,
                "options": options,
                "answer": _clean_text(raw.get("answer"), max_len=2000),
                "explanation": _clean_text(
                    raw.get("explanation") or raw.get("analysis"),
                    max_len=3000,
                ),
                "knowledge_points": _clean_list(
                    raw.get("knowledge_points") or source_points,
                    max_items=20,
                    max_len=80,
                ),
                "difficulty": difficulty,
                "score": float(score or 5.0),
                "layer": layer,
            }
        )
    return {
        "source_question_id": source.id,
        "source_question_no": source.question_no or str(source.sequence),
        "source_prompt": source.prompt,
        "layer_mode": layer_mode,
        "variants": variants,
        "notes": _clean_list(data.get("notes") or data.get("tips")),
        "warnings": _clean_list(warnings),
    }


def build_practice_draft(
    db: Session,
    *,
    user: User,
    payload: dict[str, Any],
) -> dict[str, Any]:
    question_id = _clean_text(payload.get("question_id"))
    exam_id = _clean_text(payload.get("exam_id")) or None
    class_id = _clean_text(payload.get("class_id")) or None
    source: AssessmentQuestion | None = None
    paper: AssessmentPaper | None = None
    if question_id:
        source, paper = _question_with_paper(db, user, question_id)
    elif exam_id:
        _exam_or_404(db, user, exam_id)
        analysis = evaluation_service.build_evaluation_analysis(
            db,
            user=user,
            exam_id=exam_id,
            class_id=class_id,
        )
        wrongs = analysis.get("by_question") or []
        if not wrongs:
            raise TeachingError("当前考试还没有正式错题，无法生成变式练习。", 400)
        top = max(
            wrongs,
            key=lambda item: (
                float(item.get("wrong_rate") or 0),
                int(item.get("wrong_count") or 0),
            ),
        )
        top_id = _clean_text(top.get("question_id"))
        if not top_id:
            raise TeachingError("未找到可用于生成变式的错题。", 400)
        source, paper = _question_with_paper(db, user, top_id)
    else:
        raise TeachingError("请选择错题或考试后再生成变式练习", 400)
    if exam_id and paper is not None and paper.exam_id and paper.exam_id != exam_id:
        raise TeachingError("该题不属于当前考试", 400)
    if class_id and paper is not None and paper.class_id and paper.class_id != class_id:
        raise TeachingError("该题不属于当前班级", 400)
    aliases = _alias_context(db, user)
    count = max(1, min(int(payload.get("count") or 3), 6))
    layer_mode = _clean_text(payload.get("layer_mode")) or "layered"
    if layer_mode not in {"same", "layered"}:
        layer_mode = "layered"
    requested_difficulty = _normalize_difficulty(
        payload.get("difficulty") or source.difficulty,
        fallback=source.difficulty,
    )
    context: dict[str, Any] = {
        "source_question": _question_context(source),
        "count": count,
        "layer_mode": layer_mode,
        "layer_mode_label": "分层练习：基础巩固、能力提升、拓展迁移" if layer_mode == "layered" else "同类变式",
        "requested_difficulty": requested_difficulty,
        "teacher_focus": desensitize_text(payload.get("focus") or "", aliases),
    }
    if exam_id:
        analysis = evaluation_service.build_evaluation_analysis(
            db,
            user=user,
            exam_id=exam_id,
            class_id=class_id,
        )
        context["weak_knowledge_points"] = _analysis_context(
            analysis,
            limit_questions=1,
            limit_points=5,
        )["weak_knowledge_points"]
    prompt = (
        f"请围绕给定错题生成 {count} 道变式练习题，保持相同核心知识点与数学方法，"
        "但不要简单替换数字重复原题。题目必须可独立作答，答案与解析要自洽。"
        "若 layer_mode 为 layered，请按基础巩固、能力提升、拓展迁移分层；"
        "若为 same，则生成难度与题型接近的同类变式。选择题需给出完整选项。"
        '输出结构：{"variants":[{"prompt":"题干","question_type":"choice|multi|judge|blank|solution",'
        '"options":["A. ..."],"answer":"答案","explanation":"解析",'
        '"knowledge_points":["知识点"],"difficulty":"easy|medium|hard","score":5,"layer":"基础巩固"}],'
        '"notes":["使用建议"],"warnings":["需教师补充"]}\n\n材料：'
        + json.dumps(context, ensure_ascii=False)
    )
    result = _execute_ai(
        mode=_clean_text(payload.get("mode")) or "auto",
        pasted_result=str(payload.get("pasted_result") or ""),
        system=_system_prompt("变式题与分层练习助手"),
        prompt=prompt,
        aliases=aliases,
    )
    if result["data"] is None:
        return _envelope(
            available=result["available"],
            mode="prompt",
            model=result["model"],
            prompt=prompt,
            draft=None,
            aliases=aliases,
            restored=False,
        )
    draft = _normalize_practice_draft(
        result["data"],
        source,
        layer_mode=layer_mode,
        fallback_difficulty=requested_difficulty,
    )
    if not draft["variants"]:
        raise TeachingError(
            "AI 未返回可用的变式题，请重试或改用提示词复制模式。",
            502 if result["mode"] == "api" else 400,
        )
    draft = restore_value(draft, aliases)
    return _envelope(
        available=result["available"],
        mode=result["mode"],
        model=result["model"],
        prompt=prompt,
        draft=draft,
        aliases=aliases,
        restored=True,
    )


def _iso(value: Any) -> str | None:
    return value.isoformat() if isinstance(value, date) else None


def _student_context(
    profile: dict[str, Any],
    aliases: AliasMap,
    *,
    extra_notes: str = "",
) -> dict[str, Any]:
    student_label = aliases.alias_for(str(profile.get("student_name") or ""))
    history = [
        {
            "exam_name": item.get("exam_name"),
            "exam_date": _iso(item.get("exam_date")),
            "score": item.get("score"),
            "full_score": item.get("full_score"),
            "score_rate": item.get("score_rate"),
            "class_average": item.get("class_average"),
            "class_rank": item.get("class_rank"),
            "class_size": item.get("class_size"),
            "score_rate_change": item.get("score_rate_change"),
            "rank_change": item.get("rank_change"),
        }
        for item in (profile.get("exam_history") or [])[-8:]
    ]
    latest_items = [
        {
            "question_no": item.get("question_no"),
            "question_type": item.get("question_type"),
            "prompt": _clean_text(item.get("prompt"), max_len=500),
            "full_score": item.get("full_score"),
            "score": item.get("score"),
            "score_rate": item.get("score_rate"),
            "is_wrong": item.get("is_wrong"),
            "is_blank": item.get("is_blank"),
            "knowledge_points": item.get("knowledge_points") or [],
        }
        for item in (profile.get("latest_items") or [])[:15]
    ]
    wrong_questions = [
        {
            "paper_title": item.get("paper_title"),
            "paper_date": _iso(item.get("paper_date")),
            "question_no": item.get("question_no"),
            "prompt": _clean_text(item.get("prompt"), max_len=500),
            "score": item.get("score"),
            "full_score": item.get("full_score"),
            "knowledge_points": item.get("knowledge_points") or [],
        }
        for item in (profile.get("wrong_questions") or [])[:12]
    ]
    homework = [
        {
            "assignment_title": item.get("assignment_title"),
            "subject_name": item.get("subject_name"),
            "assigned_on": _iso(item.get("assigned_on")),
            "status": item.get("status"),
            "score": item.get("score"),
            "note": _clean_text(item.get("note"), max_len=500),
        }
        for item in (profile.get("homework") or [])[:12]
    ]
    report = profile.get("learning_report")
    context = {
        "student_label": student_label,
        "subject_name": (profile.get("summary") or {}).get("subject_name"),
        "summary": profile.get("summary") or {},
        "recent_exams": history,
        "latest_items": latest_items,
        "wrong_questions": wrong_questions,
        "recent_homework": homework,
        "learning_report": (
            {
                "title": _clean_text(report.get("title"), max_len=160),
                "content": _clean_text(report.get("content"), max_len=2000),
            }
            if isinstance(report, dict)
            else None
        ),
        "extra_notes": extra_notes,
    }
    return desensitize_value(context, aliases)


def _normalize_student_comment(
    data: dict[str, Any],
    *,
    subject_name: str,
    tone: str,
) -> dict[str, Any]:
    comment = _clean_text(
        data.get("comment") or data.get("summary") or data.get("text"),
        max_len=3000,
    )
    return {
        "subject_name": subject_name,
        "tone": tone,
        "comment": comment,
        "strengths": _clean_list(data.get("strengths") or data.get("highlights")),
        "growth_areas": _clean_list(
            data.get("growth_areas") or data.get("weaknesses") or data.get("improvements")
        ),
        "suggestions": _clean_list(
            data.get("suggestions") or data.get("advice")
        ),
        "homework_focus": _clean_text(
            data.get("homework_focus") or data.get("homework"),
            max_len=1200,
        ),
        "cautions": _clean_list(data.get("cautions") or data.get("warnings")),
    }


def build_student_comment(
    db: Session,
    *,
    user: User,
    payload: dict[str, Any],
) -> dict[str, Any]:
    student = _student_or_404(db, user, _clean_text(payload.get("student_id")))
    subject_name = _clean_text(payload.get("subject_name"), max_len=80) or None
    profile = comparison_service.build_student_profile(
        db,
        user=user,
        student_id=student.id,
        subject_name=subject_name,
    )
    summary = profile.get("summary") or {}
    extra_notes = _clean_text(payload.get("extra_notes"), max_len=4000)
    if (
        int(summary.get("exam_count") or 0) == 0
        and int(summary.get("homework_count") or 0) == 0
        and int(summary.get("wrong_count") or 0) == 0
        and not extra_notes
    ):
        raise TeachingError(
            "该学生暂无可用成绩、作业或错题数据，请先补充记录或填写教师观察。",
            400,
        )
    aliases = _alias_context(db, user)
    aliases.alias_for(student.name)
    context = _student_context(
        profile,
        aliases,
        extra_notes=desensitize_text(extra_notes, aliases),
    )
    tone = _clean_text(payload.get("tone")) or "warm"
    if tone not in COMMENT_TONES:
        tone = "warm"
    tone_instruction = {
        "warm": "语气温暖、鼓励为主，先肯定具体进步，再提出可执行的改进建议，约 180—260 字。",
        "objective": "语气客观克制，以数据为依据，不夸大进步或问题，约 160—240 字。",
        "concise": "语言精炼，约 100—160 字，突出 2—3 个关键判断和下一步行动。",
    }[tone]
    prompt = (
        "请基于给定学情材料撰写学生评语草稿。只能引用材料中的成绩、排名、作业、错题和教师观察，"
        "不得编造性格、家庭、荣誉或未提供的表现；材料不足处写入 cautions。"
        f"{tone_instruction}学生姓名用给定学生编号指代，由系统回填。"
        '输出结构：{"comment":"完整评语","strengths":["优势"],'
        '"growth_areas":["待提升"],"suggestions":["具体建议"],'
        '"homework_focus":"作业与巩固重点","cautions":["需教师补充"]}\n\n材料：'
        + json.dumps(context, ensure_ascii=False)
    )
    result = _execute_ai(
        mode=_clean_text(payload.get("mode")) or "auto",
        pasted_result=str(payload.get("pasted_result") or ""),
        system=_system_prompt("学生评语草稿助手"),
        prompt=prompt,
        aliases=aliases,
    )
    if result["data"] is None:
        return _envelope(
            available=result["available"],
            mode="prompt",
            model=result["model"],
            prompt=prompt,
            draft=None,
            aliases=aliases,
            restored=False,
        )
    draft = _normalize_student_comment(
        result["data"],
        subject_name=subject_name or str(summary.get("subject_name") or ""),
        tone=tone,
    )
    if not (
        draft["comment"]
        or draft["strengths"]
        or draft["growth_areas"]
        or draft["suggestions"]
    ):
        raise TeachingError(
            "AI 未返回可用的评语内容，请重试或改用提示词复制模式。",
            502 if result["mode"] == "api" else 400,
        )
    draft = restore_value(draft, aliases)
    return _envelope(
        available=result["available"],
        mode=result["mode"],
        model=result["model"],
        prompt=prompt,
        draft=draft,
        aliases=aliases,
        restored=True,
    )


def _normalize_tutoring_plan(data: dict[str, Any]) -> dict[str, Any]:
    weekly_plan: list[dict[str, Any]] = []
    source_plan = (
        data.get("weekly_plan")
        or data.get("plan")
        or data.get("actions")
        or data.get("phases")
        or []
    )
    if isinstance(source_plan, list):
        for index, item in enumerate(source_plan[:8], start=1):
            if isinstance(item, dict):
                weekly_plan.append(
                    {
                        "week": _clean_text(
                            item.get("week") or item.get("phase") or f"第{index}周",
                            max_len=40,
                        ),
                        "focus": _clean_text(item.get("focus"), max_len=240),
                        "tasks": _clean_list(item.get("tasks") or item.get("actions")),
                        "check": _clean_text(
                            item.get("check") or item.get("evidence"),
                            max_len=500,
                        ),
                    }
                )
            elif _clean_text(item):
                weekly_plan.append(
                    {
                        "week": f"第{index}周",
                        "focus": "",
                        "tasks": [_clean_text(item, max_len=500)],
                        "check": "",
                    }
                )
    return {
        "goal": _clean_text(data.get("goal") or data.get("objective"), max_len=1000),
        "current_status": _clean_text(
            data.get("current_status") or data.get("overview"),
            max_len=1600,
        ),
        "strengths": _clean_list(data.get("strengths")),
        "weaknesses": _clean_list(
            data.get("weaknesses") or data.get("growth_areas")
        ),
        "weekly_plan": weekly_plan,
        "practice_strategy": _clean_list(
            data.get("practice_strategy") or data.get("homework_strategy")
        ),
        "follow_up": _clean_list(
            data.get("follow_up") or data.get("measurement")
        ),
        "cautions": _clean_list(data.get("cautions") or data.get("warnings")),
    }


def build_tutoring_plan(
    db: Session,
    *,
    user: User,
    payload: dict[str, Any],
) -> dict[str, Any]:
    student = _student_or_404(db, user, _clean_text(payload.get("student_id")))
    subject_name = _clean_text(payload.get("subject_name"), max_len=80) or None
    target: StudentTarget | None = None
    target_id = _clean_text(payload.get("target_id"))
    if target_id:
        target = _target_or_404(db, user, target_id)
        if target.student_id != student.id:
            raise TeachingError("目标生记录与学生不匹配", 400)
    exam_id = _clean_text(payload.get("exam_id")) or None
    exam: Exam | None = None
    if exam_id:
        exam = _exam_or_404(db, user, exam_id)
    profile = comparison_service.build_student_profile(
        db,
        user=user,
        student_id=student.id,
        subject_name=subject_name,
    )
    summary = profile.get("summary") or {}
    focus = _clean_text(payload.get("focus"), max_len=2000)
    if (
        int(summary.get("exam_count") or 0) == 0
        and int(summary.get("homework_count") or 0) == 0
        and int(summary.get("wrong_count") or 0) == 0
        and target is None
        and not focus
    ):
        raise TeachingError(
            "该学生暂无可用学情或目标记录，请先补充成绩、作业、错题或辅导重点。",
            400,
        )
    aliases = _alias_context(db, user)
    student_label = aliases.alias_for(student.name)
    context = _student_context(profile, aliases)
    context["student_label"] = student_label
    context["teacher_focus"] = desensitize_text(focus, aliases)
    if exam is not None:
        context["current_exam"] = {
            "name": exam.name,
            "subject_name": exam.subject_name,
            "exam_date": _iso(exam.exam_date),
            "full_score": exam.full_score,
            "pass_score": exam.pass_score,
        }
    if target is not None:
        context["target"] = desensitize_value(
            {
                "category": target.category,
                "subject_name": target.subject_name,
                "target_score": target.target_score,
                "target_score_rate": target.target_score_rate,
                "focus_subjects": _json_strings(target.focus_subjects_json),
                "focus_points": target.focus_points,
                "follow_up_cycle": target.follow_up_cycle,
                "next_follow_up_on": _iso(target.next_follow_up_on),
                "status": target.status,
                "note": target.note,
            },
            aliases,
        )
    prompt = (
        "请为教师制定一份 4 周左右的个别化辅导计划草稿。计划要基于给定成绩、错题、作业和目标信息，"
        "明确阶段目标、每周任务、练习策略、检查证据和教师跟进动作；不得编造学生背景或家庭信息。"
        "措施必须可落地、可观察、可调整，避免空泛口号。"
        '输出结构：{"goal":"阶段目标","current_status":"现状判断",'
        '"strengths":["优势"],"weaknesses":["薄弱点"],'
        '"weekly_plan":[{"week":"第1周","focus":"重点","tasks":["任务"],"check":"检查证据"}],'
        '"practice_strategy":["练习策略"],"follow_up":["跟进与复测"],"cautions":["需教师补充"]}\n\n材料：'
        + json.dumps(context, ensure_ascii=False)
    )
    result = _execute_ai(
        mode=_clean_text(payload.get("mode")) or "auto",
        pasted_result=str(payload.get("pasted_result") or ""),
        system=_system_prompt("个别化辅导计划助手"),
        prompt=prompt,
        aliases=aliases,
    )
    if result["data"] is None:
        return _envelope(
            available=result["available"],
            mode="prompt",
            model=result["model"],
            prompt=prompt,
            draft=None,
            aliases=aliases,
            restored=False,
        )
    draft = _normalize_tutoring_plan(result["data"])
    if not (
        draft["goal"]
        or draft["current_status"]
        or draft["weekly_plan"]
        or draft["practice_strategy"]
    ):
        raise TeachingError(
            "AI 未返回可用的辅导计划，请重试或改用提示词复制模式。",
            502 if result["mode"] == "api" else 400,
        )
    draft["subject_name"] = subject_name or (target.subject_name if target else "")
    draft = restore_value(draft, aliases)
    return _envelope(
        available=result["available"],
        mode=result["mode"],
        model=result["model"],
        prompt=prompt,
        draft=draft,
        aliases=aliases,
        restored=True,
    )
