#!/usr/bin/env python3

from enum import Enum
from pydantic import BaseModel, ConfigDict, Field, field_validator


class Connection(BaseModel):
    """ １つの接続情報の定義。（不正な値で生成しようとするとエラーになる）"""

    # 生成した値を後天的に変更しないために付けるもの
    model_config = ConfigDict(frozen=True, strict=True)

    connection: str

    @field_validator("connection")
    @staticmethod
    def _check_connection(v: str) -> str:
        zone1: str = 