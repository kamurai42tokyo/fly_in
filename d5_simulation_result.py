#!/usr/bin/env python3
"""シミュレーション結果のデータを定義するモジュール。

このファイルが管理するデータ:
    - Move             : ドローン 1 機の 1 ターン分の移動 (機 ID・移動元・移動先)。
    - Turn             : 1 ターンの間に起きた Move をまとめたもの。
    - SimulationResult : 開始から終了までの全 Turn の履歴と、
                         その数から導く合計ターン数 total_turns。

Simulator がターンごとに追記して作る「外へ返す完成品」で、完成後は frozen=True の読み取り専用。
Renderer はこれだけを入力として表示を作る。
計算途中の作業用の状態 (占有表・接続の通過数・予約席など) はここには含まれず、
Simulator クラスが内部に持つ。
"""

from pydantic import BaseModel, ConfigDict


class Move(BaseModel):
    """データクラス：
        - ドローン 1 機の 1 ターン分の移動（機 ID・移動元 src・移動先 dest）を管理する。
    """
    model_config = ConfigDict(frozen=True)

    drone_id: int   # このドローンのID
    src: str        # このドローンの移動元 （ゾーン名、または接続名）
    dest: str       # このドローンの移動先 （ゾーン名、または接続名）


class Turn(BaseModel):
    """データクラス：
        - 1 ターンの間に起きた移動（Move）の一覧を管理する。
    """
    model_config = ConfigDict(frozen=True)

    moves: list[Move]   # このターンに発生した移動 （Move） をまとめたもの


class SimulationResult(BaseModel):
    """データクラス：
        - 開始から終了までの全 Turn の履歴を管理する。
        - Simulator が作り、Renderer はこれだけを入力として表示を作る。
    """
    model_config = ConfigDict(frozen=True)

    turns: list[Turn]   # 全ターンの移動の履歴をすべてまとめたもの

    @property
    def total_turns(self) -> int:
        """全機が end へ着くまでにかかった合計ターン数"""
        return len(self.turns)
