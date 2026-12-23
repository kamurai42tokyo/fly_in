#!/usr/bin/env python3
"""ドローン 1 機ずつに、最も早く end へ着ける経路を割り当てるモジュール。

このファイルが担う処理:
    - Router : 「どのターンに、どのゾーン・どの接続が何機に使われるか」の予約表を持ち、
               1 機ずつ最早到着の経路を探しては予約表へ書き込む。全機分の Route を返す。

ゾーンの容量 max_drones は「そのゾーンに同時にいられる機数」なので、
一度通ったら使えなくなる消耗品ではなく、ターンごとに空き直す席として扱う。
MapData そのものは書き換えず、予約表をこのクラスの中だけに持つ。
呼び出すのは Planner だけ。
"""

from d_types import (
    MapData, Route, Zone, ZoneRole, ZoneType, Connection, State, Slot
)
import heapq


class Router:
    """ 処理クラス: MapData を受け取り、ドローン 1 機ごとの経路を決める """

    def __init__(self, map_data: MapData) -> None:
        """MapData を受け取り、空の予約表と隣接情報を用意する

        Args:
            map_data (MapData): マップファイルの全行の情報を見渡せるクラス
        """
        # マップデータ
        self._map_data: MapData = map_data

        # start_hub と end_hub の名前
        self._start_name: str = self._find_role_name(ZoneRole.START)
        self._end_name: str = self._find_role_name(ZoneRole.END)

        # 隣接情報 （ゾーン名: そのゾーンと繋がっているゾーン名のリスト）
        self._adjacency: dict[str, list[str]] = self._build_adjacency()

        # そのゾーンから end までの最短コスト
        # （探索の優先順位と、ターン上限の計算に使う）
        self._cost_to_end: dict[str, int] = self._build_cost_to_end()

        # 1 機分の探索で見るターンの上限 （探索が暴走したときの安全弁）
        #
        # k 機目は (k-1) 機目が end へ着くまで start で待てばよい。start は
        # 容量が無制限で、着いた機は席を押さえないので、待ちきればマップは空になる。
        # そこから最短経路を通れば c ターンで着くので、k 機目の到着は
        # 「(k-1) 機目の到着 + c」以下。積み上げると最後の 1 機でも
        # 「機数 × 最短コスト」を超えない
        self._max_turn: int = \
            map_data.nb_drones * self._cost_to_end[self._start_name]

        # ゾーンの予約表 （(ゾーン名, ターン): そのターンにそこにいる機数）
        self._zone_counts: dict[Slot, int] = {}

        # 接続の予約表 （(接続名, ターン): そのターンにそこを通る機数）
        self._link_counts: dict[Slot, int] = {}

    def _find_role_name(self, role: ZoneRole) -> str:
        """指定したロールを持つゾーンの名前を返す

        Args:
            role (ZoneRole): 探したいロール （START または END）

        Returns:
            str: そのロールを持つゾーンの名前
        """
        for zone in self._map_data.zones:
            if zone.role == role:
                return zone.name
        assert False

    def _build_adjacency(self) -> dict[str, list[str]]:
        """blocked を除いた隣接情報を作る

        Returns:
            dict[str, list[str]]: ゾーン名: そのゾーンと繋がっているゾーン名のリスト
        """
        adjacency: dict[str, list[str]] = {
            zone.name: [] for zone in self._map_data.zones
            if zone.zone_type != ZoneType.BLOCKED
        }
        for connection in self._map_data.connections:
            if connection.zone1 in adjacency and connection.zone2 in adjacency:
                adjacency[connection.zone1].append(connection.zone2)
                adjacency[connection.zone2].append(connection.zone1)
        return adjacency

    def _build_cost_to_end(self) -> dict[str, int]:
        """各ゾーンから end までの最短コストを求める

        容量も混み具合も見ない、地図の形だけから決まる値。
        同じターンに着ける行き先が複数あるとき、end に近い方を先に試すために使う。

        Returns:
            dict[str, int]: ゾーン名: そのゾーンから end までの最短コスト
        """
        heap: list[tuple[int, str]] = [(0, self._end_name)]
        cost_to_end: dict[str, int] = {}
        while heap:
            cost, zone_name = heapq.heappop(heap)
            if zone_name in cost_to_end:
                continue
            cost_to_end[zone_name] = cost
            for neighbor in self._adjacency[zone_name]:
                if neighbor in cost_to_end:
                    continue
                heapq.heappush(
                    heap, (cost + self._entry_cost(zone_name), neighbor))
        return cost_to_end

    def _zone_has_room(self, zone_name: str, turn: int) -> bool:
        """そのターンに、そのゾーンへあと 1 機入れるかを返す

        start_hub と end_hub は容量が無制限なので、常に入れる。

        Args:
            zone_name (str): 調べたいゾーンの名前
            turn (int): 調べたいターン

        Returns:
            bool: あと 1 機入れるなら True
        """
        if zone_name in (self._start_name, self._end_name):
            return True
        zone: Zone = self._map_data.find_zone(zone_name)
        used: int = self._zone_counts.get(
            Slot(location_name=zone_name, turn=turn), 0)
        return used < zone.max_drones

    def _link_has_room(self, connection: Connection, turn: int) -> bool:
        """そのターンに、その接続をあと 1 機通せるかを返す

        Args:
            connection (Connection): 調べたい接続
            turn (int): 調べたいターン

        Returns:
            bool: あと 1 機通せるなら True
        """
        used: int = self._link_counts.get(
            Slot(location_name=connection.name, turn=turn), 0)
        return used < connection.max_link_capacity

    def _can_move(self, src: str, dest: str, depart: int) -> bool:
        """depart ターン目に src から dest へ出発できるかを返す

        次が restricted のときは接続上に 1 ターン留まるので、接続を 2 ターン、
        到着先のゾーンも 2 ターン （飛行中の予約と着地）ぶん確かめる。

        Args:
            src (str): 出発するゾーンの名前
            dest (str): 到着するゾーンの名前
            depart (int): 移動が起きるターン

        Returns:
            bool: 移動できるなら True
        """
        connection: Connection = self._map_data.find_connection(src, dest)
        if self._map_data.find_zone(dest).zone_type == ZoneType.RESTRICTED:
            return self._link_has_room(connection, depart) \
                and self._zone_has_room(dest, depart + 1)
        return self._link_has_room(connection, depart) \
            and self._zone_has_room(dest, depart)

    def _find_earliest_path(self) -> list[State]:
        """ドローン1基が、いま空いている枠だけを使って、最も早く end へ着ける経路を 1 本探す

        状態は 「(ゾーン名, そのゾーンにいるターン)」。隣へ移る枝のほかに、
        その場で 1 ターン待つ枝も持つので、混んでいる場所は待って通れる。

        Returns:
            list[State]: start から end までの (ゾーン名, ターン) の並び。
                見つからなければ空リスト
        """
        # すべてのドローンはターン０時点でスタート地点にいる
        source: State = State(
            zone_name=self._start_name,
            turn=0
        )

        # (見込み到着ターン, 着くターン, ゾーン名)
        # 見込み到着ターン ＝ 着くターン ＋ そこから end までの最短コスト。
        # 最短コストは混雑を無視した値なので実際の残りターン数を超えることがなく、
        # これで並べても最も早く着く経路を取り逃がさない
        heap: list[tuple[int, int, str]] = [
            (self._cost_to_end[self._start_name], 0, self._start_name)]
        # ｛State(移動先, 何ターン目): State(移動元, 何ターン目)｝
        prev: dict[State, State] = {}
        settled: set[State] = set()
        goal: State | None = None

        # 「今のターン + endまでの最短コスト」が一番小さい経路を取り出す
        while heap:
            _, turn, zone_name = heapq.heappop(heap)

            # 今確認中のゾーンにおけるState（何ターン目にそこにいたか）
            cur: State = State(zone_name=zone_name, turn=turn)

            # 確認済みのStateの処理は飛ばす
            if cur in settled:
                continue

            # 確認済みのStateとして記録する
            settled.add(cur)

            # ゾーンがゴールのとき
            if zone_name == self._end_name:
                goal = cur
                break

            # 理論上の最大ターン数を超える
            if turn >= self._max_turn:
                continue

            # 【候補】その場で 1 ターン待つ
            if self._zone_has_room(zone_name, turn + 1):
                waiting: State = State(
                    zone_name=zone_name, turn=turn + 1)
                if waiting not in settled:
                    prev.setdefault(waiting, cur)
                    heapq.heappush(
                        heap,
                        (turn + 1 + self._cost_to_end[zone_name],
                         turn + 1, zone_name))

            # 【候補】隣のゾーンへ移る
            for next_name in self._adjacency[zone_name]:
                # end へ辿り着けないゾーンには入らない
                if next_name not in self._cost_to_end:
                    continue
                # 次ターンの予約枠が埋まっている接続・ゾーンには入らない
                if not self._can_move(zone_name, next_name, turn + 1):
                    continue

                # restricted は接続上に 1 ターン留まるので、着くのは 2 ターン後
                next_type: ZoneType = \
                    self._map_data.find_zone(next_name).zone_type
                if next_type == ZoneType.RESTRICTED:
                    arrival: int = turn + 2
                else:
                    arrival = turn + 1
                moving: State = State(
                    zone_name=next_name, turn=arrival)

                # そのゾーンへの移動情報が既に記録済みの場合は計上しない
                if moving in settled:
                    continue
                prev.setdefault(moving, cur)
                heapq.heappush(
                    heap,
                    (arrival + self._cost_to_end[next_name],
                     arrival, next_name))

        # ゴールまで辿り着かなかった場合
        if goal is None:
            return []

        # goal から source へ辿った道を逆順にして返す
        path: list[State] = [goal]
        while not path[-1] == source:
            path.append(prev[path[-1]])
        path.reverse()

        # それより若番のドローンで予約枠が埋まっているゾーンを避けたときの最短経路を返す
        return path

    def _add(self, counts: dict[Slot, int], name: str, turn: int) -> None:
        """予約表の 1 枠を 1 つ埋める

        Args:
            counts (dict[Slot, int]): 書き込む予約表
            name (str): 場所の名前 （ゾーン名、または接続名）
            turn (int): 埋めるターン
        """
        slot: Slot = Slot(location_name=name, turn=turn)
        counts[slot] = counts.get(slot, 0) + 1

    def _reserve(self, path: list[State]) -> None:
        """見つけた経路のぶんを予約表へ書き込む

        Args:
            path (list[State]): start から end までの (ゾーン名, ターン) の並び
        """
        # ゾーンの席を埋める （待っているターンも 1 要素ずつ並んでいる）
        for state in path:
            if state.zone_name in (self._start_name, self._end_name):
                continue
            self._add(self._zone_counts, state.zone_name, state.turn)

        # 接続を通る枠を埋める
        for i in range(len(path) - 1):
            src: str = path[i].zone_name
            dest: str = path[i + 1].zone_name
            arrival: int = path[i + 1].turn
            if src == dest:
                # 待っただけなので接続は使わない
                continue
            connection: Connection = \
                self._map_data.find_connection(src, dest)
            dest_type: ZoneType = self._map_data.find_zone(dest).zone_type
            if dest_type == ZoneType.RESTRICTED:
                # 出発ターンと着地ターンの 2 ターン、接続を占める
                self._add(self._link_counts, connection.name, arrival - 1)
            else:
                self._add(self._link_counts, connection.name, arrival)

    def _entry_cost(self, zone_name: str) -> int:
        """zone_name のゾーンに入るのにかかるターン数を返す

        Args:
            zone_name (str): ゾーン名

        Returns:
            int: そのゾーンに入るためのコスト （ゾーンタイプに依存）
        """
        zone: Zone = self._map_data.find_zone(zone_name)
        if zone.zone_type == ZoneType.RESTRICTED:
            return 2
        return 1

    def _build_route(self, path: list[State]) -> Route:
        """(ゾーン名, ターン) の並びを Route へ組み立てる

        待っているぶんの重複を取り除き、ゾーンと接続を交互に並べる。

        Args:
            path (list[State]): start から end までの (ゾーン名, ターン) の並び

        Returns:
            Route: この 1 機が通る経路
        """
        # 同じゾーンが続く （待っている） ところをまとめる
        zone_names: list[str] = []
        arrivals: list[int] = []
        for state in path:
            if not zone_names or not zone_names[-1] == state.zone_name:
                zone_names.append(state.zone_name)
                arrivals.append(state.turn)

        locations: list[str] = [zone_names[0]]
        turns: list[int] = [arrivals[0]]
        cost: int = 0
        for i in range(1, len(zone_names)):
            connection: Connection = self._map_data.find_connection(
                zone_names[i - 1], zone_names[i])
            locations.append(connection.name)
            locations.append(zone_names[i])
            # restricted は着地の 1 ターン前から接続上にいる
            if self._entry_cost(zone_names[i]) == 2:
                turns.append(arrivals[i] - 1)
            else:
                turns.append(arrivals[i])
            turns.append(arrivals[i])

            # start 以外のゾーンへ入るたびに、そのゾーンの分のコストがかかる
            cost += self._entry_cost(zone_names[i])

        # この経路はこの 1 機だけのものなので width は 1
        return Route(locations=locations, turns=turns, cost=cost, width=1)

    def route(self) -> list[Route]:
        """ドローン 1 機ずつに経路を割り当て、機番号の順に並べて返す

        Returns:
            list[Route]: 機番号 0 から順に並べた、1 機につき 1 本の経路

        Raises:
            AssertionError: 待つことを許しても end へ着けない
                （到達判定を通っていれば起こらない）
        """
        routes: list[Route] = []
        for _ in range(self._map_data.nb_drones):
            path: list[State] = self._find_earliest_path()
            assert path, "no path found within the turn limit"
            self._reserve(path)
            routes.append(self._build_route(path))
        return routes
