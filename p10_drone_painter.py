#!/usr/bin/env python3
"""ドローン 1 機分の画像を作るモジュール。

このファイルが担う処理:
    - DronePainter : ドローンの番号を書いた小さい丸の画像 (pygame.Surface) を作って返す。
                     1 度作った画像は番号ごとに取っておいて使い回す。

入力はドローンの番号と半径、出力は pygame.Surface。
ウィンドウには描かない（画像を貼り付けるのは Visualizer）。
番号の文字は TextPainter に作ってもらう。
pygame.init() の後に生成すること。
"""

from p11_text_painter import TextPainter
import pygame


class DronePainter:
    """処理クラス：
        ドローン 1 機分の画像を作って返す。ウィンドウには描かない。
    """

    def __init__(self, text_painter: TextPainter) -> None:
        """番号の文字を作る係を受け取り、画像の置き場を用意する

        フォントを使うため、pygame.init() の後に生成すること。

        Args:
            text_painter (TextPainter): 番号の文字を画像にする係
        """
        # 番号の文字を作る係
        self._text_painter: TextPainter = text_painter

        # 番号ごとの、描画済みのドローン画像の一覧
        self._drone_images: dict[int, pygame.Surface] = {}

        # 丸の縁の線の太さ
        self._border_width: int = 2

        # 番号に使う文字の大きさの候補（TextPainter が持つサイズのみ。大きい順に試す）
        self._font_sizes: tuple[int, ...] = (22, 18, 15, 12)

    def paint(self, drone_id: int, radius: int) -> pygame.Surface:
        """ドローン画像を返す。未作成なら作ってから返す

        Args:
            drone_id (int): ドローンの番号（1から）
            radius (int): ドローンの半径

        Returns:
            pygame.Surface: 丸と番号を描いたドローン画像
        """
        if drone_id not in self._drone_images:
            self._drone_images[drone_id] = \
                self._make_drone_image(drone_id, radius)
        return self._drone_images[drone_id]

    def _make_drone_image(self, drone_id: int,
                          radius: int) -> pygame.Surface:
        """ 丸を描き、その中に番号を書いたドローン画像を作って返す """
        # 丸の色（赤, 緑, 青 = 255, 200, 0）・縁取りの色・番号の文字色
        color: pygame.Color = pygame.Color(255, 200, 0)
        outline: pygame.Color = pygame.Color(230, 230, 230)
        text_color: pygame.Color = pygame.Color(0, 0, 0)

        # 画像の一辺の長さ（縁取りがはみ出さないように余白を足す）
        side: int = 2 * radius + 2

        # 透明の描写領域を作り、その中心に丸と縁取りを描く
        image: pygame.Surface = pygame.Surface((side, side), pygame.SRCALPHA)
        center: tuple[int, int] = (side // 2, side // 2)
        pygame.draw.circle(image, color, center, radius)
        pygame.draw.circle(image, outline, center, radius,
                           width=self._border_width)

        # 番号を、縁取りと重ならずに丸の中に収まる一番大きい文字で描く
        limit: float = radius * 1.4
        text: str = str(drone_id + 1)
        for size in self._font_sizes:
            text_image: pygame.Surface = \
                self._text_painter.paint(text, size, text_color)
            if text_image.get_width() <= limit and \
                    text_image.get_height() <= limit:
                break

        # どの大きさでも収まらなければ、最後に試した一番小さい文字をそのまま使う
        image.blit(text_image, text_image.get_rect(center=center))

        return image
