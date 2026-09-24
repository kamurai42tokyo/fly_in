#!/usr/bin/env python3
"""ドローン 1 機の状態を定義するモジュール。

このファイルが管理するデータ:
    - Drone : ドローン１機が通る「経路」と「経路上の位置(何番目のゾーンか)」を管理する。
              プログラムの中で唯一「毎ターン変わる」

このプログラムで唯一の「毎ターン変化する」データクラス。
このデータクラスを更新するのは Simulator クラスだけで、Route クラスは読み取るだけ。
"""

from pydantic import BaseModel
from d4_plan import Route


class Drone(BaseModel):
    """データクラス：
        - ドローン１機が通る「経路」と「経路上の位置(何番目のゾーンか)」を管理する。
        - プログラムの中で唯一「毎ターン変わる」
    """
    drone_id: int           # このドローンのID
    route: Route            # このドローンが通る経路
    route_index: int = 0    # 経路上の何番目の場所 （route.locations） にいるか

    @property
    def on_zone(self) -> bool:
        """ゾーン上にいれば True、接続上にいれば False"""        
        return self.route_index % 2 == 0

    @property
    def cur_location(self) -> str:
        """現在地の名前（ゾーン名、または接続名）"""
        return self.route.locations[self.route_index]

    @property
    def next_zone(self) -> str:
        """次に入るゾーン。ゾーン上なら 2つ先、接続上なら 1つ先"""
        if self.on_zone:
            return self.route.locations[self.route_index + 2]
        else:
            return self.route.locations[self.route_index + 1]

    @property
    def is_arrived(self) -> bool:
        """経路の終点ゾーンに着いていれば True"""
        return self.route_index == len(self.route.locations) - 1
