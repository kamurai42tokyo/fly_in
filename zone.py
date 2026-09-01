#!/usr/bin/env python3

from enum import Enum, auto
from pydantic import BaseModel, ConfigDict, Field, field_validator


class ZoneRole(Enum):
    """ ロールタイプを定義 """
    START = auto()
    HUB = auto()
    END = auto()


class ZoneType(Enum):
    """ ゾーンタイプを定義 """
    NORMAL = auto()
    PRIORITY = auto()
    RESTRICTED = auto()
    BLOCKED = auto()


class Zone(BaseModel):
    """ １つのゾーン情報の定義。（不正な値で生成しようとするとエラーになる）"""

    # 生成した値を後天的に変更しないために付けるもの
    model_config = ConfigDict(frozen=True, strict=True)

    role: ZoneRole
    type: ZoneType = ZoneType.NORMAL
    name: str
    x: int
    y: int
    max_drone: int = Field(default=1, ge=1)
    color: str | None = None

    @field_validator("name")
    @staticmethod
    def _check_name(v: str) -> str:
        if not v:
            raise ValueError("ゾーン名が空です")
        if "-" in v:
            raise ValueError("ゾーン名に '-' を含められません")
        if any(c.isspace() for c in v):
            raise ValueError("ゾーン名に空白文字を含められません")
        return v
