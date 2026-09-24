#!/usr/bin/env python3

"""
    - 各例外クラスの定義
    - fly_in.py が捕まえてメッセージを表示し、終了コード 1 で終了する。
"""


class ParseError(Exception):
    """マップファイルの記述が不正なときに送出する例外

    - p_parser.py が行ごとの検証で送出する。 
    - Zone / Connection / MapData が投げたValidationError も、
      行番号を付けてこの例外として投げ直される。
    
    """


class UnreachableError(Exception):
    """start から end までドローンが到達できないときに送出する例外

    - p_pathfinder.py が start_hub / end_hub のゾーンタイプが blocked である場合に、
      p_planner.py が経路を1本も見つけられなかった場合に送出する。
    """


class DeadlockError(Exception):
    """どのドローンも動けなくなったときに送出する例外

    - p3_simulator.py が、1ターンに1機も移動できなかった場合に送出する。
    """


class VisualizerError(Exception):
    """GUI のウィンドウを開けないときに送出する例外

    - p6_visualizer.py が、pygame.display.set_mode の pygame.error を
      受けてこの例外として投げ直す。
    """
