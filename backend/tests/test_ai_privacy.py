"""S9-7 AI 隐私脱敏单元测试。"""

from __future__ import annotations

from types import SimpleNamespace

from app.services.ai_privacy import (
    build_student_alias_map,
    desensitize_text,
    desensitize_value,
    privacy_meta,
    restore_text,
    restore_value,
)


def _student(
    *,
    student_id: str,
    student_no: str,
    name: str,
    deleted: bool = False,
) -> SimpleNamespace:
    return SimpleNamespace(
        id=student_id,
        student_no=student_no,
        name=name,
        deleted_at="2026-01-01" if deleted else None,
    )


def test_student_alias_map_is_stable_and_skips_deleted_students() -> None:
    students = [
        _student(student_id="b", student_no="202602", name="张三"),
        _student(student_id="a", student_no="202601", name="李四"),
        _student(student_id="c", student_no="202600", name="已删除", deleted=True),
    ]

    first = build_student_alias_map(students)
    second = build_student_alias_map(list(reversed(students)))

    assert first.name_to_alias == {"李四": "学生01", "张三": "学生02"}
    assert second.name_to_alias == first.name_to_alias
    assert first.alias_for("王五") == "学生03"
    assert first.student_count == 3


def test_text_and_nested_data_are_desensitized_and_restored() -> None:
    aliases = build_student_alias_map(
        [
            _student(student_id="a", student_no="202601", name="李四"),
            _student(student_id="b", student_no="202602", name="张三"),
        ]
    )
    id_card = "450102200801011234"
    raw = (
        "张三的电话是13800138000，证件号450102200801011234；"
        "张三与李四需要分层练习，张三得分85。"
    )

    masked = desensitize_text(raw, aliases)

    assert "张三" not in masked
    assert "李四" not in masked
    assert "13800138000" not in masked
    assert id_card not in masked
    assert "学生02" in masked
    assert "[手机号已隐藏]" in masked
    assert "[证件号已隐藏]" in masked

    restored = restore_text(masked, aliases)
    assert "张三" in restored
    assert "李四" in restored
    assert "学生02" not in restored
    assert "13800138000" not in restored
    assert id_card not in restored

    nested = desensitize_value(
        {
            "student": "张三",
            "comments": ["李四进步明显", {"phone": "13900139000"}],
        },
        aliases,
    )
    assert nested["student"] == "学生02"
    assert nested["comments"][0].startswith("学生01")
    assert nested["comments"][1]["phone"] == "[手机号已隐藏]"

    restored_nested = restore_value(nested, aliases)
    assert restored_nested["student"] == "张三"
    assert restored_nested["comments"][0].startswith("李四")
    assert restored_nested["comments"][1]["phone"] == "[手机号已隐藏]"

    meta = privacy_meta(aliases, restored=True)
    assert meta == {
        "strategy": "stable_alias",
        "desensitized": True,
        "restored": True,
        "student_count": 2,
    }
