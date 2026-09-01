#!/usr/bin/env python3

"""
    各例外クラスの定義
"""


class ParseError(Exception):
    ...


class DroneError(ParseError):
    ...


class ZoneError(ParseError):
    ...


class ConnectionError(ParseError):
    ...
