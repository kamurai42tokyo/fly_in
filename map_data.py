#!/usr/bin/env python3

from pydantic import BaseModel, ConfigDict, Field
from zone import Zone
from connection import Connection


class MapData(BaseModel):
    "Zone, Connection で定義したBaseModelクラス出方指定を行う"

    # 生成した値を後天的に変更しないために付けるもの
    model_config = ConfigDict(frozen=True)

    nb_drones: int = Field(ge=1)
    zones: tuple[Zone, ...]
    connections: tuple[Connection, ...]