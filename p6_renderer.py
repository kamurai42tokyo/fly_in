#!/usr/bin/env python3
"""シミュレーション結果を標準出力に書き出すモジュール。

このファイルが担う処理:
    - Renderer : SimulationResult の各ターンの移動を 1 ターン 1 行の規定形式に変換して出力し、
                 総ターン数と二次指標を表示し、MapData の座標と色で盤面を描く。

入力は SimulationResult と Plan と MapData、出力は標準出力。
データクラスの作成や更新はしない。
出力先が先に閉じられたときに BrokenPipeError を発生させる。
"""

from d_types import MapData, ZoneRole, SimulationResult, Turn, Move
from colors import LIGHT, RESET


class Renderer:
    """処理クラス：
        SimulationResult を課題規定の書式のテキストにして標準出力へ書く。
    """

    def __init__(self, map_data: MapData, simulation_result: SimulationResult,
                 capacity_info: bool) -> None:
        """マップ情報とシミュレーション結果を受け取り、出力の材料として保持する

        Args:
            map_data (MapData): マップファイルの全行の情報を見渡せるクラス
            simulation_result (SimulationResult): 全ターンの移動の履歴
            capacity_info (bool): 各ターンの容量の使用状況も出力するか
                （--capacity-info オプションが付いていれば True）
        """
        self._map_data: MapData = map_data

        # 全ターンの移動の情報
        self._turns: list[Turn] = simulation_result.turns

        # --capacity-info オプションの状態（True/False）
        self._capacity_info: bool = capacity_info

        # --capacity-info オプション時に出力する各容量を保持する辞書型
        self._capacity: dict[str, int] = self._build_capacity()

        # このターンに各接続を通った機数（接続名 → 機数）
        self._passage: dict[str, int] = self._build_passage()

    def _find_connection_name(self, move: Move) -> str:
        """1 回の移動が通った接続の名前 （Connection.name） を返す

        restricted ゾーンの前後では移動元か移動先が接続名になるので、
        ゾーン名の一覧に無い側をそのまま接続名として扱う。

        Args:
            move (Move): ドローン 1 機の 1 ターン分の移動

        Returns:
            str: その移動が通った接続の名前 （Connection.name）
        """
        # 移動元もしくは移動先がゾーン名一覧に無ければ、それを接続名そのものとして返す
        zone_names: set[str] = {zone.name for zone in self._map_data.zones}
        if move.src not in zone_names:
            return move.src
        if move.dest not in zone_names:
            return move.dest

        # 両方ゾーン名なら、その２ゾーンを結ぶ接続名を返す
        return self._map_data.find_connection(move.src, move.dest).name

    def _build_capacity(self) -> dict[str, int]:
        """場所ごとの占有数の表を、start_hub に全機を置いた状態で作る

        Returns:
            dict[str, int]: 場所の名前 （ゾーン名、または接続名） → そこにいる機数
        """
        capacity: dict[str, int] = {}

        for zone in self._map_data.zones:
            if zone.role == ZoneRole.START:
                capacity[zone.name] = self._map_data.nb_drones
            else:
                capacity[zone.name] = 0
        for connection in self._map_data.connections:
            capacity[connection.name] = 0

        return capacity

    def _build_passage(self) -> dict[str, int]:
        """接続の通過数を、全接続 0 で初期化した辞書型を作る

        Returns:
            dict[str, int]: 接続名 → そのターンにその接続を通った機数
        """
        passage: dict[str, int] = {}

        for connection in self._map_data.connections:
            passage[connection.name] = 0

        return passage

    def _update_capacity(self, turn: Turn) -> None:
        """このターンの移動を、占有数と接続の通過数へ反映する

        Args:
            turn (Turn): このターンに起きた移動の一覧
        """
        # 接続の通過数はターンごとに数え直すので、全接続を 0 に戻す
        for connection_name in self._passage:
            self._passage[connection_name] = 0

        for move in turn.moves:
            # 占有数は、ゾーンでも接続でも「出たら -1、入ったら +1」で動かす
            self._capacity[move.src] -= 1
            self._capacity[move.dest] += 1

            # 通過数は占有数とは別の辞書で数える。
            # 接続からの着地は、前のターンに接続上で数え済みなので数えない
            if move.src in self._passage:
                continue
            self._passage[self._find_connection_name(move)] += 1

    def _print_capacity(self, turn: Turn) -> None:
        """--capacity-info オプション時に、容量の使用状況を 1 行ずつ書く

        ゾーンは「占有数 / max_drones」、接続は「このターンの通過数 /
        max_link_capacity」の形で出す。容量が無制限の start_hub と end_hub は、
        上限を "-" と書く。

        Args:
            turn (Turn): このターンに起きた移動の一覧
        """
        # --capacity-info オプション時に出力する各容量を保持する辞書型の更新
        self._update_capacity(turn)

        # ゾーンの使用状況の出力
        for zone in self._map_data.zones:
            if zone.role in (ZoneRole.START, ZoneRole.END):
                limit: str = "-"
            else:
                limit = str(zone.max_drones)
            print(f"{f'Zone {zone.name}':40}"
                  f": {self._capacity[zone.name]}/{limit} drones")

        # 接続の使用状況の出力
        for connection in self._map_data.connections:
            print(f"{f'Connection {connection.name}':40}"
                  f": {self._passage[connection.name]}/"
                  f"{connection.max_link_capacity} capacity used")

    def print_log(self) -> None:
        """全ターンの移動を、1 ターン 1 行の規定形式で標準出力へ書く

        1 行に、そのターンに起きた移動を「D<機ID>-<移動先>」の形で
        スペース区切りで並べる。移動しなかった機はその行から省く。
        """

        # 全ドローンの毎ターンの移動後の位置を出力
        for i, turn in enumerate(self._turns):
            print(f"{f'{LIGHT}T{i + 1}':>7}: {RESET}", end="")
            for move in turn.moves:
                print(f"{f'D{move.drone_id + 1}-{move.dest}':15}", end=" ")
            print()

            # --capacity-info オプション時の追加出力
            if self._capacity_info:
                self._print_capacity(turn)
                print()
