#!/usr/bin/env python3
"""ゾーン 1 つ分の画像を作るモジュール。

このファイルが担う処理:
    - ZonePainter : Zone の種別と color= に合った図形を縁取り付きで描き、
                    ゾーン名を中に書いた画像 (pygame.Surface) を作って返す。
                    縁をなめらかにするため大きく描いてから縮小し、1 度作った画像はゾーン名ごとに取っておいて使い回す。
                    PRIORITY のゾーンには、加算合成で貼るための「光の画像」も別に作って返す (paint_halo)。

入力は Zone と半径、出力は pygame.Surface。
ウィンドウには描かない（画像を貼り付けるのは Visualizer）。
未知の color= 値は灰色で代わりに描く。
フォントを読み込むため、pygame.init() の後に生成すること。
"""

from d_types import Zone, ZoneRole, ZoneType
import pygame


class ZonePainter:
    """処理クラス：
        Zone 1 つ分の画像を作って返す。ウィンドウには描かない。
    """

    def __init__(self) -> None:
        """図形と文字の描き方を決める値と、画像の置き場を用意する

        フォントを読み込むため、pygame.init() の後に生成すること。
        """
        # ゾーンの縁の線の太さ
        self._zone_border_width: int = 3

        # PRIORITY の光がゾーンの縁から外へ広がる距離（ゾーン半径に対する割合）と、
        # 縁のすぐ外側での光の強さ（0.0〜1.0。加算合成で背景に足す色の割合）
        self._halo_spread_ratio: float = 0.6
        self._halo_max_intensity: float = 0.8

        # ゾーンの縁をなめらかにするために、何倍の大きさで描写して縮小するか
        self._supersample: int = 4

        # 文字のフォントサイズごとの一覧
        self._fonts: dict[int, pygame.font.Font] = self._get_fonts()

        # ゾーン名ごとの、描画済みのゾーン画像の一覧
        self._zone_images: dict[str, pygame.Surface] = {}

        # ゾーン名ごとの、描画済みの光の画像の一覧（PRIORITY のゾーンだけ）
        self._halo_images: dict[str, pygame.Surface] = {}

    def paint(self, zone: Zone, radius: int) -> pygame.Surface:
        """ゾーン画像を返す。未作成なら作ってから返す

        Args:
            zone (Zone): 描くゾーン
            radius (int): ゾーンの半径

        Returns:
            pygame.Surface: 図形・縁取り・ゾーン名を描いたゾーン画像
        """
        if zone.name not in self._zone_images:
            self._zone_images[zone.name] = \
                self._make_zone_image(zone, radius)
        return self._zone_images[zone.name]

    def paint_halo(self, zone: Zone, radius: int) -> pygame.Surface | None:
        """PRIORITY のゾーンなら光の画像を返す。未作成なら作ってから返す

        光の画像は黒地に黄色の明るさを描いたもので、Visualizer が加算合成
        (pygame.BLEND_RGB_ADD) で背景に足して貼る前提。PRIORITY 以外は None。

        Args:
            zone (Zone): 描くゾーン
            radius (int): ゾーンの半径

        Returns:
            pygame.Surface | None: 光の画像。PRIORITY 以外のゾーンなら None
        """
        if zone.zone_type != ZoneType.PRIORITY:
            return None
        if zone.name not in self._halo_images:
            self._halo_images[zone.name] = self._make_halo_image(radius)
        return self._halo_images[zone.name]

    def _get_fonts(self) -> dict[int, pygame.font.Font]:
        """ 文字のフォントサイズごとの一覧を返す """
        fonts: dict[int, pygame.font.Font] = {}
        for size in (12, 15, 18, 22):
            fonts[size] = pygame.font.Font(None, size)
        return fonts

    def _make_zone_image(self, zone: Zone, radius: int) -> pygame.Surface:
        """ ゾーンの図形を大きく描いてから縮小し、縁のなめらかなゾーン画像を返す """
        # 初期色の設定（赤, 緑, 青 = 128, 128, 128）
        color: pygame.Color = pygame.Color(128, 128, 128)

        # ゾーンがpygameに存在する色情報を持っている場合は色を設定
        if zone.color in pygame.colordict.THECOLORS:
            color = pygame.Color(zone.color)

        # 画像の一辺の長さ（図形と右下の容量バッジがはみ出さないように余白を足す）
        side: int = 2 * radius + 8

        # N倍後の画像の一辺の長さ
        large_side: int = side * self._supersample

        # N倍後のゾーンの半径
        large_radius: int = radius * self._supersample

        # N倍後のゾーンの縁の線の太さ
        large_zone_border_width: int = \
            self._zone_border_width * self._supersample

        # N倍の大きな透明の描写領域を作成する
        large_surface: pygame.Surface = \
            pygame.Surface((large_side, large_side), pygame.SRCALPHA)

        # N倍の大きな透明の描写領域へ図形を描画する
        self._draw_zone_shape(large_surface, zone, color, large_radius,
                              large_side // 2, large_side // 2,
                              large_zone_border_width)

        # 元の大きさになめらかに縮小する
        image: pygame.Surface = \
            pygame.transform.smoothscale(large_surface, (side, side))

        # ゾーン名を描く
        self._draw_zone_name(image, zone, color, radius,
                             side // 2, side // 2)

        # 右下に容量バッジを描く（START/END は無制限なので描かない）
        self._draw_capacity(image, zone, radius, side // 2, side // 2)

        return image

    def _draw_zone_shape(self, screen: pygame.Surface, zone: Zone,
                         color: pygame.Color, radius: int, x: int, y: int,
                         zone_border_width: int) -> None:
        """ ゾーン種別にあった形を描画する """
        # 縁取りの色（赤, 緑, 青 = 230, 230, 230）
        outline: pygame.Color = pygame.Color(230, 230, 230)

        # START/END は角の丸い四角で描画する
        if zone.role in (ZoneRole.START, ZoneRole.END):
            width: int = 2 * radius
            height: int = 2 * radius
            shape: pygame.Rect = pygame.Rect(0, 0, width, height)
            shape.center = (x, y)
            pygame.draw.rect(screen, color, shape, border_radius=radius // 3)
            pygame.draw.rect(screen, outline, shape, width=zone_border_width,
                             border_radius=radius // 3)
        # RESTRICTEDは二重丸で描画する
        elif zone.zone_type == ZoneType.RESTRICTED:
            inner_radius: int = int(radius * 0.8)
            pygame.draw.circle(screen, color, (x, y), radius)
            pygame.draw.circle(
                screen, outline, (x, y), radius, width=zone_border_width)
            pygame.draw.circle(
                screen, outline, (x, y), inner_radius,
                width=zone_border_width)
        # NORMAL/PRIORITY/BLOCKEDは丸を描画する。BLOCKEDは暗くして × 印も描画する
        else:
            if zone.zone_type == ZoneType.NORMAL or \
                    zone.zone_type == ZoneType.PRIORITY:
                pygame.draw.circle(screen, color, (x, y), radius)
            else:
                pygame.draw.circle(
                    screen, color.lerp((0, 0, 0), 0.6), (x, y), radius)
            pygame.draw.circle(
                screen, outline, (x, y), radius, width=zone_border_width)

            # × 印の描画
            if zone.zone_type == ZoneType.BLOCKED:
                d: int = int(radius * 0.6)
                cross_right: int = x + d
                cross_left: int = x - d
                cross_top: int = y + d
                cross_bottom: int = y - d
                pygame.draw.line(screen, outline, (cross_left, cross_bottom),
                                 (cross_right, cross_top), zone_border_width)
                pygame.draw.line(screen, outline, (cross_left, cross_top),
                                 (cross_right, cross_bottom),
                                 zone_border_width)

    def _make_halo_image(self, radius: int) -> pygame.Surface:
        """ 縁の外側ほど暗くなる黄色い光を、黒地に描いた画像を作って返す """
        # 光がゾーンの縁から外へ広がる距離（px）
        spread: int = max(int(radius * self._halo_spread_ratio), 4)

        # 画像の一辺の長さ（光の端までがちょうど収まる大きさ）
        side: int = 2 * (radius + spread)

        # N倍後の一辺・半径・広がり
        large_side: int = side * self._supersample
        large_radius: int = radius * self._supersample
        large_spread: int = spread * self._supersample

        # 黒地の描写領域
        # （加算合成で貼るとき、黒は背景に何も足さない = 透明の代わり）
        large_surface: pygame.Surface = \
            pygame.Surface((large_side, large_side))
        center: tuple[int, int] = (large_side // 2, large_side // 2)

        # 外側の大きい丸から内側へ順に、1px ずつ明るくした塗りつぶしの丸を重ねる。
        # 明るさは縁からの距離の二乗で落とす（光の減衰らしく見せる）
        for i in range(large_spread, -1, -1):
            t: float = i / large_spread
            intensity: float = self._halo_max_intensity * (1 - t) ** 2
            glow: tuple[int, int, int] = \
                (int(255 * intensity), int(215 * intensity), 0)
            pygame.draw.circle(large_surface, glow, center, large_radius + i)

        # 元の大きさになめらかに縮小する
        return pygame.transform.smoothscale(large_surface, (side, side))

    def _draw_capacity(self, screen: pygame.Surface, zone: Zone,
                       radius: int, x: int, y: int) -> None:
        """ ゾーンの右下に、容量 max_drones を書いた小さな丸のバッジを描く """
        # START/END は容量が無制限なので描かない
        if zone.role in (ZoneRole.START, ZoneRole.END):
            return

        # バッジの中心（ゾーンの中心から右下へ半径 × 0.7）と半径（ゾーン半径の 0.35 倍、最小 7px）
        badge_x: int = int(x + radius * 0.7)
        badge_y: int = int(y + radius * 0.7)
        badge_radius: int = max(int(radius * 0.35), 7)

        # 暗い丸 + 白い縁の上に、白い数字を載せる
        pygame.draw.circle(screen, (40, 40, 40), (badge_x, badge_y),
                           badge_radius)
        pygame.draw.circle(screen, (230, 230, 230), (badge_x, badge_y),
                           badge_radius, width=1)
        text: pygame.Surface = self._fonts[12].render(
            str(zone.max_drones), True, (255, 255, 255))
        screen.blit(text, text.get_rect(center=(badge_x, badge_y)))

    def _draw_zone_name(
            self, screen: pygame.Surface, zone: Zone,
            color: pygame.Color, radius: int, x: int, y: int) -> None:
        """ ゾーン名を、ゾーンオブジェクトの中に収まる一番大きい文字で描画する """
        # 明るい背景には黒文字、暗い背景には白文字を使う
        brightness: float = \
            0.299 * color.r + 0.587 * color.g + 0.114 * color.b
        if brightness > 150:
            text_color = pygame.Color(0, 0, 0)
        else:
            text_color = pygame.Color(255, 255, 255)

        # ゾーンの縁取りと重ならずに文字をおける幅と高さ
        limit: float = radius * 1.4

        # ゾーン名を「_」で区切って複数行にする
        lines: list[str] = zone.name.split("_")

        # 大きい文字から順に試して、枠内に収まった大きさで文字を描画する
        for size in sorted(self._fonts, reverse=True):
            # ゾーン名を構成する各行を、文字の画像にしてリストにまとめる
            images: list[pygame.Surface] = [
                self._fonts[size].render(line, True, text_color)
                for line in lines
            ]

            # ゾーン名を構成する全行のうち最も長い横幅
            text_w: int = max(image.get_width() for image in images)

            # ゾーン名を構成する全行の高さの合計
            text_h: int = sum(image.get_height() for image in images)

            # 横幅と高さがゾーンの縁取りと重ならなければ描画
            if text_w <= limit and text_h <= limit:
                # 画像の中心がゾーンの中心（y座標）と一致するように、1行目の上端を設定
                top: float = y - text_h / 2

                # 各行の画像を上から１つずつ取り出して描画する
                for image in images:
                    screen.blit(image, image.get_rect(midtop=(x, top)))
                    top += image.get_height()
                return
