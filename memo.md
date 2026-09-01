# 設計メモ

## 相関図

```
                          fly_in.py
                    （エントリポイント・例外の捕捉）
                              │
                              │ map_path
                              ▼
                          parser.py
                    ┌─────────────────────┐
                    │  Parser             │
                    │  ・行を切り分ける    │
                    │  ・関係を検証する    │
                    └──────────┬──────────┘
                               │ 文字列のまま渡す
                 ┌─────────────┼─────────────┐
                 ▼             ▼             ▼
            zone.py      connection.py    map_data.py
            ┌───────┐    ┌──────────┐    ┌─────────┐
            │ Zone  │    │Connection│    │ MapData │
            └───┬───┘    └────┬─────┘    └────┬────┘
                │             │                │
                └─────────────┴────────────────┘
                              │ 値を検証して生成
                              ▼
                          MapData
                    （ドローン数・ゾーン・接続）
                              │
                              ▼
                       graph.py 以降へ
                （経路計算・ターン進行・出力・描写）
```

エラーは全て `errors.py` の `ParseError` に集約し、`fly_in.py` が 1 箇所で捕捉する。

```
Zone / Connection ──ValidationError──▶ Parser ──ParseError──▶ fly_in.py
                                    （行番号を付与）        （表示して終了）
```

## 各ファイルの役割

### parser.py

テキストファイルを `MapData` に変換する。入口が文字列、出口が型付きオブジェクト。

- 行の構造を解く（コメント除去、種類の判別、`[...]` の分解）
- 行をまたぐ関係を検証する（名前の重複、未定義ゾーンへの接続、接続の重複）
- `ValidationError` を捕まえ、行番号を付けて `ParseError` として投げ直す

値そのものの検証とグラフの構築は行わない。

### zone.py

1 つのゾーンを表す。ファイルの 1 行が 1 インスタンスに対応する。

- `ZoneRole` — 役割（START / HUB / END）。行頭の接頭辞に対応
- `ZoneType` — 種別（NORMAL / PRIORITY / RESTRICTED / BLOCKED）。`zone=` に対応
- `Zone` — 名前・座標・役割・種別・色・収容数を保持

値の検証を担う。名前に `-` や空白を含まないこと、座標が整数であること、
`max_drones` が正の整数であることを、生成時に保証する。
`capacity` / `cost` / `is_passable` を提供し、経路計算側に分岐を書かせない。

### connection.py

2 つのゾーンを結ぶ双方向の辺を表す。

- `Connection` — 両端のゾーン名と `max_link_capacity` を保持

`a-b` と `b-a` は同一の接続として扱う。

## 補足

- `Zone` / `Connection` / `MapData` は `frozen=True`。生成後は変更しない
- ドローン（毎ターン更新）は対象外。別途 `drone.py` で扱う
