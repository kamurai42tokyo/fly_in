#!/usr/bin/env python3
"""文字を画像にするモジュール。

このファイルが担う処理:
    - TextPainter : 文字列を、指定した大きさと色の文字の画像 (pygame.Surface) にして返す。
                    フォントの一覧を 1 か所で持ち、ZonePainter（ゾーン名）・DronePainter（番号）・
                    Visualizer（指標）の 3 か所から使われる。

入力は文字列・文字の大きさ・色、出力は pygame.Surface。
ウィンドウには描かない（画像を貼り付けるのは呼び出し側）。
フォントを読み込むため、pygame.init() の後に生成すること。
"""

import pygame


class TextPainter:
    """処理クラス：
        文字列を、指定した大きさと色の文字の画像にして返す。
    """

    def __init__(self) -> None:
        """使う大きさのフォントを読み込んで一覧にまとめる

        フォントを読み込むため、pygame.init() の後に生成すること。
        """
        # 文字のフォントサイズごとの一覧
        self._fonts: dict[int, pygame.font.Font] = self._get_fonts()

    def paint(self, text: str, size: int,
              color: pygame.Color) -> pygame.Surface:
        """文字列を、大きさ size・色 color の文字の画像にして返す

        Args:
            text (str): 描く文字列
            size (int): 文字の大きさ（self._fonts のキーのいずれか）
            color (pygame.Color): 文字の色

        Returns:
            pygame.Surface: 文字の画像
        """
        # 指定サイズのフォントで、文字をなめらか (antialias=True) に描いた画像を返す
        return self._fonts[size].render(text, True, color)

    def _get_fonts(self) -> dict[int, pygame.font.Font]:
        """ 文字のフォントサイズごとの一覧を返す """
        fonts: dict[int, pygame.font.Font] = {}
        for size in (12, 15, 18, 22, 28):
            fonts[size] = pygame.font.Font(None, size)
        return fonts
