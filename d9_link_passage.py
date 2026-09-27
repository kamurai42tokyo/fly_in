#!/usr/bin/env python3
"""そのターンに各接続を何機が通ったかを管理するモジュール。

このファイルが管理するデータ:
    - LinkPassage : 接続の正規化キー (Connection.name) → そのターンに通過した機数。

接続容量 max_link_capacity は「同じ接続を同時に (＝同じターンに) 通過できる機数」の上限なので、
その判定にはターン内の通過数が要る。
"""

from pydantic import BaseModel


class LinkPassage(BaseModel):
    """データクラス:
        1 ターンの間に各接続を通過したドローンの数を数える表。
        毎ターンの先頭で reset を呼び、ドローンが接続を通るたびに add を呼ぶ。
    """

    # 接続の正規化キー （Connection.name） → そのターンに通過したドローンの数
    counts: dict[str, int]

    def reset(self) -> None:
        """全ての接続の通過数を 0 に戻す（毎ターンの先頭で呼ぶ）"""
        for connection_name in self.counts:
            self.counts[connection_name] = 0

    def add(self, connection_name: str) -> None:
        """指定した接続の通過数を 1 増やす

        Args:
            connection_name (str): ドローンが通る接続の正規化キー （Connection.name）
        """
        self.counts[connection_name] += 1

    def count(self, connection_name: str) -> int:
        """そのターンに指定した接続を通過したドローンの数を返す

        Args:
            connection_name (str): 調べたい接続の正規化キー （Connection.name）

        Returns:
            int: そのターンにその接続を通過したドローンの数
        """
        return self.counts[connection_name]

    @property
    def total(self) -> int:
        """そのターンに全ての接続を通過したドローンの数の合計"""
        return sum(self.counts.values())
