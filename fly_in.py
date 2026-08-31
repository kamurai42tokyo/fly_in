#!/usr/bin/env python3

import sys

"""
    ~~~ ここからを別ファイル ~~~

    【処理】入力の解釈
     1. マップファイルを開いて１行ずつ読む
     2. マップファイルの構文チェック
     3. メタデータの解析

    【データ】地図（構築後は不変）
     4. 座標の記憶
     5. 接続の記憶

    【データ】ドローン（毎ターン更新）
     6. ドローンの現在状態の保持

    【処理】シミュレーション
     7. 経路の計算
     8. ターン進行（スケジューリング）

    【データ】結果（追記のみ）
     9. ターン毎の移動履歴の記録

    【処理】出力
    10. 移動結果をターミナルへ出力
    11. ビジュアライザー（GUI）へ１ターン毎の動きを描写

    【型】共通
    12. 例外クラスの定義

    ~~~ ここまでを別ファイル ~~~

"""


def fly_in(map_path: str) -> int:
    """
    このプログラムの中心となるメソッド。
    全てのメソッドの呼び出しと例外処理を行う。
    """
    try:
        ...
    except Exception as e:
        print(e)
        return 1
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.stderr.write("usage: python3 fly_in.py <map_file>")
        sys.exit(1)
    sys.exit(fly_in(sys.argv[1]))
