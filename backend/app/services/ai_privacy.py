"""AI 请求脱敏与还原：学生姓名使用稳定编号，手机号与证件号不发送。"""

from __future__ import annotations

from dataclasses import dataclass, field
import re
from typing import Any, Iterable

PHONE_RE = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")
ID_CARD_RE = re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)")
PHONE_MASK = "[手机号已隐藏]"
ID_CARD_MASK = "[证件号已隐藏]"


@dataclass
class AliasMap:
    name_to_alias: dict[str, str] = field(default_factory=dict)
    alias_to_name: dict[str, str] = field(default_factory=dict)

    def add_name(self, name: str) -> str:
        cleaned = str(name or "").strip()
        if not cleaned:
            return ""
        existing = self.name_to_alias.get(cleaned)
        if existing:
            return existing
        index = len(self.alias_to_name) + 1
        alias = f"学生{index:02d}"
        while alias in self.alias_to_name:
            index += 1
            alias = f"学生{index:02d}"
        self.name_to_alias[cleaned] = alias
        self.alias_to_name[alias] = cleaned
        return alias

    def alias_for(self, name: str) -> str:
        cleaned = str(name or "").strip()
        if not cleaned:
            return ""
        if cleaned in self.name_to_alias:
            return self.name_to_alias[cleaned]
        return self.add_name(cleaned)

    @property
    def student_count(self) -> int:
        return len(self.alias_to_name)


def build_student_alias_map(students: Iterable[Any]) -> AliasMap:
    ordered = sorted(
        (
            item
            for item in students
            if getattr(item, "deleted_at", None) is None
        ),
        key=lambda item: (
            str(getattr(item, "student_no", "") or "~"),
            str(getattr(item, "name", "") or ""),
            str(getattr(item, "id", "") or ""),
        ),
    )
    aliases = AliasMap()
    for student in ordered:
        aliases.add_name(str(getattr(student, "name", "") or ""))
    return aliases


def desensitize_text(text: Any, aliases: AliasMap) -> str:
    cleaned = str(text or "")
    if not cleaned:
        return ""
    for name, alias in sorted(
        aliases.name_to_alias.items(),
        key=lambda item: len(item[0]),
        reverse=True,
    ):
        if name:
            cleaned = cleaned.replace(name, alias)
    cleaned = PHONE_RE.sub(PHONE_MASK, cleaned)
    cleaned = ID_CARD_RE.sub(ID_CARD_MASK, cleaned)
    return cleaned


def restore_text(text: Any, aliases: AliasMap) -> str:
    cleaned = str(text or "")
    if not cleaned:
        return ""
    for alias, name in sorted(
        aliases.alias_to_name.items(),
        key=lambda item: len(item[0]),
        reverse=True,
    ):
        if alias:
            cleaned = cleaned.replace(alias, name)
    return cleaned


def desensitize_value(value: Any, aliases: AliasMap) -> Any:
    if isinstance(value, str):
        return desensitize_text(value, aliases)
    if isinstance(value, dict):
        return {key: desensitize_value(item, aliases) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [desensitize_value(item, aliases) for item in value]
    return value


def restore_value(value: Any, aliases: AliasMap) -> Any:
    if isinstance(value, str):
        return restore_text(value, aliases)
    if isinstance(value, dict):
        return {key: restore_value(item, aliases) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [restore_value(item, aliases) for item in value]
    return value


def privacy_meta(aliases: AliasMap, *, restored: bool) -> dict[str, Any]:
    return {
        "strategy": "stable_alias",
        "desensitized": True,
        "restored": restored,
        "student_count": aliases.student_count,
    }
