#!/usr/bin/env python3
"""MapData から運行計画 Plan を作るモジュール。

このファイルが担う処理:
    - Planner : start から end へ到達できるかを確かめ、Router にドローン 1 機ごとの
                経路を決めてもらい、機 ID と経路の対応表とともに Plan にまとめる。

入力は MapData、出力は Plan。
経路そのものを探すのは Router が担うので、ここでは扱わない。
ドローンを実際に動かす処理 (ターン進行) は Simulator が担うので、ここでは扱わない。
"""

from d_types import Route, Plan, MapData
from p3_pathfinder import Pathfinder
from p4_router import Router
from errors import UnreachableError


class Planner:
    """ 処理クラス: MapData を受け取って Plan を作成する """

    def __init__(self, map_data: MapData) -> None:
        """MapData を受け取り、経路探索の対象として保持する

        Args:
            map_data (MapData): マップファイルの全行の情報を見渡せるクラス
        """

        # マップデータ
        self._map_data: MapData = map_data

    def plan(self) -> Plan:
        """様々な要素を組み合わせて Plan を作成する

        Raises:
            UnreachableError: start から end までの経路が存在しない

        Returns:
            Plan: 複数のドローンが利用する経路の情報等をひとまとめにしたもの
        """
        # start から end まで繋がっているかを確かめる
        if not Pathfinder(self._map_data).is_reachable():
            raise UnreachableError("no path from start to end")

        # ドローン 1 機につき 1 本ずつ、最も早く着ける経路を決めてもらう
        routes: list[Route] = Router(self._map_data).route()

        # 機 ID と、その機が通る経路の対応表を作る
        assignment: dict[int, Route] = {
            drone_no: routes[drone_no]
            for drone_no in range(self._map_data.nb_drones)
        }
        return Plan(
            routes=routes,
            assignment=assignment
        )
