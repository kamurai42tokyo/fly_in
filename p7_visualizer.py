#!/usr/bin/env python3
"""シミュレーション結果を pygame のウィンドウに描くモジュール。

このファイルが担う処理:
    - Visualizer : ウィンドウを開いてイベント（Esc キー・×ボタン）を受け、毎コマ
                   「接続の線 → ゾーン画像 → ドローン → 指標」の順に描く。
                   配置の計算は Layouter に、ゾーン画像の作成は ZonePainter に任せる。
                   SimulationResult の各ターンの移動 (Move) を 1 ターンずつ再生してドローンを動かし、
                   総ターン数と二次指標（ターンあたり移動機数・機あたり平均ターン・総経路コスト）を画面内に表示する。

入力は SimulationResult と Plan と MapData、出力は pygame のウィンドウ。
データクラスの作成や更新はしない（Layout は Layouter が作る）。
GUI を開けないときは VisualizerError を発生させる。
標準出力への規定形式の出力は Renderer が担うので、ここでは扱わない。
"""

from d_types import MapData, Plan, SimulationResult, Turn, Layout
from p8_layouter import Layouter
from p9_zone_painter import ZonePainter
from p10_drone_painter import DronePainter
from p11_text_painter import TextPainter
from errors import VisualizerError
import pygame
import math


class Visualizer:
    """処理クラス：
        ウィンドウとイベントを受け持ち、毎コマ盤面とドローンと指標を描く。
    """

    def __init__(self, map_data: MapData,
                 plan: Plan, simulation_result: SimulationResult) -> None:
        """描く材料を受け取り、再生の状態を初期配置に用意する

        画像を作る係（ZonePainter など）はフォントの読み込みに
        pygame.init() が要るため、ここでは作らず run() で作る。

        Args:
            map_data (MapData): マップファイルの全行の情報を見渡せるクラス
            plan (Plan): 機 ID とその機が通る経路の割り当て
            simulation_result (SimulationResult): 全ターンの移動の履歴
        """
        self._map_data: MapData = map_data
        self._plan: Plan = plan
        self._simulation_result: SimulationResult = simulation_result

        # ウィンドウ上の配置（run() でウィンドウを開いた後に Layouter が決める）
        self._layout: Layout

        # ゾーン画像を作る係（フォントを使うため run() の pygame.init() の後に作る）
        self._painter: ZonePainter

        # 文字の画像を作る係（フォントを使うため run() の pygame.init() の後に作る）
        # DronePainter の番号と、_draw_metrics の指標の両方で使う
        self._text_painter: TextPainter

        # ドローン画像を作る係（フォントを使うため run() の pygame.init() の後に作る）
        self._drone_painter: DronePainter

        # 機 ID → 今いる場所の名前（ゾーン名、または接続名 "zone1-zone2"）
        # 初期値は各機の経路の先頭（start ゾーン）。ターンを進めるときに Move.dest で更新する
        self._drone_locations: dict[int, str] = self._initial_locations()

        # 機 ID → 1 つ前の場所の名前（アニメーションの出発点。初期値は現在地と同じ）
        self._prev_locations: dict[int, str] = dict(self._drone_locations)

        # 何ターン目まで再生し終えたか（0 = まだ 1 ターンも進めていない）
        self._turn_index: int = 0

        # ドローンが 1 つ前の場所から今の場所へ動き始めた時刻（ミリ秒。run() 内で更新）
        self._move_started_ms: int = 0

        # 自動再生の速さの段階（1 ターン分の移動にかける時間。ミリ秒。小さいほど速い）
        self._speed_levels: tuple[int, ...] = (600, 300, 150, 100, 75, 50)

        # 今の速さが self._speed_levels の何番目か（初期値は 150 ミリ秒 = 等倍）
        self._speed_index: int = 2

        # ドローンが 1 つ前の場所から今の場所へ動き終えるまでの時間（ミリ秒）
        self._move_duration_ms: int = self._speed_levels[self._speed_index]

        # Space を押して自動再生中かどうか（最後のターンまで進むと False に戻る）
        self._auto_play: bool = False

    def run(self) -> None:
        """ウィンドウを開き、閉じられるまで盤面を描き続ける

        Raises:
            VisualizerError: ディスプレイが無いなどで、ウィンドウを開けない
                （pygame.display.set_mode の pygame.error を投げ直す）
        """
        # pygameを利用する準備
        pygame.init()

        # キーを長押ししたとき、押してから 400 ミリ秒後に KEYDOWN イベントを
        # 150 ミリ秒ごとに繰り返し発生させる（「←」「→」の長押しで連続してターンが進む）
        pygame.key.set_repeat(400, 150)

        # ディスプレイと同じ大きさの枠なしウィンドウを開き、描写可能なオブジェクトの生成
        try:
            width, height = pygame.display.get_desktop_sizes()[0]
            screen: pygame.Surface = \
                pygame.display.set_mode((width, height), pygame.NOFRAME)
        except pygame.error as e:
            raise VisualizerError(f"cannnot open window: {e}")

        # 実際に開いた画面の大きさから、ウィンドウ上の配置を 1 回だけ決める
        width, height = screen.get_size()
        self._layout = Layouter(self._map_data, width, height).layout()

        # ゾーン画像を作る係を用意する
        self._painter = ZonePainter()

        # 文字の画像を作る係を用意する
        self._text_painter = TextPainter()

        # ドローン画像を作る係を用意する（番号の文字は TextPainter に任せる）
        self._drone_painter = DronePainter(self._text_painter)

        # ウィンドウ上部の帯に表示するテキストを設定する
        pygame.display.set_caption("Fly-in")

        # 時間を計測するオブジェクトの生成
        clock: pygame.time.Clock = pygame.time.Clock()

        # ループを続けるかどうかのフラグを、初期状態で「続ける」に設定する
        running: bool = True

        # ウィンドウが開いている間は常にイベントの発生を待ち受ける
        while running:
            # 前回のループ内で起きたイベントを受け取り、１イベントずつ処理する
            for event in pygame.event.get():
                # 「×ボタン」または「Escキー」が押された場合にループを終了する
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    # 「Esc」でウィンドウを閉じる
                    if event.key == pygame.K_ESCAPE:
                        running = False
                    # 「→」で次のターンへ進む
                    elif event.key == pygame.K_RIGHT:
                        self._auto_play = False     # 手動操作なので自動再生をやめる
                        self._advance_turn()
                    # 「←」で前のターンへ戻る
                    elif event.key == pygame.K_LEFT:
                        self._auto_play = False     # 手動操作なので自動再生をやめる
                        self._rewind_turn()
                    # 「Enter」で最初のターンに戻る
                    elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                        self._reset_turns()
                    # 「Space」で自動再生を始める／止める
                    elif event.key == pygame.K_SPACE:
                        self._auto_play = not self._auto_play
                    # 「↑」で 1 段階速く、「↓」で 1 段階遅くする
                    elif event.key == pygame.K_UP:
                        self._change_speed(1)
                    elif event.key == pygame.K_DOWN:
                        self._change_speed(-1)

            # 自動再生中は、1 ターン分の移動が終わるたびに次のターンへ進める
            if self._auto_play:
                if self._turn_index >= self._simulation_result.total_turns:
                    # 最後のターンまで進んだので自動再生をやめる
                    self._auto_play = False
                elif self._move_progress() >= 1.0:
                    self._advance_turn()

            # ウィンドウ全体を灰色で塗りつぶす（赤=30, 緑=30, 青=30）
            screen.fill((30, 30, 30))

            # ウィンドウにマップ情報を描写する
            self._draw_map(screen)

            # マップの上に、全ドローンを現在地に描写する
            self._draw_drones(screen)

            # 画面の左上に指標を描写する
            self._draw_metrics(screen)

            # 画面の右上に操作方法を描写する
            self._draw_usage(screen)

            # 描写内容をウィンドウに映す
            pygame.display.flip()

            # CPUを使い切らないための策（1秒間に発生するループに上限を付ける）
            clock.tick(60)

        # pygame.init() で準備した部品を全部片付ける
        pygame.quit()

    def _initial_locations(self) -> dict[int, str]:
        """全機の最初の場所（それぞれの経路の先頭 = start ゾーン）を返す

        Returns:
            dict[int, str]: 機 ID → 最初の場所の名前
        """
        return {
            drone_id: route.locations[0]
            for drone_id, route in self._plan.assignment.items()
        }

    def _reset_turns(self) -> None:
        """全ドローンを最初のターン（全機が start にいる状態）まで一気に戻す

        自動再生中でも止める。出発点も同じ場所にそろえるので、動いて見えることなく
        その場で初期配置に切り替わる。
        """
        # 手動操作なので自動再生をやめる
        self._auto_play = False

        # 全機の現在地と、アニメーションの出発点を、どちらも最初の場所に戻す
        self._drone_locations = self._initial_locations()
        self._prev_locations = dict(self._drone_locations)

        # 再生し終えたターン数を 0 に戻す
        self._turn_index = 0

    def _change_speed(self, step: int) -> None:
        """ドローンが進む速さを 1 段階変える

        Args:
            step (int): +1 で 1 段階速く、-1 で 1 段階遅くする。
                一番速い段階と一番遅い段階を超えるときは、その段階のままにする
        """
        # 段階の番号を 0 〜 （段階の数 - 1） の範囲に収める
        self._speed_index = \
            min(max(self._speed_index + step, 0), len(self._speed_levels) - 1)

        # 決まった段階の時間を、1 ターン分の移動にかける時間として使う
        self._move_duration_ms = self._speed_levels[self._speed_index]

    def _advance_turn(self) -> None:
        """次の 1 ターン分の移動 (Move) を全ドローンの現在地に反映する

        再生し終えたターン番号 self._turn_index が総ターン数に達していれば何もしない
        （全機が end に着いた状態のまま表示し続ける）。
        """
        # 全ターンを再生し終えていれば、もう進めない
        if self._turn_index >= self._simulation_result.total_turns:
            return

        # 今の場所をアニメーションの出発点として控え、動き始めの時刻を記録する
        self._start_move()

        # このターンに起きた移動を 1 つずつ取り出し、移動先を現在地にする
        turn: Turn = self._simulation_result.turns[self._turn_index]
        for move in turn.moves:
            self._drone_locations[move.drone_id] = move.dest

        # 再生し終えたターン数を 1 つ増やす
        self._turn_index += 1

    def _rewind_turn(self) -> None:
        """直前に再生した 1 ターン分の移動 (Move) を取り消し、全ドローンを移動元へ戻す

        再生し終えたターン番号 self._turn_index が 0 なら何もしない（初期配置のまま）。
        """
        # まだ 1 ターンも進めていなければ、もう戻れない
        if self._turn_index <= 0:
            return

        # 今の場所をアニメーションの出発点として控え、動き始めの時刻を記録する
        self._start_move()

        # 直前に再生したターンの移動を 1 つずつ取り出し、移動元を現在地に戻す
        self._turn_index -= 1
        turn: Turn = self._simulation_result.turns[self._turn_index]
        for move in turn.moves:
            self._drone_locations[move.drone_id] = move.src

    def _start_move(self) -> None:
        """ 今の場所を出発点として控え、アニメーションの開始時刻を今にする """
        self._prev_locations = dict(self._drone_locations)
        self._move_started_ms = pygame.time.get_ticks()

    def _draw_map(self, screen: pygame.Surface) -> None:
        """マップ全体の描写。接続を線で、ゾーンを ZonePainter の画像で描く

        Args:
            screen (pygame.Surface): 描画先となるウィンドウの画用紙
        """
        # 線の描画
        self._draw_connections(screen)

        # ゾーンの描画
        self._draw_zones(screen)

    def _draw_connections(self, screen: pygame.Surface) -> None:
        """ ウィンドウ上に線を描画 """
        for connection in self._map_data.connections:
            pos1: tuple[float, float] = \
                self._layout.positions[connection.zone1]
            pos2: tuple[float, float] = \
                self._layout.positions[connection.zone2]
            # 線を引く(赤, 緑, 青 = 200, 200, 200)
            pygame.draw.line(screen, (200, 200, 200), pos1, pos2, 2)

            # 容量が 2 以上の接続だけ、線の中点に容量を書く（1 は省略して画面をすっきりさせる）
            if connection.max_link_capacity >= 2:
                text: pygame.Surface = self._text_painter.paint(
                    str(connection.max_link_capacity), 18,
                    pygame.Color(255, 220, 120))
                mid: tuple[float, float] = \
                    ((pos1[0] + pos2[0]) / 2, (pos1[1] + pos2[1]) / 2)
                screen.blit(text, text.get_rect(center=mid))

    def _draw_zones(self, screen: pygame.Surface) -> None:
        """ ウィンドウ上にゾーンを描画。PRIORITY の光を先に全部貼ってから、ゾーン画像を貼る """
        # 光の画像を加算合成（背景の色に光の色を足す）で貼る。
        # ゾーン画像より先に全部貼るので、隣のゾーンの図形を明るくしてしまわない
        for zone in self._map_data.zones:
            halo: pygame.Surface | None = \
                self._painter.paint_halo(zone, self._layout.radius)
            if halo is not None:
                screen.blit(halo, halo.get_rect(
                    center=self._layout.positions[zone.name]),
                    special_flags=pygame.BLEND_RGB_ADD)

        for zone in self._map_data.zones:
            # ゾーン画像を取得する（未作成なら ZonePainter が作る）
            image: pygame.Surface = \
                self._painter.paint(zone, self._layout.radius)

            # ゾーン画像の中心がゾーンの位置に来るように画像を貼り付ける
            screen.blit(image, image.get_rect(
                center=self._layout.positions[zone.name]))

    def _draw_drones(self, screen: pygame.Surface) -> None:
        """全ドローンを現在地に描く

        Args:
            screen (pygame.Surface): 描画先となるウィンドウの画用紙
        """
        # ドローンの半径（機数が少なければゾーンの 1/2、多ければ 1/3 にして重なりにくくする）
        if self._map_data.nb_drones <= 4:
            drone_radius: int = max(self._layout.radius // 2, 1)
        else:
            drone_radius = max(self._layout.radius // 3, 1)

        # 動き始めてからの経過割合（0.0 = 出発点、1.0 = 現在地に到着）
        progress: float = self._move_progress()

        # 出発点側と現在地側それぞれで「場所名 → そこにいる機 ID の一覧」を作る
        prev_groups: dict[str, list[int]] = \
            self._group_by_location(self._prev_locations)
        cur_groups: dict[str, list[int]] = \
            self._group_by_location(self._drone_locations)

        for drone_id, location in self._drone_locations.items():
            # ドローン画像を取得する（未作成なら DronePainter が作る）
            image: pygame.Surface = \
                self._drone_painter.paint(drone_id, drone_radius)

            # 出発点と現在地それぞれで「同じ場所の何機中の何番目か」を踏まえた座標を求め、
            # 経過割合の分だけ進んだ点に貼り付ける
            prev_location: str = self._prev_locations[drone_id]
            x1, y1 = self._drone_position(
                prev_location, prev_groups[prev_location], drone_id,
                drone_radius)
            x2, y2 = self._drone_position(
                location, cur_groups[location], drone_id, drone_radius)
            position: tuple[float, float] = \
                (x1 + (x2 - x1) * progress, y1 + (y2 - y1) * progress)
            screen.blit(image, image.get_rect(center=position))

    def _group_by_location(
            self, locations: dict[int, str]) -> dict[str, list[int]]:
        """場所名ごとに、そこにいる機 ID を昇順に並べた一覧を返す

        Args:
            locations (dict[int, str]): 機 ID → 場所の名前

        Returns:
            dict[str, list[int]]: 場所の名前 → その場所にいる機 ID の一覧（昇順）
        """
        groups: dict[str, list[int]] = {}
        for drone_id in sorted(locations):
            groups.setdefault(locations[drone_id], []).append(drone_id)
        return groups

    def _drone_position(
        self, location: str, members: list[int],
        drone_id: int, drone_radius: int
    ) -> tuple[float, float]:
        """同じ場所にいる機同士が重ならないよう、場所の中心を基準に格子状に並べた座標を返す

        Args:
            location (str): 場所の名前（ゾーン名、または接続名）
            members (list[int]): その場所にいる機 ID の一覧（昇順）
            drone_id (int): 座標を求める機 ID（members に含まれる）
            drone_radius (int): ドローンの半径（格子の間隔を決めるのに使う）

        Returns:
            tuple[float, float]: 1 機だけなら場所の中心。複数なら、機数の平方根を
                切り上げた列数の格子に ID 昇順で左上から並べ、格子全体の中心が
                場所の中心と一致するようにした点（最後の行は行だけで中央寄せ）
        """
        center_x, center_y = self._location_to_position(location)
        count: int = len(members)
        if count == 1:
            return (center_x, center_y)

        # 列数は機数の平方根の切り上げ（4 機 → 2 列、5〜9 機 → 3 列）、行数はそれで割った切り上げ
        cols: int = math.ceil(math.sqrt(count))
        rows: int = math.ceil(count / cols)

        # 隣の機との中心間の距離（直径 + すき間 2px）
        step: float = 2 * drone_radius + 2

        # 自分が何行目・何列目か（0 始まり、左上から ID 昇順）
        rank: int = members.index(drone_id)
        row: int = rank // cols
        col: int = rank % cols

        # この行に何機いるか（最後の行だけ少ないことがある）
        cols_in_row: int = min(cols, count - row * cols)

        # 行・列それぞれの中央が場所の中心に来るように、中心からのずれを求める
        x: float = center_x + (col - (cols_in_row - 1) / 2) * step
        y: float = center_y + (row - (rows - 1) / 2) * step
        return (x, y)

    def _move_progress(self) -> float:
        """ドローンの移動アニメーションの経過割合を 0.0〜1.0 で返す

        Returns:
            float: 0.0 なら出発点、1.0 なら現在地。
                動き出しと止まり際をゆるやかにする（smoothstep）
        """
        elapsed_ms: int = pygame.time.get_ticks() - self._move_started_ms
        t: float = min(elapsed_ms / self._move_duration_ms, 1.0)
        return t * t * (3 - 2 * t)

    def _location_to_position(self, location: str) -> tuple[float, float]:
        """場所の名前（ゾーン名、または接続名）をウィンドウ上の座標に変える

        Args:
            location (str): ゾーン名、または接続名 "zone1-zone2"

        Returns:
            tuple[float, float]: ゾーンならそのゾーンの位置、
                接続なら両端ゾーンの位置の中点
        """
        # ゾーン名なら Layout の位置をそのまま使う
        if location in self._layout.positions:
            return self._layout.positions[location]

        # 接続名なら "zone1-zone2" を両端のゾーン名に分け、2 点の中点に描く
        zone1, zone2 = location.split("-", 1)
        x1, y1 = self._layout.positions[zone1]
        x2, y2 = self._layout.positions[zone2]
        return ((x1 + x2) / 2, (y1 + y2) / 2)

    def _turns_per_drone(self) -> float:
        """機あたりの平均ターン数（各機が end へ着いたターンの平均）を返す

        ドローンが最後に動いたターンが、その機の到着ターンになる。

        Returns:
            float: 全機の到着ターンの平均。1 機も動いていなければ 0.0
        """
        # 機 ID → その機が最後に動いたターン（1 始まり）
        arrival_turns: dict[int, int] = {}
        for turn_no, turn in enumerate(self._simulation_result.turns, start=1):
            for move in turn.moves:
                arrival_turns[move.drone_id] = turn_no
        if not arrival_turns:
            return 0.0
        return sum(arrival_turns.values()) / len(arrival_turns)

    def _total_cost(self) -> int:
        """総経路コスト（全機ぶんの経路コストの合計）を返す

        Returns:
            int: 各機が通る経路の cost をすべて足したもの
        """
        return sum(route.cost for route in self._plan.assignment.values())

    def _draw_metrics(self, screen: pygame.Surface) -> None:
        """総ターン数と、要件08の二次指標を文字で描く

        画面の左上に 1 行ずつ貼る。描く値は「ターンあたり移動機数」
        「機あたり平均ターン」「総経路コスト」の 3 つ。

        Args:
            screen (pygame.Surface): 描画先となるウィンドウの画用紙
        """
        total_turns: int = self._simulation_result.total_turns

        # 1 ターンあたりの移動数（全ターンの Move の個数の合計 ÷ 総ターン数）
        total_moves: int = sum(
            len(turn.moves) for turn in self._simulation_result.turns)
        moves_per_turn: float = \
            total_moves / total_turns if total_turns > 0 else 0.0

        # 表示する行と、その行の文字色
        white: pygame.Color = pygame.Color(255, 255, 255)
        lines: list[tuple[str, pygame.Color]] = [
            (f"Turn {self._turn_index} / {total_turns}", white),
            (f"Moves / turn {moves_per_turn:.2f}", white),
            (f"Turns / drone {self._turns_per_drone():.2f}", white),
            (f"Total cost {self._total_cost()}", white),
            (f"Speed x{self._speed_scale():.2f}"
             f"  ({self._speed_index + 1}"
             f" / {len(self._speed_levels)})", white),
        ]

        # 左上の余白から、行の高さ + 4px ずつ下へ貼っていく
        x: int = 20
        y: int = 20
        for text, color in lines:
            image: pygame.Surface = self._text_painter.paint(text, 28, color)
            screen.blit(image, (x, y))
            y += image.get_height() + 4

    def _draw_usage(self, screen: pygame.Surface) -> None:
        """画面の右上にキー操作の一覧を描く

        Args:
            screen (pygame.Surface): 描画先となるウィンドウの画用紙
        """
        # 操作の一覧（キーを表す文字列と、その説明）。
        # "<right>" のような向きの名前は、矢印の記号が既定のフォントに無いため図形で描く
        usages: list[tuple[str, str]] = [
            ("<right>", "next turn"),
            ("<left>", "previous turn"),
            ("Enter", "back to start"),
            ("Space", "play / pause"),
            ("<up>", "faster"),
            ("<down>", "slower"),
            ("Esc", "quit"),
        ]

        # 文字の色（見出しは白、操作は少し暗い灰色）
        head_color: pygame.Color = pygame.Color(255, 255, 255)
        body_color: pygame.Color = pygame.Color(180, 180, 180)

        # 1 行の高さ（矢印の図形も、この高さの正方形に収める）
        line_height: int = \
            self._text_painter.paint("M", 22, body_color).get_height()

        # キーを表す画像と説明の画像を先に全部作る
        key_images: list[pygame.Surface] = [
            self._key_image(key, body_color, line_height) for key, _ in usages
        ]
        text_images: list[pygame.Surface] = [
            self._text_painter.paint(f" : {description}", 22, body_color)
            for _, description in usages
        ]

        # キーの桁と説明の桁の幅を、それぞれ一番広いものにそろえる。
        # こうすると全ての行が同じ幅になり、右端をそろえたときに ":" が縦一列に並ぶ
        key_width: int = max(image.get_width() for image in key_images)
        text_width: int = max(image.get_width() for image in text_images)

        # 右上の余白から、行の高さ + 4px ずつ下へ、右端をそろえて貼っていく
        right: int = self._layout.width - 20
        y: int = 20

        # 見出しを描く
        head: pygame.Surface = \
            self._text_painter.paint("[Usage]", 22, head_color)
        screen.blit(head, head.get_rect(topright=(right, y)))
        y += head.get_height() + 4

        # キーの画像と説明を横に並べた 1 行を作り、右端をそろえて貼る
        for key_image, text in zip(key_images, text_images):
            row_height: int = max(key_image.get_height(), text.get_height())
            row: pygame.Surface = pygame.Surface(
                (key_width + text_width, row_height), pygame.SRCALPHA)

            # キーは桁の右端にそろえ、説明はその右へ続ける
            row.blit(key_image, key_image.get_rect(
                midright=(key_width, row_height // 2)))
            row.blit(text, text.get_rect(midleft=(key_width, row_height // 2)))

            screen.blit(row, row.get_rect(topright=(right, y)))
            y += row_height + 4

    def _key_image(self, key: str, color: pygame.Color,
                   side: int) -> pygame.Surface:
        """キーを表す画像を返す。矢印は図形で描き、それ以外は文字にする

        Args:
            key (str): キーの名前。"<right>" "<left>" "<up>" "<down>" は矢印を図形で描く
            color (pygame.Color): 描く色
            side (int): 矢印を収める正方形の一辺の長さ

        Returns:
            pygame.Surface: キーを表す画像
        """
        # 矢印の向き（x 方向, y 方向）。ここに無い名前は、そのまま文字にする
        directions: dict[str, tuple[int, int]] = {
            "<right>": (1, 0), "<left>": (-1, 0),
            "<up>": (0, -1), "<down>": (0, 1),
        }
        if key not in directions:
            return self._text_painter.paint(key, 22, color)

        # 透明の正方形を用意し、その中心を通るように矢印を描く
        image: pygame.Surface = pygame.Surface((side, side), pygame.SRCALPHA)
        dx, dy = directions[key]
        center: float = side / 2

        # 中心から矢印の先までの長さと、先端の三角の大きさ
        half: float = side * 0.45
        head: float = side * 0.28

        # 軸の線（矢印の向きに、中心を通って伸ばす）
        tail: tuple[float, float] = (center - dx * half, center - dy * half)
        tip: tuple[float, float] = (center + dx * half, center + dy * half)
        pygame.draw.line(image, color, tail, tip, 2)

        # 先端の三角（軸と直角の向きへ広げた 2 点と、先端とを結ぶ）
        base: tuple[float, float] = (tip[0] - dx * head, tip[1] - dy * head)
        pygame.draw.polygon(image, color, [
            tip,
            (base[0] - dy * head, base[1] + dx * head),
            (base[0] + dy * head, base[1] - dx * head),
        ])
        return image

    def _speed_scale(self) -> float:
        """今の速さが、初期の速さ（self._speed_levels の 3 段階目）の何倍かを返す

        Returns:
            float: 初期の速さを 1.0 としたときの倍率（大きいほど速い）
        """
        return self._speed_levels[2] / self._move_duration_ms
