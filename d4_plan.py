#!/usr/bin/env python3
"""運行計画のデータを定義するモジュール。

このファイルが管理するデータ:
    - Route : 経路 1 本。「ゾーン → 接続 → ゾーン → ... → ゾーン」の
              並び (locations) と、各場所にいるターン (turns)、その経路の総コスト。
    - Plan  : 「機 ID → その機が通る Route」の割り当て。

いずれも frozen=True の読み取り専用データで、Planner クラスが組み立てたあとは
シミュレーション中に一切変化しない。
"""

from pydantic import BaseModel, ConfigDict


class Route(BaseModel):
    """データクラス：
        - 経路 1 本の「ゾーン → 接続 → ゾーン → ... → ゾーン」の並びと、各場所にいるターン・総コストを管理する。
        - Planner が組み立てたあとは変化しない読み取り専用データ。
    """
    model_config = ConfigDict(frozen=True)

    # この経路を構成する要素の名前を、 「ゾーン → 接続 → ゾーン → ... → ゾーン」 の順に並べたもの
    locations: list[str]

    # locations の各場所に、何ターン目にいるか （locations と同じ長さ）
    turns: list[int]
    cost: int           # この経路を移動するための総コスト


class Plan(BaseModel):
    """データクラス：
        - 「機 ID → その機が通る Route」の割り当てを管理する。
        - Planner が組み立てたあとは変化しない読み取り専用データ。
    """
    model_config = ConfigDict(frozen=True)

    assignment: dict[int, Route]    # 「機ID： 経路番号」の組み合わせ
