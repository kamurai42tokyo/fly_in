#!/usr/bin/env python3
"""Plan に従ってドローンを 1 ターンずつ動かすモジュール。

このファイルが担う処理:
    - Simulator : Plan の割り当てから全機分の Drone と占有表 Occupancy を作り、
                  全機が end に着くまで 1 ターンずつ進めて、各ターンの移動 (Move) を記録する。

入力は MapData と Plan、出力は SimulationResult。
Drone と Occupancy は、このクラスの中だけで更新する計算途中の状態で、外へは返さない。
経路を決める処理は Planner が担うので、ここでは扱わない。
"""

from d_types import (
    MapData,
    Move, Turn, SimulationResult,
    Zone, ZoneType,
    Connection,
    Plan,
    Drone,
    Occupancy,
    Reservation,
    LinkPassage
)
from errors import DeadlockError


class Simulator:
    """処理クラス：
        ターン進行・容量判定・デッドロック検出を行う。
    """

    def __init__(self, map_data: MapData, plan: Plan) -> None:
        """MapData と Plan を受け取り、全ドローンの占有表を初期状態で用意する

        Args:
            map_data (MapData): マップファイルの全行の情報を見渡せるクラス
            plan (Plan): どのドローンがどの経路を通るかを書いた運行計画表
        """
        # マップデータ
        self._map_data: MapData = map_data

        # どのドローンがどの経路を通るかを書いた、変更不可の運行計画表
        self._plan: Plan = plan

        # 全ドローンのリスト
        self._drones: list[Drone] = self._build_drones()

        # 「今どこに、ドローンが何機いるか」 を数える占有表
        self._occupancy: Occupancy = self._build_occupancy()

        # 「次のターンに到着予定のドローン」を数える予約表（RESTRICTEDゾーンのみ値が付く）
        self._reservation: Reservation = self._build_reservation()

        # １ターンの間に各接続を通過するドローンの数を数える表
        self._link_passage: LinkPassage = self._build_link_passage()

        # いま処理しているターン （1 始まり）
        self._turn: int = 0

    def _build_drones(self) -> list[Drone]:
        """Plan の assignment (機ID -> 経路) から、全ドローンの初期状態を作る

        各ドローンは、自分の経路の先頭ゾーン (zones[0]) に
        route_index=0 で配置される。

        Returns:
            list[Drone]: 開始ゾーンに並んだ全ドローンの一覧
        """
        drones: list[Drone] = []
        for drone_id, route in self._plan.assignment.items():
            drone: Drone = Drone(
                drone_id=drone_id,
                route=route
            )
            drones.append(drone)
        return drones

    def _build_occupancy(self) -> Occupancy:
        """全ゾーン・全接続を key に持つ占有表を、全機の初期位置で埋めて作る

        Returns:
            Occupancy: 「今どこに、ドローンが何機いるか」 を数える占有表
        """
        counts: dict[str, int] = {}
        for zone in self._map_data.zones:                   # ゾーンの key を初期化
            counts[zone.name] = 0
        for connection in self._map_data.connections:       # 接続の key を初期化
            counts[connection.name] = 0

        occupancy: Occupancy = Occupancy(counts=counts)
        for drone in self._drones:                          # 全ドローンの初期位置を記録
            occupancy.add(drone.cur_location)
        return occupancy

    def _build_reservation(self) -> Reservation:
        """全ゾーンの予約数を 0 で初期化した予約表を作って返す

        Returns:
            Reservation: 「次のターンに到着予定のドローンが何機いるか」を
                ゾーンごとに数える予約表
        """
        counts: dict[str, int] = {}
        for zone in self._map_data.zones:                   # ゾーンの key を初期化
            counts[zone.name] = 0
        return Reservation(counts=counts)

    def _build_link_passage(self) -> LinkPassage:
        """全接続の通過数を 0 で初期化した通過表を作って返す

        Returns:
            LinkPassage: 「このターンに何機が通ったか」を接続ごとに数える表
        """
        counts: dict[str, int] = {}
        for connection in self._map_data.connections:       # 接続の key を初期化
            counts[connection.name] = 0
        return LinkPassage(counts=counts)

    def _move_from_connection(self, drone: Drone) -> None:
        """接続上にいるドローンを、経路上の次のゾーンへ進める （route_index +1）

        接続上で待機できるのは 1 ターンのみなので、容量の判定をせず必ず移動させる。

        Args:
            drone (Drone): 接続上にいる、未到着のドローン
        """
        src: str = drone.cur_location                       # 移動前の位置（接続上）
        drone.route_index += 1                              # 移動
        dest: str = drone.cur_location                      # 移動後の位置（ゾーン上）
        self._occupancy.remove(src)                         # 移動前における占有枠を解放
        self._reservation.release(dest)                     # 移動後における予約枠を１つ解放
        if not drone.is_arrived:                            # end に到着していなければ、
            self._occupancy.add(dest)                       # 移動後における占有枠を１つ埋める

    def _count_leaving_next_turn(self, zone_name: str) -> int:
        """zone_name にいる機のうち、計画上次のターンに出ていく機数を返す

        Args:
            zone_name (str): 調べたいゾーンの名前

        Returns:
            int: 次のターンに zone_name から出ていく機数
        """
        count: int = 0
        for other in self._drones:
            if other.is_arrived or not other.on_zone \
                    or not other.cur_location == zone_name:
                continue
            if other.route.turns[other.route_index + 1] == self._turn + 1:
                count += 1
        return count

    def _move_from_zone(self, drone: Drone) -> None:
        """ゾーン上にいるドローンを、容量に空きがあれば経路上の次の場所へ進める

        次のゾーンの「占有数」+「予約済数」が、そのゾーンの最大ドローン数未満のときのみ移動する。
        - 次のゾーンが RESTRICTED のとき、「ゾーン→接続」の移動 （route_index +1） を行う
        - 次のゾーンが NORMAL/PRIORITY のとき、「ゾーン→ゾーン」の移動 （route_index +2） を行う

        Args:
            drone (Drone): ゾーン上にいる、未到着のドローン
        """
        # 移動前の位置（ゾーン上）
        src: str = drone.cur_location

        # 計画で決めた出発ターンより前なら、このターンは待つ
        if self._turn < drone.route.turns[drone.route_index + 1]:
            return

        occupancy: int = self._occupancy.count(drone.next_zone)
        reservation: int = self._reservation.count(drone.next_zone)
        next_zone: Zone = self._map_data.find_zone(drone.next_zone)
        connection: Connection = \
            self._map_data.find_connection(src, drone.next_zone)
        link_passage: int = self._link_passage.count(connection.name)

        # restricted へは着地が次のターンなので、次のターンに出ていく機は数えない
        if next_zone.zone_type == ZoneType.RESTRICTED:
            occupancy -= self._count_leaving_next_turn(drone.next_zone)

        # 次のゾーンに空きがなければ、このターンは動かない
        if occupancy + reservation >= next_zone.max_drones:
            return

        # 接続を通る機数が許容量を超えるなら、このターンは動かない
        if link_passage >= connection.max_link_capacity:
            return

        if next_zone.zone_type == ZoneType.RESTRICTED:
            # 次が RESTRICTED の場合、まず接続の上へ移る
            drone.route_index += 1

            # 移動後の位置（接続上）
            dest: str = drone.cur_location

            self._occupancy.remove(src)                 # 移動前の占有枠を解放
            self._occupancy.add(dest)                   # 移動後の占有枠を埋める
            self._link_passage.add(connection.name)     # 通過した機数を１つ足す
            self._reservation.reserve(drone.next_zone)  # 次ゾーンの席を予約する
        else:
            # 次が RESTRICTED 以外の場合、ゾーンからゾーンへ一気に移る
            drone.route_index += 2

            # 移動後の位置（ゾーン上）
            dest = drone.cur_location

            self._occupancy.remove(src)                 # 移動前の占有枠を解放
            self._link_passage.add(connection.name)     # 通過した機数を１つ足す
            if not drone.is_arrived:                    # end に着いていなければ
                self._occupancy.add(dest)               # 移動後の占有枠を埋める

    def _process_turn(self) -> Turn:
        """1ターン分だけ進め、そのターンに起きた移動をまとめて返す

        「未到着」のドローンをすべて経路上の 1つ先のゾーンへ進め、
        ドローンの cur_zone と route_index を更新する。
        ⚠️到着済みのドローンは動かさない。⚠️

        Returns:
            Turn: このターンに発生した Move をまとめたもの
        """
        moves: list[Move] = []                  # 作成した移動情報をまとめたリスト
        moved: list[Drone] = []                 # 移動処理済のドローンをまとめたリスト

        self._turn += 1

        # 各接続上におけるドローンの通過数を０に戻す
        self._link_passage.reset()

        # 接続上のドローンを着地させるループ
        for drone in self._drones:
            # ドローンの現在地がゾーン上の場合は処理をスキップ
            if drone.on_zone:
                continue

            src: str = drone.cur_location       # 移動前の現在地
            self._move_from_connection(drone)   # 移動処理
            dest: str = drone.cur_location      # 移動後の現在地

            # 移動が発生しなかった場合、Move インスタンスを作成せずにスキップ
            if src == dest:
                continue

            # １機の移動情報を作成
            move: Move = Move(
                drone_id=drone.drone_id,
                src=src,
                dest=dest
            )

            # 1機の移動情報を記録する
            moves.append(move)

            # 移動処理済みのドローンとして記録する
            moved.append(drone)

        # ゾーン上のドローンを移動させるループ
        sorted_drones: list[Drone] = sorted(
            self._drones,
            key=lambda drone: len(drone.route.locations) - drone.route_index)
        for drone in sorted_drones:
            # ドローンが end に到着済み、もしくは移動処理実施済みの場合処理をスキップ
            if drone.is_arrived or drone in moved:
                continue

            # 移動前の現在地
            src = drone.cur_location

            # ドローンの移動処理を行う（ゾーン上か接続上かで処理を分けている）
            self._move_from_zone(drone)

            # 移動後の現在地
            dest = drone.cur_location

            # 移動が発生しなかった場合、Move インスタンスを作成せずにスキップ
            if src == dest:
                continue

            # １機の移動情報を作成
            move = Move(
                drone_id=drone.drone_id,
                src=src,
                dest=dest
            )

            # 1機の移動情報を記録する
            moves.append(move)

        # 不変条件の確認: 「占有表の合計 == 未到着の機数」 が成り立たなければ、AssertionError
        assert self._occupancy.total == \
            sum(1 for drone in self._drones if not drone.is_arrived)
        # 不変条件の確認: 「予約表の合計 == 接続上の機数」 が成り立たなければ、AssertionError
        assert self._reservation.total == \
            sum(1 for drone in self._drones if not drone.on_zone)

        # １ターンに起きた全機の移動情報を返す
        return Turn(moves=moves)

    def simulate(self) -> SimulationResult:
        """全ドローンが終点ゾーンに着くまでターンを繰り返す

        1ターンごとに _process_turn を呼び、その結果を履歴に積む。

        Returns:
            SimulationResult: 開始から終了までの全ターンの移動履歴
        """
        turns: list[Turn] = []
        while not all(drone.is_arrived for drone in self._drones):
            this_turn: Turn = self._process_turn()
            if not this_turn.moves:
                raise DeadlockError(
                    f"no drone can move at turn {len(turns) + 1}")
            turns.append(this_turn)
        return SimulationResult(turns=turns)
