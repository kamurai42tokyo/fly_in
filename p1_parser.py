#!/usr/bin/env python3
"""マップファイルを読み取り、MapData を組み立てるモジュール。

このファイルが担う処理:
    - Parser : マップファイルを 1 行ずつ読み、コメント (# から行末まで) と空行を除き、
               行の種類 (ドローン数 / ゾーン / 接続) を見分けて値を取り出す。

入力はマップファイルのパス、出力は MapData。
書式の誤りは行番号付きの ParseError として送出する。
経路探索や容量の計算はせず、「ファイルに書いてある事実」を取り出すことだけを担う。
"""

from d_types import MapData, Zone, ZoneRole, ZoneType, Connection
from errors import ParseError
from pydantic import ValidationError

ZONE_ROLE: dict[str, ZoneRole] = {
    "start_hub": ZoneRole.START,
    "hub": ZoneRole.HUB,
    "end_hub": ZoneRole.END
}

ZONE_TYPE: dict[str, ZoneType] = {
    "normal": ZoneType.NORMAL,
    "priority": ZoneType.PRIORITY,
    "restricted": ZoneType.RESTRICTED,
    "blocked": ZoneType.BLOCKED
}


class Parser:
    """
        処理クラス：
         - 「ファイルを開く」「コメント・空行を除く」「行の種類を判別する」を担う。
         - input    : マップファイルのパス
         - output   : マップ情報（ドローン数/ゾーン/接続）
    """

    def __init__(self, map_path: str) -> None:
        """マップファイルのパスを受け取り、抽出結果を溜める入れ物を初期化する

        Args:
            map_path (str): マップファイルのパス
        """
        self._map_path: str = map_path              # マップファイルのパス
        self._nb_drones: int = 0                    # ドローン数
        self._zones: list[Zone] = []                # ゾーンの情報
        self._connections: list[Connection] = []    # 接続の情報

    def parse_map_data(self) -> MapData:
        """マップファイルから情報を抽出し、抽出したデータで作成したMapDataインスタンスを返す

        Raises:
            ParseError: Parse フェーズにおけるエラー

        Returns:
            MapData: マップファイルの全行の情報を見渡せるクラス
        """
        self._read_map()
        try:
            return MapData(
                nb_drones=self._nb_drones,
                zones=self._zones,
                connections=self._connections
            )
        except ValidationError as e:
            err = e.errors()[0]
            field = err["loc"][0] if err["loc"] else "MapData"
            raise ParseError(f" '{field}': {err['msg']}")

    def _parse_nb_drones(self, line_no: int, value: str) -> int:
        """ドローン数を抽出して返す

        Args:
            line_no (int): 行番号
            value (str): 「ドローン数」

        Raises:
            ParseError: ドローン数が適切な値でない （int型である必要がある）
            ParseError: ドローン数が適切な値でない （１以上の値である必要がある）

        Returns:
            int: ドローン数
        """
        try:
            nb_drones: int = int(value)
        except ValueError:
            raise ParseError(f"{line_no}: "
                             "Invalid number of drones: "
                             f"'{value}' cannot be converted to int")
        if nb_drones < 1:
            raise ParseError(f"{line_no}: "
                             "Invalid number of drones: "
                             f"'{nb_drones}' must be at least 1")
        return nb_drones

    def _parse_tags(self, line_no: int, tags: str) -> dict[str, str]:
        """「[key=value key=value ...]」の形のタグブロックを辞書にして返す

        ゾーンにも接続にも共通で使う。ここで構文だけを確かめ、
        key の名前と value の中身が妥当かは呼び出し側が判断する。

        Args:
            line_no (int): 行番号
            tags (str): 角括弧で囲まれたタグブロックの文字列

        Raises:
            ParseError: 角括弧で囲まれていない
            ParseError: 角括弧が入れ子になっている、または数が合っていない
            ParseError: 角括弧の中身が空である
            ParseError: 「key=value」の形になっていない （"=" がちょうど1個でない）
            ParseError: key または value が空である
            ParseError: 同じ key が2回以上現れる

        Returns:
            dict[str, str]: タグ名 → その値
        """
        # 角括弧は前後の1文字だけを外す。
        # strip("[]") では "[[color=blue]]" のように何個あっても剥がしてしまう
        if not tags.startswith("[") or not tags.endswith("]"):
            raise ParseError(f"{line_no}: "
                             f"Invalid tag format: '{tags}' "
                             f"must be wrapped in '[' and ']'")
        body: str = tags[1:-1]

        # 外したあとに角括弧が残っていれば、入れ子か数が合っていない
        if "[" in body or "]" in body:
            raise ParseError(f"{line_no}: "
                             f"Invalid tag format: '{tags}' "
                             f"has unbalanced or nested brackets")
        if not body.strip():
            raise ParseError(f"{line_no}: "
                             f"Invalid tag format: '{tags}' is empty")

        parsed: dict[str, str] = {}
        for tag in body.split():
            # 「key=value」の形になっているかをチェック（"=" がちょうど1個）
            parts: list[str] = tag.split("=")
            if not len(parts) == 2 or not parts[0] or not parts[1]:
                raise ParseError(f"{line_no}: "
                                 f"Invalid tag format: '{tag}' "
                                 f"must be written as 'key=value'")

            # 同一の key が既出でないかをチェック
            if parts[0] in parsed:
                raise ParseError(f"{line_no}: "
                                 f"Duplicate tag key: '{parts[0]}'")
            parsed[parts[0]] = parts[1]
        return parsed

    def _parse_zone_tags(self, line_no: int, tags: str) \
            -> tuple[ZoneType, int, str | None]:
        """ゾーン情報のタグ文字列を解析してtype/max_drones/colorを返す

        Args:
            line_no (int): 行番号
            tags (str): 角括弧で囲まれたタグブロックの文字列

        Raises:
            ParseError: タグの構文が正しくない （_parse_tags から送出される）
            ParseError: zone の値が normal/priority/restricted/blocked のいずれでもない
            ParseError: max_drones の値が正の整数でない
            ParseError: key が zone/max_drones/color のいずれでもない

        Returns:
            tuple[ZoneType, int, str | None]: ゾーンタイプ、最大ドローン数、色の3要素
        """
        zone_type: ZoneType = ZoneType.NORMAL
        max_drones: int = 1
        color: str | None = None

        for tag_key, tag_value in self._parse_tags(line_no, tags).items():
            if tag_key == "zone":
                if tag_value not in ZONE_TYPE:
                    raise ParseError(f"{line_no}: "
                                     f"Invalid zone type: '{tag_value}'")
                zone_type = ZONE_TYPE[tag_value]
            elif tag_key == "max_drones":
                if not tag_value.isdigit():
                    raise ParseError(f"{line_no}: "
                                     f"Invalid max_drones: '{tag_value}' "
                                     f"must be a positive integer")
                max_drones = int(tag_value)
            elif tag_key == "color":
                color = tag_value
            else:
                raise ParseError(f"{line_no}: "
                                 f"Unknown zone tag key: '{tag_key}'")
        return zone_type, max_drones, color

    def _parse_zone(self, line_no: int, key: str, value: str) -> Zone:
        """ゾーン情報を抽出して返す

        Args:
            line_no (int): 行番号
            key (str): 「start_hub/hub/end_hub」
            value (str): 「ゾーン情報」

        Raises:
            ParseError: ゾーン情報が適切でない （行の構成が正しくない）
            ParseError: ゾーン情報が適切でない （ゾーン名が重複している）
            ParseError: ゾーン情報が適切でない （ゾーンの座標が整数でない）
            ParseError: ゾーン情報が適切でない （インスタンスの生成に失敗）

        Returns:
            Zone: １つのゾーン情報
        """

        # 行の構成が正しいかをチェック
        value_info: list[str] = value.split(" ", 3)
        if not len(value_info) == 3 and not len(value_info) == 4:
            raise ParseError(f"{line_no}: "
                             f"Invalid zone format: {value}")

        name: str = value_info[0]

        # ゾーン名が既出かどうかをチェック
        if name in (zone.name for zone in self._zones):
            raise ParseError(f"{line_no}: "
                             f"Duplicate zone name: '{name}'")

        # ゾーンの座標が整数かをチェック
        try:
            x: int = int(value_info[1])
            y: int = int(value_info[2])
        except ValueError:
            raise ParseError(f"{line_no}: "
                             f"Invalid zone coordinates in "
                             f"'{name}' definition")

        # デフォルトのタグ情報（type/max_drones/color）を付与し、タグがあれば上書き
        zone_type: ZoneType = ZoneType.NORMAL
        max_drones: int = 1
        color: str | None = None
        if len(value_info) == 4:
            zone_type, max_drones, color \
                = self._parse_zone_tags(line_no, value_info[3])

        # 抽出した情報でインスタンス作成
        try:
            zone = Zone(
                role=ZONE_ROLE[key],
                name=name,
                x=x,
                y=y,
                zone_type=zone_type,
                max_drones=max_drones,
                color=color
            )
        except ValidationError as e:
            raise ParseError(f"{line_no}: "
                             f"Invalid zone definition in '{name}': "
                             f"{e.errors()[0]['msg']}")
        return zone

    def _parse_connection(self, line_no: int, value: str) -> Connection:
        """接続情報を抽出して返す

        Args:
            line_no (int): 行番号
            value (str): 「<ゾーン１>-<ゾーン2>」

        Raises:
            ParseError: 接続情報が適切でない （行の構成が正しくない）
            ParseError: 接続情報が適切でない （タグエリアの記述が正しくない）
            ParseError: 接続情報が適切でない （同一ゾーン同士を接続している）
            ParseError: 接続情報が適切でない （接続情報が重複している）
            ParseError: 接続情報が適切でない （タグの記述形式が正しくない）
            ParseError: 接続情報が適切でない （max_link_capacityが正の整数でない）
            ParseError: 接続情報が適切でない （インスタンスの生成に失敗）
            ParseError: 接続情報が適切でない （zone1のゾーン名が未定義）
            ParseError: 接続情報が適切でない （zone2のゾーン名が未定義）

        Returns:
            Connection: １つの接続情報
        """

        # 行の構成が正しいかをチェック
        if "-" not in value:
            raise ParseError(f"{line_no}: "
                             f"Invalid connection format: {value}")

        # タグが存在するかをチェック
        # 最初の空白で 1 回だけ割る。タグの中の空白まで割らないため
        tag: str = ""
        if " " in value:
            value, tag = value.split(" ", 1)

        # 接続情報が正しいか（既に存在するゾーンか/同一ゾーン同士を接続してないか）をチェック
        if value.split("-")[0] < value.split("-")[1]:
            zone1: str = value.split("-")[0]
            zone2: str = value.split("-")[1]
        else:
            zone1 = value.split("-")[1]
            zone2 = value.split("-")[0]
        if zone1 == zone2:
            raise ParseError(f"{line_no}: "
                             f"Invalid connection: zone "
                             f"'{zone1}' can't connect to itself")

        # 接続情報が既出かどうかをチェック
        if (zone1, zone2) in (
                (con.zone1, con.zone2) for con in self._connections):
            raise ParseError(f"{line_no}: "
                             f"Duplicate connection")

        # タグ情報の抽出
        max_link_capacity: int = 1
        if tag:
            for tag_key, tag_value in self._parse_tags(line_no, tag).items():
                if not tag_key == "max_link_capacity":
                    raise ParseError(f"{line_no}: "
                                     f"Unknown connection tag key: "
                                     f"'{tag_key}'")
                if not tag_value.isdigit():
                    raise ParseError(f"{line_no}: "
                                     f"Invalid connection definition in "
                                     f"'{value}': max_link_capacity must "
                                     f"be a positive integer")
                max_link_capacity = int(tag_value)

        # 抽出した情報でインスタンス作成
        try:
            connection = Connection(
                zone1=zone1,
                zone2=zone2,
                max_link_capacity=max_link_capacity
            )
        except ValidationError as e:
            raise ParseError(f"{line_no}: "
                             f"Invalid connection definition in '{value}': "
                             f"{e.errors()[0]['msg']}")

        # ゾーン名が既出かどうかをチェック
        if zone1 not in (zone.name for zone in self._zones):
            raise ParseError(f"{line_no}: "
                             f"Undefined zone name in connection: '{zone1}'")
        if zone2 not in (zone.name for zone in self._zones):
            raise ParseError(f"{line_no}: "
                             f"Undefined zone name in connection: '{zone2}'")
        return connection

    def _read_map(self) -> None:
        """マップファイルを１行ずつ読み取り、抽出した情報をインスタンス変数へ格納する

        Raises:
            ParseError: マップファイルの記述が適切でない （行の構成が正しくない）
            ParseError: マップファイルの記述が適切でない （ドローン数が重複して定義されている）
            ParseError: マップファイルの記述が適切でない （ドローン数より先にゾーン／接続情報が定義されている）
        """
        with open(self._map_path, "r") as f:
            for line_no, line in enumerate(f, start=1):
                # コメントアウトより右を切り捨てる
                cur_line: str = line.split("#", 1)[0]
                cur_line = cur_line.rstrip()
                if cur_line:
                    if ":" not in cur_line:
                        raise ParseError(f"{line_no}: "
                                         f"Invalid line format: '{cur_line}'")
                    key: str = cur_line.split(":")[0]
                    value: str = cur_line.split(":")[1].lstrip()
                    if key == "nb_drones":
                        if not self._nb_drones \
                                and not self._zones and not self._connections:
                            # ドローン数/ゾーン/接続情報がまだ定義されていない場合
                            self._nb_drones = \
                                self._parse_nb_drones(line_no, value)
                        elif self._nb_drones:
                            # ドローン数が既に定義済みの場合
                            raise ParseError(f"{line_no}: "
                                             "Duplicate nb_drones definition")
                        elif not self._nb_drones \
                                and any([self._zones, self._connections]):
                            # ドローン数がまだ定義されておらず、他の情報が定義済みの場合
                            raise ParseError(f"{line_no}: "
                                             "nb_drones must be defined "
                                             "before any zone or connection")
                    elif key in ZONE_ROLE:
                        self._zones.append(
                            self._parse_zone(line_no, key, value))
                    elif key == "connection":
                        self._connections.append(
                            self._parse_connection(line_no, value))
                    else:
                        # nb_drones / ゾーン / connection のいずれでもない行。
                        # 黙って捨てると書いた指定が無視されるので、ここで止める
                        raise ParseError(f"{line_no}: "
                                         f"Unknown key: '{key}'")
