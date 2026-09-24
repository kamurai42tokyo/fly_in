#!/usr/bin/env python3
"""場所ごとの「いま何機いるか」を管理するモジュール。

このファイルが管理するデータ:
    - Occupancy : 場所の名前 (ゾーン名または接続名) → その場所にいる機数。

ターンをまたいで持ち越す状態で、ドローンが動くたびに増減する。
不変条件は「合計 == 未到着の機数」。
このクラスが答えるのは「いまどこに何機いるか」だけで、
そのターンに接続を何機通ったか (LinkPassage) や、
これから入る席の予約 (Reservation) は扱わない。
"""

from pydantic import BaseModel


class Occupancy(BaseModel):
    """データクラス:
        ゾーンと接続の現在の使用状況を数える表。
        ドローンが出発したら remove、到着したら add を呼ぶ。
    """

    # 場所の名前 （ゾーン名、または接続名） → その場所にいるドローンの数
    counts: dict[str, int]

    def add(self, location: str) -> None:
        """指定した場所の機数を 1 増やす

        Args:
            location (str): ドローンが入る場所の名前 （ゾーン名、または接続名）
        """
        self.counts[location] += 1

    def remove(self, location: str) -> None:
        """指定した場所の機数を 1 減らす

        Args:
            location (str): ドローンが出て行く場所の名前 （ゾーン名、または接続名）
        """
        self.counts[location] -= 1

    def count(self, location: str) -> int:
        """指定した場所にいるドローンの数を返す

        Args:
            location (str): 調べたい場所の名前 （ゾーン名、または接続名）

        Returns:
            int: その場所にいるドローンの数
        """
        return self.counts[location]

    @property
    def total(self) -> int:
        """全ての場所にいるドローンの数の合計（未到着の機数と一致するはず）"""
        return sum(self.counts.values())
