#!/usr/bin/env python3
"""運行計画のデータを定義するモジュール。

このファイルが管理するデータ:
    - Route : 最短経路 1 本。「ゾーン → 接続 → ゾーン → ... → ゾーン」の
              並び (locations) と、その経路の総コスト・容量。
    - Plan  : 使用する経路の一覧と、「機 ID → その機が通る Route」の割り当て、
              および理論下界 lower_bound（実測ターン数と比べる物差し）。

いずれも frozen=True の読み取り専用データで、Planner クラスが組み立てたあとは
シミュレーション中に一切変化しない。
"""

from pydantic import BaseModel, ConfigDict


class Route(BaseModel):
    """データクラス：
        - 最短経路 1 本の「ゾーン → 接続 → ゾーン → ... → ゾーン」の並びと、総コスト・容量を管理する。
        - Planner が組み立てたあとは変化しない読み取り専用データ。
    """
    model_config = ConfigDict(frozen=True)

    # この経路を構成する要素の名前を、 「ゾーン → 接続 → ゾーン → ... → ゾーン」 の順に並べたもの
    locations: list[str]

    cost: int           # この経路を移動するための総コスト
    width: int          # この経路の容量


class Plan(BaseModel):
    """データクラス：
        - ドローンが使う「経路の一覧」と「機 ID → その機が通る Route」の割り当てを管理する。
        - Planner が組み立てたあとは変化しない読み取り専用データ。
    """
    model_config = ConfigDict(frozen=True)

    routes: list[Route]             # 使う経路の一覧　
    assignment: dict[int, Route]    # 「機ID： 経路番号」の組み合わせ
    lower_bound: int                # 全機が end へ着くのに必要な、理論上の最小ターン数
