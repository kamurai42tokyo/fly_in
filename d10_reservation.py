#!/usr/bin/env python3
"""restricted ゾーンの席の予約状況を管理するモジュール。

このファイルが管理するデータ:
    - Reservation : ゾーン名 → そのゾーンに予約されている席の数。

restricted ゾーンへの移動は 2 ターンかかり、途中の接続では止まれない。
そこで出発する前に到着先の席を予約しておき、予約が取れた機だけを出発させる。
Occupancy が「いま実際にいる機数」を数えるのに対して、こちらは「まだ着いていないが席が埋まる予定の数」を数える。
両方を足した数がゾーンの容量 max_drones を超えないかどうかで、空きを判定する。
不変条件は「合計 == 接続上にいる機数」。
"""

from pydantic import BaseModel


class Reservation(BaseModel):
    """データクラス:
        飛行中のドローンのために確保してある席の数を数える表。
        出発時に reserve を呼び、着地した時に release を呼ぶ。
    """

    # ゾーン名 → そのゾーンに予約されている席の数
    counts: dict[str, int]

    def reserve(self, zone_name: str) -> None:
        """指定したゾーンの予約席を 1 つ増やす（出発時に呼ぶ）

        Args:
            zone_name (str): これから向かうゾーンの名前
        """
        self.counts[zone_name] += 1

    def release(self, zone_name: str) -> None:
        """指定したゾーンの予約席を 1 つ減らす（着地時に呼ぶ）

        Args:
            zone_name (str): ドローンが実際に入ったゾーンの名前
        """
        self.counts[zone_name] -= 1

    def count(self, zone_name: str) -> int:
        """指定したゾーンに予約されている席の数を返す

        Args:
            zone_name (str): 調べたいゾーンの名前

        Returns:
            int: そのゾーンに予約されている席の数
        """
        return self.counts[zone_name]

    @property
    def total(self) -> int:
        """全てのゾーンの予約席の合計（接続上にいる機数と一致するはず）"""
        return sum(self.counts.values())
