#!/usr/bin/env python3
"""ウィンドウ上の配置を定義するモジュール。

このファイルが管理するデータ:
    - Layout : ウィンドウの大きさ・ゾーン名ごとのウィンドウ上の位置・ゾーンの半径。

Layouter がウィンドウを開いた直後に 1 回だけ作る読み取り専用データで、
ウィンドウが閉じるまで変化しない。
"""

from pydantic import BaseModel, ConfigDict, Field


class Layout(BaseModel):
    """データクラス：
        - ウィンドウ上の「大きさ・ゾーン名ごとの位置・ゾーンの半径」を管理する。
        - Layouter が作る読み取り専用データで、描画中は変化しない。
    """

    # 生成した値を後天的に変更しないために付けるもの
    model_config = ConfigDict(frozen=True)

    width: int = Field(ge=1)                    # ウィンドウの横幅
    height: int = Field(ge=1)                   # ウィンドウの縦幅
    positions: dict[str, tuple[float, float]]   # ゾーン名 → ウィンドウ上の位置 (x, y)
    radius: int = Field(ge=1)                   # ゾーンの半径
