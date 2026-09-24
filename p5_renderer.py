#!/usr/bin/env python3
"""シミュレーション結果を標準出力に書き出すモジュール。

このファイルが担う処理:
    - Renderer : SimulationResult の各ターンの移動を 1 ターン 1 行の規定形式に変換して出力し、
                 総ターン数・1 ターンあたりの移動数・理論下界 lower_bound との差を表示し、MapData の座標と色で盤面を描く。

入力は SimulationResult と Plan と MapData、出力は標準出力。
データクラスの作成や更新はしない。
出力先が先に閉じられたときに BrokenPipeError を発生させる。
"""

from d_types import MapData, Plan, SimulationResult, Move, Drone
from colors import LIGHT, RESET

class Renderer:
    """処理クラス：
        SimulationResult を課題規定の書式のテキストにして標準出力へ書く。
    """

    def __init__(
            self,
            map_data: MapData,
            simulation_result: SimulationResult) -> None:
        """マップ情報とシミュレーション結果を受け取り、出力の材料として保持する

        Args:
            map_data (MapData): マップファイルの全行の情報を見渡せるクラス
            simulation_result (SimulationResult): 全ターンの移動の履歴
        """
        self._map_data: MapData = map_data
        self._turns: SimulationResult = simulation_result.turns

    def print_log(self) -> None:
        """全ターンの移動を、1 ターン 1 行の規定形式で標準出力へ書く

        1 行に、そのターンに起きた移動を「D<機ID>-<移動先>」の形で
        スペース区切りで並べる。移動しなかった機はその行から省く。
        """
        # 全ドローンの毎ターンの移動後の位置を出力
        for i, turn in enumerate(self._turns):
            print(f"{LIGHT}T{i + 1}: {RESET}", end="")
            for move in turn.moves:
                print(f"{f'D{move.drone_id}-{move.dest}':15}", end=" ")
            print()
