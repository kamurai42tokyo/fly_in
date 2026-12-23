*This project has been created as part of the 42 curriculum by kamurai.*

# Fly-in

## Description

Fly-in is a turn-based drone routing simulator. Given a map of zones joined by
bidirectional connections, it moves a fleet of drones from the single `start_hub`
zone to the single `end_hub` zone in as few turns as possible.

The hard part is not finding a shortest path. A zone holds only `max_drones` drones
at a time and a connection carries only `max_link_capacity` per turn, so a whole
fleet sent down one corridor spends the simulation queueing. The real question is
**scheduling**: which drone takes which route, and on which turn.

The approach is to bring time into how capacity is tracked. On a reservation table
keyed by `(place, turn)`, the drones are routed one at a time: each takes the route
on which it arrives earliest, and the slots it uses are reserved before the next
drone is routed. Waiting is one of the moves the search may choose, so congestion is
resolved by shifting a drone in time as well as by routing it around.

The program runs as four stages. Each hands the next one a frozen data object, so a
stage can be read, tested and replaced on its own.

| Stage | Class | What it does | Input → output |
| --- | --- | --- | --- |
| 1. Parsing | `Parser` | Reads the map file line by line, validates every field, and refuses a malformed line with its line number and cause. | map file → `MapData` |
| 2. Planning | `Pathfinder` | Builds the adjacency list with `blocked` zones left out, then answers whether the end zone is reachable at all. | `MapData` → reachable or not |
| | `Router` | Searches, one drone at a time, for the route on which **that** drone arrives earliest, using reservation tables indexed by turn so a place taken on turn 3 is still free on turn 4. | `MapData` → one route per drone |
| | `Planner` | Runs the reachability check, asks `Router` for the routes, and pairs each drone ID with its route. | `MapData` → `Plan` |
| 3. Simulation | `Simulator` | Advances the fleet one turn at a time, moving each drone on the turn its route was planned for, re-checking zone capacity, connection capacity and the two-turn cost of `restricted` zones, and records every move that happens. | `MapData`, `Plan` → `SimulationResult` |
| 4. Presentation | `Renderer` | Writes the required log, one line per turn, to standard output. | `SimulationResult` → stdout |
| | `Visualizer` | Replays the simulation in a pygame window, with playback controls and the performance metrics. | `SimulationResult` → window |

### Zone types

| Type | Movement cost | Behaviour |
| --- | --- | --- |
| `normal` | 1 turn | Default zone. |
| `priority` | 1 turn | Same cost as `normal`, but preferred during pathfinding. |
| `restricted` | 2 turns | The drone spends one turn on the connection, then enters the zone on the next turn. It may not wait on the connection. |
| `blocked` | — | Cannot be entered or traversed. Any route through it is invalid. |

`start_hub` and `end_hub` ignore `max_drones`: all drones may share the start zone,
and any number may be delivered to the end zone. Metadata setting `max_drones` on
those two zones is accepted and ignored, as the subject requires.

## Instructions

### Requirements

* Python **3.10 or later, below 3.14**. The upper bound exists because pygame 2.6.1
  cannot load fonts on Python 3.14.
* [uv](https://docs.astral.sh/uv/) for dependency management.

Runtime dependencies are `pydantic` (data validation) and `pygame` (graphical
output). `flake8` and `mypy` are used for linting and type checking.

### Commands

Running `make` with no target prints the list of available commands.

| Command | Effect |
| --- | --- |
| `make install` | Install the dependencies into a local virtual environment. |
| `make run` | Run the simulation. Set the map with `MAP=...` and extra flags with `OPTIONS=...`. |
| `make debug` | Run the same command under the `pdb` debugger. |
| `make lint` | Run `flake8 .` and `mypy .` with the flags required by the subject. |
| `make lint-strict` | Same as `lint`, with `mypy --strict`. |
| `make clean` | Remove caches such as `__pycache__` and `.mypy_cache`. |

```sh
make install
make run MAP=maps/hard/03_ultimate_challenge.txt
python3 fly_in.py --capacity-info maps/easy/02_simple_fork.txt   # started directly
```

The required log is written to standard output first, and the graphical window opens
afterwards. The program exits with status `0` on success and `1` when the map is
invalid, the end zone is unreachable, the fleet deadlocks, or the window cannot be
opened.

### The `--capacity-info` flag

With `--capacity-info`, every turn of the log is followed by the occupancy of each
zone and the number of drones that crossed each connection during that turn.

```
 T1: D1-bottleneck   D2-bottleneck
Zone start                              : 2/- drones
Zone bottleneck                         : 2/2 drones
...
Connection bottleneck-start             : 2/4 capacity used
```

`start_hub` and `end_hub` have no limit, so theirs is printed as `-`. Without the
flag the output is exactly the required log.

### Controls

| Key | Action |
| --- | --- |
| `→` | Advance one turn. |
| `←` | Go back one turn. |
| `Enter` | Jump back to the initial position. |
| `Space` | Start or stop continuous playback. |
| `↑` `↓` | Make the drones move faster or slower. |
| `Esc` | Close the window. |

Holding `←` or `→` steps through turns continuously.

## Algorithm choices and implementation strategy

### The idea the design turns on

A first attempt treated capacity as something a route *consumes*: walk a shortest
route, subtract its width from a copy of the map, and repeat until the end zone is
no longer reachable.

That model read `max_drones=1` as "only one drone may ever use this zone". It means
"one drone at a time". A funnel of capacity-1 zones in front of the end zone is a
route **the whole fleet can use, one drone per turn**. The subtract-and-repeat model
extracts exactly one route from such a map and queues every drone onto it.

What has to be asked is not *whether* a place is free but *when*. Everything below
follows from that one point.

### Reachability — `Pathfinder`

`Pathfinder` answers one question before any search begins: is the end zone
reachable from the start zone at all? It builds an adjacency list with every
`blocked` zone left out and answers with a breadth-first sweep from the start zone.
If the start or the end zone is itself `blocked` it disappears from that list, so
the map is reported as unsolvable instead of a broken plan being produced silently.

It is a cheap gate that runs once. Keeping it separate means `Router` can assume a
route exists and does not have to distinguish "no route" from "no route *yet*, come
back on a later turn".

### Routing — `Router`

`Router` decides one route per drone. It does not consider the whole fleet at once;
it decides the drones one after another.

`Router` keeps reservation tables that record, for each pairing of a place with a
turn, how many drones use that place on that turn. Each time one drone's route is
settled, `Router` writes that route's share into the tables. The next drone then
searches using only what is still free. Because the tables are read by turn, nothing
stops a drone from using on turn 4 a place that is full on turn 3. That is what lets
a whole fleet pass through a narrow corridor, one drone per turn.

A move into a `restricted` zone reserves exactly what it uses and no more: the
connection on the one turn the drone spends in flight, and the zone's seat from the
landing turn onwards. Reserving the connection on the landing turn as well, or the
seat during the flight, would keep the next drone from taking off until the one ahead
had left the zone, so a capacity-1 `restricted` zone would pass one drone every two
turns instead of one per turn. On `maps/medium/02_circular_loop.txt` that is the
difference between 15 turns and the optimum of 10.

While searching, `Router` estimates the earliest turn on which the drone could reach
the end zone, and examines the smaller estimates first. The estimate adds the turns
still remaining, measured from the shape of the map alone with capacity ignored. A
value that ignores capacity can only come out shorter than reality, so the first
time `Router` reaches the end zone, that arrival is guaranteed to be the drone's
earliest possible one. Compared with a plain search that uses no estimate, the
result is identical and planning on the heaviest map takes a 27th of the time.

`Router` also caps how far ahead it searches. Drone `k` can always get through by
waiting in `start_hub` until every drone before it has been delivered, because
`start_hub` has unlimited capacity and a delivered drone occupies no seat. From that
fact it follows that the last drone arrives no later than the drone count times the
fewest turns from `start_hub` to the end zone, and `Router` uses that as its cap.
The figure is not a guess.

#### Why one drone at a time

Deciding one drone at a time is greedy. Drone 1 takes the fastest route and never
surrenders it, even where surrendering it would help the later drones more. A
max-flow formulation would make an earlier assignment undoable and would remove that
limitation.

The greedy version was chosen deliberately: it is a small change from a plain
shortest-path search, it takes little explaining, and it already reaches the
optimum turn count on every map the subject lists, including the Challenger map
(43 turns, below the 45-turn record). The weakness is real and
the shape of the fix is understood; it simply was not needed to clear the bar.

### Planning — `Planner`

`Planner` is deliberately thin. It runs the reachability gate, asks `Router` for one
route per drone, and pairs drone IDs with routes — nothing else.

There is no "pick the best route for this drone" step, because `Router` already
answered that question for each drone individually. Routes come back in drone order,
so drone `n` gets route `n`.

### Simulation — `Simulator`

The simulator follows the plan's timing but does not trust it blindly. Every drone
holds its route and an index into it; because a route alternates zone, connection,
zone, …, one index describes both "standing in a zone" and "in flight towards a
`restricted` zone". Each route also carries, for every location on it, the turn on
which the drone is planned to be there. A drone never leaves a zone before its
planned turn, so a wait that `Router` chose is reproduced as a wait.

On top of that timing, `Simulator` re-checks every rule as it advances, so a routing
bug surfaces as a refused move rather than as an illegal log. It keeps three tables
for this. `Occupancy` counts how many drones are at each location, `Reservation` how
many are in flight towards each zone, and `LinkPassage` how many took off along or
moved through each connection during the current turn. A drone standing in a zone
moves only if the next zone's occupancy plus reservations is below its `max_drones`
and the connection has not already carried `max_link_capacity` drones this turn.

A drone heading for a `restricted` zone lands one turn after it takes off, so for
that zone the check leaves out the drones the plan has leaving it on the next turn:
their seat is free by the time the new drone lands. Landing does not count as using
the connection, because the drone spent its turn on the connection the turn before.
Without these two points a full `restricted` zone would turn away a drone whose seat
is about to be vacated.

A turn is processed in two passes, and the order matters:

1. **Drones on a connection land first.** The subject forbids waiting on a
   connection, so they must arrive. Landing them first also frees the connection for
   the drones behind them within the same turn.
2. **Drones standing in a zone move second**, ordered by how far they still have to
   travel, so the drone closest to the end goes first and vacates the space the one
   behind it needs. Without this order a column of drones advances one step every two
   turns.

If a turn produces no movement at all, `Simulator` reports a deadlock. It also
asserts two invariants at the end of every turn: the occupancy table must account
for exactly the drones that have not yet arrived, and the reservation table for
exactly the drones in flight.

### Error handling

Each stage raises a specific exception and never prints or exits on its own.
`fly_in()` is the only place that turns an exception into a message and an exit code.

| Exception | Raised by | Condition |
| --- | --- | --- |
| `ParseError` | `Parser` | A line of the map file is malformed: unknown key, bad coordinates, duplicate zone name or connection, malformed metadata, undefined zone in a connection, a dash or a space in a zone name. Validation errors raised by the data classes are re-raised as this one with the line number attached. |
| `UnreachableError` | `Pathfinder`, `Planner` | No drone can reach the end zone: either the start or the end zone is itself `blocked`, or the two are not connected. |
| `DeadlockError` | `Simulator` | A whole turn passed without a single drone being able to move. |
| `VisualizerError` | `Visualizer` | The window could not be opened, for instance with no display available. The `pygame.error` from `pygame.display.set_mode` is re-raised as this one. |
| `FileNotFoundError`, `IsADirectoryError` | the standard library | The path given on the command line is not a readable file. |
| `UnicodeDecodeError` | the standard library | The map file is not readable as text. |

`fly_in()` catches all of them, prints the type name and message on one line, and
returns exit code `1`. `ParseError` and `UnreachableError` are prefixed with the map
file name. A successful run returns `0`. No input has been found that produces a
traceback. The required log is written before the window is opened, so a
`VisualizerError` on a machine without a display never costs you the standard
output.

## Visual representation

The visualiser is a pygame window that replays the simulation. It exists because a
column of text tells you *that* the fleet took 26 turns, while the window shows you
*where* the time was lost.

* **Zone shapes encode the rules.** `start` and `end` are rounded squares,
  `restricted` zones are double circles, `blocked` zones are darkened and crossed
  out, and everything else is a plain circle. Shape rather than colour carries the
  meaning, because the `color=` value is chosen freely by the map (an unknown colour
  name falls back to grey). Priority zones read as lit, from a radial gradient drawn
  behind them and composited additively onto the background.
* **Capacity is always visible.** Every zone carries a badge with its `max_drones`,
  and connections with a capacity above one are labelled at their midpoint.
  Congestion becomes something you can see rather than infer — and since congestion
  is what the algorithm is fighting, that is the most useful thing here.
* **One drone can be followed.** A drone slides between turns instead of
  teleporting, so it can be followed through a junction. Drones sharing a zone are
  laid out on a grid, so a crowded zone shows how crowded it is. The top-left panel
  shows the current turn and the three secondary metrics the subject suggests.
* **Playback is under the reader's control.** Stepping one turn at a time,
  rewinding, restarting and changing speed all matter when the interesting event
  lasts a single turn somewhere in the middle of a long run.

The subject asks for either coloured terminal output or a graphical interface. This
project chose the graphical interface, because the map carries coordinates and the
rules are expressed through shapes and capacities. Standard output is left to the
required log format, so the two outputs never interfere. The library ban in the
subject covers graph logic — `networkx`, `graphlib` and the like — not drawing, and
the adjacency list, the searches and the scheduler are all written from scratch.

### Main pygame API used

* `pygame.display` — opening a borderless window and pushing each finished frame to it.
* `pygame.draw` — every shape: zones, drones, connections, the glow.
* `pygame.Surface` — the drawing canvas, blitting, and the additive glow.
* `pygame.transform.smoothscale` — shrinking an oversized image to keep outlines smooth.
* `pygame.event` and `pygame.key.set_repeat` — reading keys, and key repeat.

pygame is pinned below Python 3.14 because pygame 2.6.1 fails to load fonts on that
version, which is why `requires-python` has an upper bound.

## Example input and expected output

`maps/easy/02_simple_fork.txt` (4 drones; from `start` through `junction` the map
forks into two paths that rejoin at `goal`):

```
nb_drones: 4
start_hub: start 0 0 [color=green]
hub: junction 1 0 [color=yellow max_drones=2]
...
connection: start-junction [max_link_capacity=2]
```

Running `make run MAP=maps/easy/02_simple_fork.txt` produces:

```
 T1: D1-junction     D2-junction
 T2: D1-path_a       D2-path_b       D3-junction     D4-junction
 T3: D1-goal         D2-goal         D3-path_a       D4-path_b
 T4: D3-goal         D4-goal
```

One line per turn, listing the movements that happened during that turn as
`D<ID>-<zone>`. Drones that did not move are omitted, and drones that reached the
end zone are no longer tracked. A drone flying towards a restricted zone appears as
`D<ID>-<connection>` for the turn it spends in transit (`D3-slow_path1-start` in
`maps/medium/03_priority_puzzle.txt` is one).

The leading `T1: ` is a turn label added for readability. The movements themselves
follow the required `D<ID>-<destination>` format.

## Project structure

All source files live at the root of the repository, as the subject requires. The
numbering follows the order the stages run in, so reading the files in numeric order
is reading the program in execution order. `p` is a processing class, `d` a data
class.

| File | Class | Role, or what it holds |
| --- | --- | --- |
| `p1_parser.py` | `Parser` | Map file to `MapData`. |
| `p2_planner.py` | `Planner` | `MapData` to `Plan`. |
| `p3_pathfinder.py` | `Pathfinder` | Blocked-free adjacency and the reachability gate. |
| `p4_router.py` | `Router` | One route per drone, from the turn-indexed reservation tables. |
| `p5_simulator.py` | `Simulator` | `Plan` to `SimulationResult`, following the planned turns and re-checking every rule. |
| `p6_renderer.py` | `Renderer` | The required standard-output log, and `--capacity-info`. |
| `p7_visualizer.py` | `Visualizer` | Window, input and frame composition. |
| `p8_layouter.py` | `Layouter` | Map coordinates to window coordinates. |
| `p9_zone_painter.py` and up | `ZonePainter`, `DronePainter`, `TextPainter` | One image each for a zone, a drone and a piece of text. |
| `d1_zone.py` | `Zone`, `ZoneRole`, `ZoneType` | One zone: name, coordinates, type, capacity, colour. |
| `d2_connection.py` | `Connection` | One link between two zones, and its capacity. |
| `d3_map_data.py` | `MapData` | Drone count, zones and connections, with lookup by name. |
| `d4_plan.py` | `Route`, `Plan` | The routes in use, the planned turn for each location on a route, and the drone-to-route assignment. |
| `d5_search_state.py`, `d6_slot.py` | `State`, `Slot` | A place in the search, and one cell of a reservation table. Both pair a place with a turn. |
| `d7_drone.py` | `Drone` | One drone's route and its position along it. |
| `d8_occupancy.py`, `d9_link_passage.py`, `d10_reservation.py` | `Occupancy`, `LinkPassage`, `Reservation` | The three tables `Simulator` keeps. |
| `d11_simulation_result.py` | `Move`, `Turn`, `SimulationResult` | Every movement of every turn. |
| `d12_layout.py` | `Layout` | Window size, zone positions and zone radius. |
| `fly_in.py` | — | Entry point. The only place that handles exceptions. |
| `errors.py`, `colors.py` | — | The four exception types, and the colours for error messages. |
| `d_types.py`, `p_types.py` | — | Re-export modules, so importers name one module. |

Every class holds exactly one kind of information or performs exactly one kind of
processing. That is why `Simulator` keeps three small tables rather than one large
one: merging them would make it impossible to say which number a given count refers
to. Data classes are built on pydantic and are frozen, so a finished stage cannot be
modified by a later one. `Drone` is the single mutable exception, and only
`Simulator` changes it.

## Resources

* [Dijkstra's algorithm](https://en.wikipedia.org/wiki/Dijkstra%27s_algorithm),
  [breadth-first search](https://en.wikipedia.org/wiki/Breadth-first_search) and
  [A\* search](https://en.wikipedia.org/wiki/A*_search_algorithm) — the reachability
  sweep, the backwards cost computation, and the order the search runs in. The
  priority queue is [`heapq`](https://docs.python.org/3/library/heapq.html).
* [Maximum flow](https://en.wikipedia.org/wiki/Maximum_flow_problem) and
  [flow networks](https://en.wikipedia.org/wiki/Flow_network) — the background for
  treating `(place, turn)` as the unit of capacity, and for the formulation that
  would remove the greedy limitation.
* [pydantic](https://docs.pydantic.dev/) — validators, frozen and strict models, and
  using a model as a dictionary key.
* [pygame](https://www.pygame.org/docs/) — surfaces, blitting, blend modes and the
  event loop.

### Use of AI

Claude (Anthropic) was used as a reviewer and a pair programmer, for:

* pointing out a design mistake
* discussing class splits
* drafting the visualisation code
* writing the verification script
* cross-checking against the subject and the evaluation sheet
* drafting this README
