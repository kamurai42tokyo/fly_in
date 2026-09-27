#!/usr/bin/env python3
"""マップ座標をウィンドウ上の位置に変換するモジュール。

このファイルが担う処理:
    - Layouter : MapData の全ゾーンの座標をウィンドウの大きさに合わせて拡大・平行移動し、
                 隣り合うゾーン同士が重ならないゾーンの半径を決めて、Layout にまとめる。

入力は MapData とウィンドウの大きさ、出力は Layout。
描画はしない。pygame も使わない。
"""

from d_types import MapData, Layout
import math


class Layouter:
    """処理クラス：
        マップ座標をウィンドウ上の位置と半径に変換し、Layout にまとめる。
    """

    def __init__(self, map_data: MapData, width: int, height: int) -> None:
        """マップ情報とウィンドウの大きさを受け取り、配置計算の材料として保持する

        Args:
            map_data (MapData): マップファイルの全行の情報を見渡せるクラス
            width (int): ウィンドウの横幅
            height (int): ウィンドウの縦幅
        """
        self._map_data: MapData = map_data

        # ウィンドウの横幅
        self._width: int = width

        # ウィンドウの縦幅
        self._height: int = height

        # ウィンドウの縁とマップの間の余白
        self._margin: int = 50

    def layout(self) -> Layout:
        """ウィンドウ上の配置（各ゾーンの位置と半径）を計算して返す

        Returns:
            Layout: ウィンドウ上の配置
        """
        # 倍率の調整
        scale: float = self._calc_scale()

        # 各ゾーンのウィンドウ上の位置を計算
        positions: dict[str, tuple[float, float]] = \
            self._calc_zone_positions(scale)

        # ゾーンの半径を確定
        radius: int = self._calc_zone_radius(positions)

        return Layout(width=self._width, height=self._height,
                      positions=positions, radius=radius)

    def _map_size(self) -> tuple[int, int]:
        """ マップ座標での、全ゾーンを囲む範囲の幅と高さを返す（一列なら 0 になる） """
        min_x: int = min(zone.x for zone in self._map_data.zones)
        max_x: int = max(zone.x for zone in self._map_data.zones)
        min_y: int = min(zone.y for zone in self._map_data.zones)
        max_y: int = max(zone.y for zone in self._map_data.zones)
        return (max_x - min_x, max_y - min_y)

    def _draw_size(self) -> tuple[int, int]:
        """ 余白を除いた、描画に使えるウィンドウの幅と高さを返す """
        draw_w: int = self._width - 2 * self._margin
        draw_h: int = self._height - 2 * self._margin
        return (draw_w, draw_h)

    def _calc_scale(self) -> float:
        """ 描画するマップの倍率を調整して返す """
        map_w, map_h = self._map_size()
        draw_w, draw_h = self._draw_size()

        # 横と縦の各倍率（幅や高さが 0 のときは 0 で割らないように 1 として扱う）
        scale_x: float = draw_w / max(map_w, 1)
        scale_y: float = draw_h / max(map_h, 1)

        # 縦横の倍率のうち小さい方を返す
        return min(scale_x, scale_y)

    def _calc_zone_positions(
            self, scale: float) -> dict[str, tuple[float, float]]:
        """ 各座標に倍率を掛けて、ウィンドウの中央に寄せた位置の一覧を返す """
        min_x: int = min(zone.x for zone in self._map_data.zones)
        min_y: int = min(zone.y for zone in self._map_data.zones)
        map_w, map_h = self._map_size()
        draw_w, draw_h = self._draw_size()

        # 倍率を掛けた後のマップが描画領域に対して余らせる幅・高さの半分を、
        # 余白に足してマップの左上の位置とする（縦横それぞれ中央寄せになる）
        offset_x: float = self._margin + (draw_w - map_w * scale) / 2
        offset_y: float = self._margin + (draw_h - map_h * scale) / 2

        positions: dict[str, tuple[float, float]] = {}
        for zone in self._map_data.zones:
            x_position: float = (zone.x - min_x) * scale + offset_x
            y_position: float = (zone.y - min_y) * scale + offset_y
            positions[zone.name] = (x_position, y_position)
        return positions

    def _calc_zone_radius(
            self, positions: dict[str, tuple[float, float]]) -> int:
        """ 隣接するゾーン同士が重ならない大きさのゾーン半径を計算して返す """
        # もっとも狭いゾーン間を求める
        min_dist: float = float("inf")
        points: list[tuple[float, float]] = list(positions.values())
        for i, pos1 in enumerate(points):
            for pos2 in points[i + 1:]:
                min_dist = min(min_dist, math.dist(pos1, pos2))

        # 半径をゾーン間の0.4倍（互いに重なり合わない大きさ）に設定する
        radius: int = int(min_dist * 0.4)

        # 半径が８以下、40以上にならないように調整する
        if radius < 8:
            radius = 8
        elif radius > 40:
            radius = 40

        return radius
