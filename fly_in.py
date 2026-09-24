#!/usr/bin/env python3

from p_types import Parser, Planner, Simulator, Renderer, Visualizer
from d_types import MapData, Plan, SimulationResult
from errors import ParseError, UnreachableError, DeadlockError
from colors import ERROR, RESET
import sys


def fly_in(map_path: str) -> int:
    """このプログラムの中心となるメソッド。 全てのメソッドの呼び出しと例外処理を行う。

    Args:
        map_path (str): マップファイルのパス

    Returns:
        int: このプログラム全体が正常終了する場合は０。異常終了する場合は１。
    """    
    try:
        map_data: MapData = Parser(map_path).parse_map_data()
        plan: Plan = Planner(map_data).plan()
        simulation_result: SimulationResult = \
            Simulator(map_data, plan).simulate()
        Renderer(map_data, simulation_result).print_log()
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
    if len(sys.argv) != 2:
        sys.stderr.write("usage: python3 fly_in.py <map_file>")
        sys.exit(1)
    sys.exit(fly_in(sys.argv[1]))
