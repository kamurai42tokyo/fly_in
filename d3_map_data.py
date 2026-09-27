#!/usr/bin/env python3
"""マップファイル 1 つ分の事実をまとめたデータを定義するモジュール。

このファイルが管理するデータ:
    - MapData : ドローン数 nb_drones・全ゾーンの一覧 zones・全接続の一覧 connections。
                名前からゾーンや接続を引く find_zone / find_connection も持つ。

「地図に書いてある事実」だけを持つ読み取り専用データ。
探索の都合で blocked を除いた見え方が必要な場合は、ここからは消さず Pathfinder 側で作る。
"""

from pydantic import BaseModel, ConfigDict, Field, field_validator
from d1_zone import Zone, ZoneRole
from d2_connection import Connection


class MapData(BaseModel):
    """データクラス：
        - マップファイル 1 つ分の「ドローン数・全ゾーン・全接続」を管理する。
        - 名前からゾーンや接続を引く find_zone / find_connection を持つ。
        - 「地図に書いてある事実」だけを持つ読み取り専用データ。
    """

    # 生成した値を後天的に変更しないために付けるもの
    model_config = ConfigDict(frozen=True)

    # ドローン数 （桁違いの値は計算が終わらないので上限を設ける）
    nb_drones: int = Field(ge=1, le=100_000)
    zones: list[Zone]                   # ゾーン情報
    connections: list[Connection]       # 接続情報

    # start および end が重複して存在する、もしくは存在しない場合にエラーを発生させる
    @field_validator("zones")
    @staticmethod
    def _check_zones(zones: list[Zone]) -> list[Zone]:
        """zones の中に start_hub と end_hub がちょうど１つずつあるかを検証する

        Args:
            zones (list[Zone]): 検証対象のゾーン情報の一覧 （zones の値）

        Raises:
            ValueError: start_hub のゾーンが１つも存在しない
            ValueError: end_hub のゾーンが１つも存在しない
            ValueError: start_hub のゾーンが２つ以上存在する
            ValueError: end_hub のゾーンが２つ以上存在する

        Returns:
            list[Zone]: 検証を通過したゾーン情報の一覧
        """
        nb_start_hub: int = 0
        nb_end_hub: int = 0
        for zone in zones:
            if zone.role == ZoneRole.START:
                nb_start_hub += 1
            elif zone.role == ZoneRole.END:
                nb_end_hub += 1
        if not nb_start_hub:
            raise ValueError("Missing start_hub: exactly one is required")
        if not nb_end_hub:
            raise ValueError("Missing end_hub: exactly one is required")
        if nb_start_hub > 1:
            raise ValueError("Multiple start_hub zones found: "
                             "exactly one is required")
        if nb_end_hub > 1:
            raise ValueError("Multiple end_hub zones found: "
                             "exactly one is required")
        return zones

    def find_zone(self, zone_name: str) -> Zone:
        """zone_name に対応した Zone 情報を取得する

        Args:
            zone_name (str): ゾーン名

        Returns:
            Zone: ゾーン情報
        """
        for zone in self.zones:
            if zone.name == zone_name:
                return zone
        assert False

    def find_connection(self, zone1: str, zone2: str) -> Connection:
        """zone1_name と zone2_name に対応した Connection 情報を取得する

        Args:
            zone1 (str): ゾーン名1
            zone2 (str): ゾーン名2

        Returns:
            Connection: 接続情報
        """
        if zone1 <= zone2:
            gt_flag: bool = True
        else:
            gt_flag = False
        for connection in self.connections:
            if gt_flag:
                if connection.zone1 == zone1 and connection.zone2 == zone2:
                    return connection
            else:
                if connection.zone1 == zone2 and connection.zone2 == zone1:
                    return connection
        assert False
