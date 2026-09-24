#!/usr/bin/env python3
"""MapData から運行計画 Plan を作るモジュール。

このファイルが担う処理:
    - Planner : Pathfinder で最短経路を 1 本ずつ探し、見つけた経路が使う容量を差し引いたマップで次の経路を探す。
                これを繰り返して経路の一覧を作り、各ドローンに経路を割り当て、理論下界 lower_bound を計算する。

入力は MapData、出力は Plan。
ドローンを実際に動かす処理 (ターン進行) は Simulator が担うので、ここでは扱わない。
"""

from d_types import Route, Plan, MapData, Zone, ZoneRole, ZoneType, Connection
from p4_pathfinder import Pathfinder
from errors import UnreachableError
from math import ceil
import sys


class Planner:
    """ 処理クラス: Mapdata を受け取って Plan を作成する """

    def __init__(self, map_data: MapData) -> None:
        """MapData を受け取り、経路探索の対象として保持する

        Args:
            map_data (MapData): マップファイルの全行の情報を見渡せるクラス
        """

        # マップデータ
        self._map_data: MapData = map_data

    def _calc_width(self, pathfinder: Pathfinder, locations: list[str]) -> int:
        """width を計算する

        Args:
            pathfinder (Pathfinder): 隣接情報
            locations (list[str]): 経路の要素のリスト

        Returns:
            int: その経路の容量
        """
        width: int = sys.maxsize
        for i, location in enumerate(locations):
            if i % 2 == 0:
                # ゾーンの width を計算
                zone: Zone = \
                    self._map_data.find_zone(location)
                if zone.name in (pathfinder._start_name, pathfinder._end_name):
                    continue
                cur_width: int = zone.max_drones
            else:
                # 接続の width を計算
                connection: Connection = \
                    self._map_data.find_connection(
                        locations[i - 1], locations[i + 1])
                cur_width = connection.max_link_capacity
            if width > cur_width:
                width = cur_width
            if width == 1:
                return 1
        assert width >= 1
        return width

    def _entry_cost(self, pathfinder: Pathfinder, zone_name: str) -> int:
        """zone_name のゾーンに入るのにかかるターン数を返す

        Args:
            pathfinder (Pathfinder): 隣接情報
            zone_name (str): ゾーン名

        Returns:
            int: そのゾーンに入るためのコスト （ゾーンタイプに依存）
        """
        zone_type: ZoneType = self._map_data.find_zone(zone_name).zone_type
        if zone_type == ZoneType.RESTRICTED:
            return 2
        return 1

    def _find_shortest_cost(self, pathfinder: Pathfinder) -> Route:
        """最短経路１本を見つけて返す

        Args:
            pathfinder (Pathfinder): 隣接情報

        Returns:
            Route: 現在のマップ上での最短の経路１本
        """
        locations: list[str] = [pathfinder._start_name]
        cur_zone: str = pathfinder._start_name
        while not cur_zone == pathfinder._end_name:
            next_zone: str = min(
                pathfinder.adjacency[cur_zone],
                key=lambda n: (
                    self._entry_cost(pathfinder, n) +
                    pathfinder._cost_to_end[n][0],
                    pathfinder._cost_to_end[n][1]
                )
            )

            # 接続名を locations へ追加
            locations.append(
                self._map_data.find_connection(cur_zone, next_zone).name)

            # ゾーン名を locations へ追加
            locations.append(next_zone)

            cur_zone = next_zone
        width: int = self._calc_width(pathfinder, locations)
        return Route(
            locations=locations,
            cost=pathfinder._cost_to_end[pathfinder._start_name][0],
            width=width
        )

    def _update_zones(self, cur_route: Route) -> list[Zone]:
        """ゾーン情報の更新

        Args:
            cur_route (Route): 直前に決定した最短経路

        Returns:
            list[Zone]: 直前に決定した最短経路の容量を差し引いて更新したゾーン情報
        """
        update_zones: list[Zone] = []
        for zone in self._map_data.zones:
            if zone.name in cur_route.locations and zone.role == ZoneRole.HUB:
                after_max_drones: int = zone.max_drones - cur_route.width
                if not after_max_drones:
                    after_zone_type: ZoneType = ZoneType.BLOCKED
                else:
                    after_zone_type = zone.zone_type
                update_zones.append(zone.model_copy(update={
                    "zone_type": after_zone_type,
                    "max_drones": after_max_drones
                }))
            else:
                update_zones.append(zone)
        return update_zones

    def _update_connections(self, cur_route: Route) -> list[Connection]:
        """接続情報の更新

        Args:
            cur_route (Route): 直前に決定した最短経路

        Returns:
            list[Connection]: 直前に決定した最短経路の容量を差し引いて更新した接続情報
        """
        update_connections: list[Connection] = []
        for connection in self._map_data.connections:
            if connection.name in cur_route.locations:
                after_max_link_capacity: int = \
                    connection.max_link_capacity - cur_route.width
                if after_max_link_capacity > 0:
                    update_connections.append(
                        connection.model_copy(update={
                            "max_link_capacity": after_max_link_capacity
                        }))
            else:
                update_connections.append(connection)
        return update_connections

    def _update_map_data(self, cur_route: Route) -> None:
        """マップデータを既存の route が利用する容量を差し引いたものへ更新する

        Args:
            cur_route (Route): 直前に決定した最短経路
        """
        self._map_data = self._map_data.model_copy(update={
            "zones": self._update_zones(cur_route),
            "connections": self._update_connections(cur_route)
        })

    def _assign_drones(self, routes: list[Route]) -> dict[int, Route]:
        """ドローン１機ごとに、最も早く end に到着できる経路を割り当てる

        Args:
            routes (list[Route]): すべての経路

        Returns:
            dict[int, Route]: ドローンの機番号と、そのドローンが選ぶ最短経路の組み合わせ
        """
        # {機番号: 選んだ経路}
        assignment: dict[int, Route] = {}

        # (経路, その経路を通る機数)
        route_assignment_counts: list[tuple[Route, int]] = []

        # passed_counts を初期化
        for route in routes:
            route_assignment_counts.append((route, 0))

        # ドローンごとの最短経路を記録
        for drone_no in range(self._map_data.nb_drones):
            arrival_turns: list[tuple[int, Route]] = []
            for route, drone_count in route_assignment_counts:

                # この経路に同時に入れる機を1組として、このドローンは何組目か
                wave_no: int = ceil((drone_count + 1) / route.width)

                # wave_no に応じて変化する待ちターン数
                wait_turns: int = wave_no - 1

                # このドローンが、この経路を通るのに必要ターン数
                arrival_turn: int = route.cost + wait_turns
                arrival_turns.append((arrival_turn, route))

            # このドローンにおける最短経路を算出
            best_route: Route = min(arrival_turns, key=lambda x: x[0])[1]

            # このドローンにおける最短経路を記録
            assignment[drone_no] = best_route

            # passed_counts を更新
            for i, (route, drone_count) in enumerate(route_assignment_counts):
                if route is best_route:
                    route_assignment_counts[i] = (route, drone_count + 1)
                    break
        return assignment

    def _calc_lower_bound(
        self, routes: list[Route], assignment: dict[int, Route]
    ) -> int:
        """理論下界（どんなに上手く流してもこれ未満にはならないターン数）を計算する

        経路 1 本に k 機を流すと、先頭の 1 機は cost ターンで着き、
        後続は width 機ずつの組に分かれて 1 ターンずつ遅れて出発する。
        よってその経路の最後の 1 機が着くのは cost + ceil(k / width) - 1 ターン目。
        全機が着き終わるのは最も遅い経路の値なので、経路ごとの値の最大を返す。

        待ち・詰まり・restricted の予約待ちを一切考えない理想値なので、
        実測ターン数がこれを下回ることはない。

        Args:
            routes (list[Route]): すべての経路
            assignment (dict[int, Route]): 機ID と、その機が通る経路の組み合わせ

        Returns:
            int: 全機が end へ着くのに必要な、理論上の最小ターン数
        """
        lower_bound: int = 0
        for route in routes:
            # この経路に割り当てられたドローンの数
            drone_count: int = sum(
                1 for assigned in assignment.values() if assigned is route)
            if not drone_count:
                # 1 機も通らない経路は、全体の終了ターンに影響しない
                continue

            # この経路の最後の 1 機が end へ着くターン
            last_arrival_turn: int = \
                route.cost + ceil(drone_count / route.width) - 1
            if lower_bound < last_arrival_turn:
                lower_bound = last_arrival_turn
        return lower_bound

    def plan(self) -> Plan:
        """様々な要素を組み合わせて Plan を作成する

        Raises:
            UnreachableError: start から end までの経路が存在しない

        Returns:
            Plan: 複数のドローンが利用する経路の情報等をひとまとめにしたもの
        """
        # 経路を優先度順に list へ格納する
        routes: list[Route] = []
        while True:
            pathfinder: Pathfinder = Pathfinder(self._map_data)
            if not pathfinder.is_reachable():
                if routes:
                    break
                else:
                    raise UnreachableError("no path from start to end")
            cur_route: Route = self._find_shortest_cost(pathfinder)
            routes.append(cur_route)
            self._update_map_data(cur_route)

        # ドローン１機ごとにおける、最短の経路の番号を割り当てる
        assignment: dict[int, Route] = self._assign_drones(routes)

        # 実測ターン数と比べるための物差し（フェーズ④の 4-3 で使う）
        lower_bound: int = self._calc_lower_bound(routes, assignment)
        return Plan(
            routes=routes,
            assignment=assignment,
            lower_bound=lower_bound
        )
