#!/usr/bin/env python3
"""接続 (ゾーンとゾーンを結ぶ経路) のデータを定義するモジュール。

このファイルが管理するデータ:
    - Connection : 接続 1 つ分の情報。

マップファイルのパース時に確定する読み取り専用データで、
シミュレーション中に変化することはない。
"""

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Connection(BaseModel):
    """データクラス：
        - 接続 1 つ分の「両端のゾーン名」と「同時に通過できる機数の上限」を管理する。
        - パース時に確定する読み取り専用データで、シミュレーション中は変化しない。
        - 不正な値で生成しようとするとエラーになる。
    """

    # 生成した値を後天的に変更しないために付けるもの
    model_config = ConfigDict(frozen=True, strict=True)

    zone1: str                                          # ゾーン１
    zone2: str                                          # ゾーン２
    max_link_capacity: int = Field(default=1, ge=1)     # 接続の容量

    @property
    def name(self) -> str:
        """zone1 と zone2 を結ぶ Connection（文字列） を返す"""        
        return f"{self.zone1}-{self.zone2}"

    @field_validator("zone1", "zone2")
    @staticmethod
    def _check_zone(v: str) -> str:
        """zone1 と zone2 のゾーン名が空文字でないかを検証する

        Args:
            v (str): 検証対象のゾーン名 （zone1 または zone2 の値）

        Raises:
            ValueError: ゾーン名が空文字である

        Returns:
            str: 検証を通過したゾーン名
        """
        if not v:
            raise ValueError("zone name must not be empty")
        return v
