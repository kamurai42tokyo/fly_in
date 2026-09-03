#!/usr/bin/env python3

"""
    ①　マップファイルを開く。
    ②　 ＃ から行末までのコメントと空行を取り除く。
    ③　残った行番号と行の種類（ドローン数/ゾーン/接続）を付ける。
"""


class Parse:
    """
        処理クラス：
         - 「ファイルを開く」「コメント・空行を除く」「行の種類を判別する」を担う。 
         - input    : マップファイルのパス
         - output   : マップ情報（ドローン数/ゾーン/接続）
    """
    def __init__(self, map_path: str) -> None:
        self._map_text: str = self._strip_comment(self._read_map(map_path))

    def _strip_comment()
        
