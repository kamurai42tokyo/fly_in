#!/usr/bin/env python3
"""MapData の上で経路探索の下ごしらえをするモジュール。

このファイルが担う処理:
    - Pathfinder : MapData から blocked ゾーンを除いた隣接リスト({ゾーン名: 繋がっているゾーン名のリスト}) を作り、
                   start から end まで繋がっているかを判定し、各ゾーンから end までの最短コストと優先度を計算する。

MapData そのものは書き換えず、探索用の見え方をこのクラスの中だけで作る。
呼び出すのは Planner だけ。
"""

from d_types import MapData, ZoneType, ZoneRole
from errors import UnreachableError
import heapq


class Pathfinder:
    """ MapDataを受け取り、隣接リスト({"ゾーン名": [隣のゾーン名]})に変換する。 """

    def __init__(self, map_data: MapData) -> None:
        """MapData を受け取り、探索に使う隣接情報とコスト情報を用意する

        Args:
            map_data (MapData): マップファイルの全行の情報を見渡せるクラス

        Raises:
            UnreachableError: start_hub または end_hub のゾーンタイプが
                blocked である （_build_adjacency から送出される）
        """

        self._map_data: MapData = map_data      # マップデータ
        self._start_name: str = ""              # start_hub の名前
        self._end_name: str = ""                # end_hub の名前

        # 隣接情報 （{ゾーン名: そのゾーンと繋がっているゾーンのリスト}）
        self.adjacency: dict[str, list[str]] = self._build_adjacency()

        # そのゾーンのend までの最短コストと優先度 （{ゾーン名: endまでの最短コストと優先度}）
        self._cost_to_end: dict[str, tuple[int, int]] = self._set_cost_to_end()

    def _build_adjacency(self) -> dict[str, list[str]]:
        """隣接情報を定義

        Raises:
            UnreachableError: start_hub のゾーンタイプが blocked である
            UnreachableError: end_hub のゾーンタイプが blocked である

        Returns:
            dict[str, list[str]]: 隣接情報 （ゾーン: そのゾーンと繋がっているゾーンのリスト）
        """
        adjacency: dict[str, list[str]] = {}

        # blocked 以外のゾーンを adjacency に key として追加
        for zone in self._map_data.zones:
            if not zone.zone_type == ZoneType.BLOCKED:
                adjacency[zone.name] = []

                # start と end の名前を記録
                if zone.role == ZoneRole.START:
                    self._start_name = zone.name
                elif zone.role == ZoneRole.END:
                    self._end_name = zone.name

        # key として start もしくは end が存在しない場合エラー
        if not self._start_name:
            raise UnreachableError(
                "start_hub is blocked")
        if not self._end_name:
            raise UnreachableError(
                "end_hub is blocked")

        # key に対応した接続情報を value として追加
        for zone_name in adjacency:
            for connection in self._map_data.connections:
                if zone_name == connection.zone1 \
                        and connection.zone2 in adjacency:
                    adjacency[zone_name].append(connection.zone2)
                elif zone_name == connection.zone2 \
                        and connection.zone1 in adjacency:
                    adjacency[zone_name].append(connection.zone1)
        return adjacency

    def is_reachable(self) -> bool:
        """start から end まで繋がっているかチェック

        Returns:
            bool: start から end まで繋がっていたら True、繋がっていなければ False
        """
        cur_level: list[str] = [self._start_name]
        next_level: list[str] = []
        levels: list[list[str]] = [cur_level]

        while cur_level and self._end_name not in cur_level:
            for cur_level_zone in cur_level:
                for next_zone in self.adjacency[cur_level_zone]:
                    if all(next_zone not in level for level in levels) \
                            and next_zone not in next_level:
                        next_level.append(next_zone)
            levels.append(next_level)
            cur_level = next_level
            next_level = []
        return self._end_name in cur_level

    def _set_cost_to_end(self) -> dict[str, tuple[int, int]]:
        """key=ゾーン名, value=そのゾーンにおける end までの最短コストと優先度のタプル

        Returns:
            dict[str, tuple[int, int]]: ゾーン名: そのゾーンにおける end までの最短コストと優先度のタプル
        """
        heap: list[tuple[int, int, str]] = [(0, 2, self._end_name)]
        cost_to_end: dict[str, tuple[int, int]] = {}
        while heap:
            cost, priority, name = heapq.heappop(heap)
            if name in cost_to_end:
                continue
            cost_to_end[name] = (cost, priority)
            for neighbor in self.adjacency[name]:
                if neighbor in cost_to_end:
                    continue

                # neighbor から name へ入る時のコスト
                name_type: ZoneType = \
                    self._map_data.find_zone(name).zone_type
                if name_type == ZoneType.RESTRICTED:
                    name_cost = 2
                else:
                    name_cost = 1

                # neighbor自身の優先度
                neighbor_type: ZoneType = \
                    self._map_data.find_zone(neighbor).zone_type
                if neighbor_type == ZoneType.PRIORITY:
                    neighbor_priority = 1
                else:
                    neighbor_priority = 2

                # neighbor に入る時のコストと優先度を heap に記録
                heapq.heappush(
                    heap, (cost + name_cost, neighbor_priority, neighbor))

        return cost_to_end
