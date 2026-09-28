#!/usr/bin/env python3

import os

# pygame は import しただけで案内文を標準出力へ書くので、読み込む前に止める
# （Visualizer は p_types の先で pygame を import する）
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"

from p_types import (  # noqa: E402
    Parser, Planner, Simulator, Renderer, Visualizer
)
from d_types import MapData, Plan, SimulationResult  # noqa: E402
from errors import ParseError, UnreachableError, DeadlockError  # noqa: E402
from colors import ERROR, RESET  # noqa: E402
import sys  # noqa: E402


def fly_in(map_path: str, capacity_info: bool) -> int:
    """このプログラムの中心となるメソッド。 全てのメソッドの呼び出しと例外処理を行う。

    Args:
        map_path (str): マップファイルのパス
        capacity_info (bool): 各ターンの容量の使用状況も出力するか
            （--capacity-info オプションが付いていれば True）

    Returns:
        int: このプログラム全体が正常終了する場合は０。異常終了する場合は１。
    """
    try:
        map_data: MapData = Parser(map_path).parse_map_data()
        plan: Plan = Planner(map_data).plan()
        simulation_result: SimulationResult = \
            Simulator(map_data, plan).simulate()
        Renderer(map_data, simulation_result, capacity_info).print_log()
        Visualizer(map_data, plan, simulation_result).run()
    except FileNotFoundError as e:
        print(f"{ERROR}** {type(e).__name__} **{RESET} {e}")
        return 1
    except UnicodeDecodeError as e:
        print(f"{ERROR}** {type(e).__name__} **{RESET} {e}")
        return 1
    except ParseError as e:
        print(f"{ERROR}** {type(e).__name__} **{RESET} "
              f"{map_path.split('/')[-1]}:{e}")
        return 1
    except UnreachableError as e:
        print(f"{ERROR}** {type(e).__name__} **{RESET} "
              f"{map_path.split('/')[-1]}:{e}")
        return 1
    except DeadlockError as e:
        print(f"{ERROR}** {type(e).__name__} **{RESET} {e}")
        return 1
    except Exception as e:
        print(f"{ERROR}** {type(e).__name__} **{RESET} {e}")
        return 1
    return 0


if __name__ == "__main__":
    capacity_info: bool = False
    if "--capacity-info" in sys.argv:
        capacity_info = True
        sys.argv.remove("--capacity-info")
    if len(sys.argv) != 2:
        sys.stderr.write("usage: python3 fly_in.py <map_file>")
        sys.exit(1)
    sys.exit(fly_in(sys.argv[1], capacity_info))
