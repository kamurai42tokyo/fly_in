#!/usr/bin/env python3
"""予約表の 1 枠を指すデータを定義するモジュール。

このファイルが管理するデータ:
    - Slot : 「どの場所の、何ターン目の枠か」の組。

Router が持つ予約表 (場所とターンの組 → その枠を使う機数) のキーとして使う。
場所はゾーン名のことも接続名のこともあるため、State の zone_name とは別の名前にしてある。
探索が終われば捨てられる。
"""

from pydantic import BaseModel, ConfigDict


class Slot(BaseModel):
    """データクラス：
        - 予約表の 1 枠「どの場所の、何ターン目の枠か」を管理する。
        - 辞書のキーに使うため、生成後は変更しない （frozen）。
    """

    # 生成した値を後天的に変更しないために付けるもの
    model_config = ConfigDict(frozen=True, strict=True)

    location_name: str  # 枠がある場所の名前 （ゾーン名、または接続名）
    turn: int           # その枠のターン
