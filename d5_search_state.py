#!/usr/bin/env python3
"""経路探索の途中の居場所を表すデータを定義するモジュール。

このファイルが管理するデータ:
    - State : 「どのゾーンに、何ターン目にいるか」の組。

Router が 1 機分の経路を探すときの探索の状態で、同じゾーンでもターンが違えば別の状態として扱う。
「そのゾーンに何機いられるか」はターンごとに変わるため、場所だけでは空きを判定できないことによる。
パース時に確定する地図の事実 (Zone) とは別物で、探索が終われば捨てられる。
"""

from pydantic import BaseModel, ConfigDict


class State(BaseModel):
    """データクラス：
        - 経路探索の途中の居場所「どのゾーンに、何ターン目にいるか」を管理する。
        - 辞書のキーと集合の要素に使うため、生成後は変更しない （frozen）。
    """

    # 生成した値を後天的に変更しないために付けるもの
    model_config = ConfigDict(frozen=True, strict=True)

    zone_name: str  # いるゾーンの名前
    turn: int       # そのゾーンにいるターン
