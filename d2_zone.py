#!/usr/bin/env python3
"""ゾーンのデータを定義するモジュール。

このファイルが管理するデータ:
    - ZoneRole : ゾーンの役割 (START / HUB / END) の区別。
    - ZoneType : ゾーンの種別 (NORMAL / PRIORITY / RESTRICTED / BLOCKED)。
    - Zone     : ゾーン 1 つ分の情報 (名前・x y 座標・種別・容量 max_drones・色)。

いずれもマップファイルのパース時に確定する読み取り専用データで、シミュレーション中に変化することはない。
"""

from enum import Enum, auto
from pydantic import (
    BaseModel, ConfigDict, Field, field_validator, model_validator
)
from typing import Any
import sys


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
    """データクラス：
        - ゾーン 1 つ分の「名前・x y 座標・種別・容量 max_drones・色」を管理する。
        - パース時に確定する読み取り専用データで、シミュレーション中は変化しない。
        - 不正な値で生成しようとするとエラーになる。
    """

    # 生成した値を後天的に変更しないために付けるもの
    model_config = ConfigDict(frozen=True, strict=True)

    role: ZoneRole                              # ゾーンのロールタイプ (ZoneRole)
    name: str                                   # ゾーン名
    x: int                                      # ゾーンの x座標
    y: int                                      # ゾーンの y座標
    zone_type: ZoneType = ZoneType.NORMAL       # ゾーンタイプ (ZoneType)
    max_drones: int = Field(default=1, ge=1)    # ゾーンの容量
    color: str | None = None                    # ゾーンの色

    @model_validator(mode="before")
    @staticmethod
    def _set_unlimited_capacity(kwargs: dict[str, Any]) -> dict[str, Any]:
        """start_hub と end_hub の容量 max_drones を無制限に置き換える

        全機が start に並び、end には何機でも届けられるため、この 2 つの
        ゾーンでは max_drones の指定を無視する。

        Args:
            kwargs (dict[str, Any]): 検証前のフィールドの値の一覧

        Returns:
            dict[str, Any]: start_hub と end_hub の max_drones を
                sys.maxsize に置き換えた値の一覧
        """
        if kwargs['role'] in (ZoneRole.START, ZoneRole.END):
            kwargs['max_drones'] = sys.maxsize
        return kwargs

    @field_validator("name")
    @staticmethod
    def _check_name(v: str) -> str:
        """name のゾーン名が識別子として使える文字列かを検証する

        Args:
            v (str): 検証対象のゾーン名 （name の値）

        Raises:
            ValueError: ゾーン名が空文字である
            ValueError: ゾーン名に '-' が含まれている （接続情報の区切り文字と衝突するため）
            ValueError: ゾーン名に空白文字が含まれている

        Returns:
            str: 検証を通過したゾーン名
        """
        if not v:
            raise ValueError("ゾーン名が空です")
        if "-" in v:
            raise ValueError("ゾーン名に '-' を含められません")
        if any(c.isspace() for c in v):
            raise ValueError("ゾーン名に空白文字を含められません")
        return v
