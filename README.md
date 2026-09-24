*This project has been created as part of the 42 curriculum by kamurai.*

# Fly-in

## Description

Fly-in is a turn-based drone routing simulator. Given a graph of zones connected
by bidirectional links, it moves a fleet of drones from the single `start_hub`
zone to the single `end_hub` zone in as few simulation turns as possible, while
respecting every movement and capacity rule defined by the map.

The program is built from four independent stages:

1. **Parsing** — read the map file and turn it into validated data.
2. **Planning** — search the graph for the routes the fleet will use and assign
   one route to every drone.
3. **Simulation** — advance the fleet turn by turn, enforcing zone capacity,
   connection capacity and the two-turn cost of restricted zones.
4. **Presentation** — write the required log to standard output and replay the
   whole simulation in a graphical window.

Each stage produces a finished, read-only data object that the next stage
consumes, so a stage can be read, tested and replaced on its own.

### Zone types

| Type         | Movement cost | Behaviour                                             |
| ------------ | ------------- | ----------------------------------------------------- |
| `normal`     | 1 turn        | Default zone.                                          |
| `priority`   | 1 turn        | Same cost as `normal`, but preferred during pathfinding. |
| `restricted` | 2 turns       | The drone spends one turn on the connection, then enters the zone on the next turn. It cannot wait on the connection. |
| `blocked`    | —             | Cannot be entered or traversed. Any route through it is invalid. |

`start_hub` and `end_hub` ignore `max_drones`: all drones may share the start
zone, and any number of drones may be delivered to the end zone.

## Instructions

### Requirements

* Python **3.10 or later, below 3.14**. The upper bound exists because
  pygame 2.6.1 cannot load fonts on Python 3.14.
* [uv](https://docs.astral.sh/uv/) for dependency management.

Runtime dependencies are `pydantic` (data validation) and `pygame` (graphical
output). `flake8` and `mypy` are used for linting and type checking.

### Commands

Running `make` with no target prints the list of available commands.

| Command           | Effect                                                              |
| ----------------- | ------------------------------------------------------------------- |
| `make install`    | Install the dependencies into a local virtual environment.           |
| `make run`        | Run the simulation. Override the map with `MAP=...`.                 |
| `make debug`      | Run the same command under the `pdb` debugger.                       |
| `make lint`       | Run `flake8 .` and `mypy .` with the flags required by the subject.  |
| `make lint-strict`| Same as `lint`, with `mypy --strict`.                                |
| `make clean`      | Remove caches such as `__pycache__` and `.mypy_cache`.               |

```sh
make install
make run MAP=maps/hard/03_ultimate_challenge.txt
```

The program can also be started directly:

```sh
python3 fly_in.py maps/easy/02_simple_fork.txt
```

The required log is written to standard output first, and the graphical window
opens afterwards. The program exits with status `0` on success and `1` when the
map is invalid, the end zone is unreachable, the fleet deadlocks, or the window
cannot be opened.

### Controls

| Key     | Action                                    |
| ------- | ----------------------------------------- |
| `→`     | Advance one turn.                          |
| `←`     | Go back one turn.                          |
| `Enter` | Jump back to the initial position.          |
| `Space` | Start or stop continuous playback.          |
| `↑` `↓` | Make the drones move faster or slower.      |
| `Esc`   | Close the window.                           |

Holding `←` or `→` steps through turns continuously.

## Algorithm choices and implementation strategy

### Pathfinding — `Pathfinder`

The adjacency list is built from the map with every `blocked` zone left out, so
blocked zones simply do not exist as far as the search is concerned. If the
start or the end zone is itself blocked, the search reports the map as
unsolvable instead of silently producing a broken plan.

Reachability is answered with a breadth-first sweep from the start zone. The
cost of every zone to the end zone is then computed with a Dijkstra search that
runs **backwards from the end zone**, using a binary heap. Two facts shape the
cost function:

* The cost of a move is decided by the **destination** zone, not the origin:
  entering a `restricted` zone costs 2 turns, everything else costs 1.
* `priority` zones carry a secondary key in the heap, so when two neighbours
  reach the end at the same cost the priority one wins.

Computing the cost once from the end, rather than running a fresh search from
each drone, means a route can later be walked greedily in a single pass: from
any zone, the next step is the neighbour that minimises
`cost of entering it + its cost to the end`.

No graph library is used; the adjacency list, the breadth-first sweep and the
Dijkstra search are all written from scratch.

### Planning — `Planner`

A single shortest route is rarely enough, because a narrow corridor forces the
whole fleet into a queue. The planner therefore extracts routes one at a time:

1. Walk the greedy shortest route described above.
2. Compute the **width** of that route: the smallest capacity among the zones
   and connections it uses. That is how many drones can travel it side by side.
3. Subtract that width from a copy of the map. A zone or connection whose
   remaining capacity reaches zero disappears from the copy.
4. Repeat on the reduced map until the end zone is no longer reachable.

The result is a set of routes that can be used at the same time without ever
competing for the same capacity. Drones are then assigned one by one: each drone
picks the route on which it would arrive earliest, given how many drones are
already queued on it. A wide but slightly longer route therefore beats a short
one that is already full.

Finally the planner computes a **lower bound**: the turn on which the last drone
would arrive if nothing ever blocked it. For a route of cost `c` and width `w`
carrying `k` drones this is `c + ceil(k / w) - 1`, and the bound for the map is
the largest value across the routes in use. The simulation can never finish
earlier than this number, so the gap between the two is a direct measure of how
much throughput is being lost. The graphical view displays both.

### Simulation — `Simulator`

Every drone holds its route and an index into it. Because a route alternates
zone, connection, zone, …, a single index describes both "standing in a zone"
and "in flight towards a restricted zone".

Three small tables enforce the rules, and each one answers exactly one question:

* `Occupancy` — how many drones are in each zone right now.
* `Reservation` — how many drones are in flight towards each restricted zone,
  so that a zone is never oversubscribed by drones that have already committed
  to entering it.
* `LinkPassage` — how many drones have used each connection during the current
  turn. It is reset at the start of every turn.

A turn is processed in two passes, and the order matters:

1. **Drones that are on a connection land first.** They must arrive, since the
   subject forbids waiting on a connection. Landing them first also frees the
   connection for the drones behind them within the same turn.
2. **Drones standing in a zone move second**, ordered by how far they still have
   to travel, so that the drone closest to the end goes first and vacates the
   space the one behind it needs. Without this order a whole column of drones
   advances one step every two turns instead of every turn.

If a turn produces no movement at all, the fleet is deadlocked and the program
reports it instead of looping forever. Two invariants are asserted at the end of
every turn: the occupancy table must account for exactly the drones that have
not yet arrived, and the reservation table for exactly the drones in flight.

### Error handling

Each stage raises a specific exception — `ParseError`, `UnreachableError`,
`DeadlockError`, `VisualizerError` — and never prints or exits on its own.
`fly_in()` is the only place that turns an exception into a message and an exit
code, which keeps the stages testable and the error output consistent.

| Exception            | Raised by      | Condition                                                                         |
| -------------------- | -------------- | --------------------------------------------------------------------------------- |
| `ParseError`         | `Parser`       | A line of the map file is malformed: unknown key, bad coordinates, duplicate zone name or connection, invalid metadata, undefined zone in a connection. Validation errors raised by the data classes are re-raised as this one, with the line number attached. |
| `UnreachableError`   | `Pathfinder`, `Planner` | No drone can reach the end zone: either the start or the end zone is itself `blocked`, or no route at all could be found between them. |
| `DeadlockError`      | `Simulator`    | A whole turn passed without a single drone being able to move.                       |
| `VisualizerError`    | `Visualizer`   | The window could not be opened, for instance with no display available. The `pygame.error` from `pygame.display.set_mode` is re-raised as this one. |
| `FileNotFoundError`  | the standard library | The map file given on the command line does not exist.                       |
| `UnicodeDecodeError` | the standard library | The map file is not readable as text.                                        |

Every one of them is caught in `fly_in()`, which prints a single line naming the
exception type and its message, then returns exit code `1`. `ParseError` and
`UnreachableError` are prefixed with the map file name so the faulty line can be
found immediately. A successful run returns `0`.

The required log is written before the window is opened, so a `VisualizerError`
on a machine without a display never costs you the standard output.

## Visual representation

The visualiser is a pygame window that replays the simulation. It exists
because a column of text tells you *that* the fleet took 26 turns, while the
window shows you *where* the time was lost.

* **Layout.** Map coordinates are scaled to the window while preserving the
  aspect ratio, and the whole map is centred both horizontally and vertically.
  The zone radius is derived from the closest pair of zones, so zones never
  overlap regardless of how dense the map is.
* **Zone shapes encode the rules.** `start` and `end` are rounded squares,
  `restricted` zones are double circles, `blocked` zones are darkened and
  crossed out, and everything else is a plain circle. Shape rather than colour
  carries the meaning, because the `color=` value is chosen freely by the map.
* **Priority zones glow.** A radial gradient is drawn behind the zone and
  composited additively onto the background, so a priority zone reads as lit
  rather than merely outlined, whatever colour the map gave it.
* **Capacity is always visible.** Every zone carries a badge with its
  `max_drones`, and connections with a capacity above one are labelled at their
  midpoint. Congestion becomes something you can see rather than infer.
* **Drones interpolate between turns.** A drone slides from its previous
  position to the new one instead of teleporting, which makes it possible to
  follow an individual drone through a junction. Drones sharing a zone are laid
  out on a grid, so a crowded zone shows how crowded it is instead of hiding
  every drone behind the last one drawn.
* **Metrics panel.** The top-left corner shows the current turn, the theoretical
  lower bound, the gap between the measured result and that bound, the average
  number of drones moved per turn, and the current playback speed. The gap turns
  red if it is ever negative, which would mean the lower-bound formula is wrong.
* **Playback is under the reader's control.** Stepping one turn at a time,
  rewinding, restarting and changing speed all matter when the interesting event
  lasts a single turn somewhere in the middle of a long run.

Standard output is deliberately left to the required log format, so the two
outputs never interfere with each other.

### Why pygame

The subject asks for either coloured terminal output or a graphical interface.
This project chose the graphical interface, because the map carries coordinates
and the rules are expressed through shapes and capacities: drawing them in place
says more than any amount of text, and it leaves standard output free to hold
exactly the required log and nothing else. The library ban in the subject covers
graph logic — `networkx`, `graphlib` and the like — not drawing, and the
adjacency list, the searches and the scheduler are all written from scratch.

pygame is pinned below Python 3.14 because pygame 2.6.1 fails to load fonts on
that version, which is why `requires-python` has an upper bound.

### pygame API used

**Modules**

| API | Purpose |
| --- | --- |
| `pygame.init()`, `pygame.quit()` | Start up and tear down the subsystems. `init` must run before any font is loaded. |
| `pygame.display` | Read the desktop size (`get_desktop_sizes`), open a borderless window (`set_mode` with `NOFRAME`), set the title (`set_caption`) and push the finished frame to the screen (`flip`). |
| `pygame.event`, `pygame.key` | Collect the events since the last frame (`event.get`) and make a held key repeat its `KEYDOWN` (`key.set_repeat`), which is how holding an arrow steps through turns. |
| `pygame.time` | Elapsed milliseconds (`get_ticks`), used by the movement animation and the playback interval, and a cap on frames per second (`Clock.tick`). |
| `pygame.draw` | All shapes. Circles (`circle`) for zones, double circles, drones and the glow; rounded rectangles (`rect`) for the start and end zones; lines (`line`) for connections, the cross on blocked zones and the shaft of an arrow; polygons (`polygon`) for the arrow head. |
| `pygame.transform` | Shrink an image drawn at four times the size (`smoothscale`), which is how the outlines are kept smooth. |
| `pygame.font` | Load the default font (`Font`) and turn a string into an anti-aliased image (`render`). |

**Classes**

| API | Purpose |
| --- | --- |
| `pygame.Surface` | The drawing canvas. Created transparent with `SRCALPHA`, filled with `fill`, stamped with `blit` — and with `special_flags=BLEND_RGB_ADD` for the additive glow. `get_rect` computes where to stamp it, and `get_size`, `get_width` and `get_height` measure it. |
| `pygame.Rect` | Position and size of a shape. Alignment uses `center`, `topright`, `midright`, `midleft` and `midtop`. |
| `pygame.Color` | Colours as RGB plus alpha, and the blend between two colours (`lerp`), which is how a blocked zone is darkened towards black. |

**Constants and errors**

| API | Purpose |
| --- | --- |
| `pygame.SRCALPHA`, `pygame.NOFRAME`, `pygame.BLEND_RGB_ADD` | A transparent surface, a borderless window, and additive compositing. |
| `pygame.QUIT`, `pygame.KEYDOWN`, `pygame.K_*` | Event and key identification. The keys used are `K_RIGHT`, `K_LEFT`, `K_RETURN`, `K_KP_ENTER`, `K_SPACE`, `K_UP`, `K_DOWN` and `K_ESCAPE`. |
| `pygame.colordict.THECOLORS` | The table of known colour names, used to decide whether a map's `color=` value can be drawn or has to fall back to grey. |
| `pygame.error` | Raised when the window cannot be opened. It is re-raised as `VisualizerError`. |

## Example input and expected output

`maps/easy/02_simple_fork.txt`:

```
# Easy Level 2: Simple fork with two paths
nb_drones: 4

start_hub: start 0 0 [color=green]
hub: junction 1 0 [color=yellow max_drones=2]
hub: path_a 2 1 [color=blue]
hub: path_b 2 -1 [color=blue]
end_hub: goal 3 0 [color=red]

connection: start-junction [max_link_capacity=2]
connection: junction-path_a
connection: junction-path_b
connection: path_a-goal
connection: path_b-goal
```

Running `make run MAP=maps/easy/02_simple_fork.txt` produces:

```
T1: D0-junction     D1-junction
T2: D0-path_a       D1-path_b       D2-junction     D3-junction
T3: D0-goal         D1-goal         D2-path_a       D3-path_b
T4: D2-goal         D3-goal
```

One line per turn, listing the movements that happened during that turn as
`D<ID>-<zone>`. Drones that did not move are omitted, and drones that reached
the end zone are no longer tracked. A drone flying towards a restricted zone
appears as `D<ID>-<connection>` for the turn it spends in transit.

## Project structure

All files live at the root of the repository, as required.

### Processing classes

| File                  | Class          | Role                                        |
| --------------------- | -------------- | ------------------------------------------- |
| `p1_parser.py`        | `Parser`       | Map file to `MapData`.                      |
| `p2_planner.py`       | `Planner`      | `MapData` to `Plan`.                        |
| `p3_simulator.py`     | `Simulator`    | `Plan` to `SimulationResult`.               |
| `p4_pathfinder.py`    | `Pathfinder`   | Adjacency, reachability, cost to the end zone. |
| `p5_renderer.py`      | `Renderer`     | The required standard-output log.           |
| `p6_visualizer.py`    | `Visualizer`   | Window, input and frame composition.        |
| `p7_layouter.py`      | `Layouter`     | Map coordinates to window coordinates.      |
| `p8_zone_painter.py`  | `ZonePainter`  | One zone image.                             |
| `p9_drone_painter.py` | `DronePainter` | One drone image.                            |
| `p10_text_painter.py` | `TextPainter`  | One text image.                             |

### Data classes

| File                      | Class                              | Holds                                                     |
| ------------------------- | ---------------------------------- | --------------------------------------------------------- |
| `d1_map_data.py`          | `MapData`                          | Drone count, zones and connections, with lookup by name.   |
| `d2_zone.py`              | `Zone`, `ZoneRole`, `ZoneType`     | One zone: name, coordinates, type, capacity, colour.       |
| `d3_connection.py`        | `Connection`                       | One link between two zones, and its capacity.              |
| `d4_plan.py`              | `Route`, `Plan`                    | The routes in use, the drone-to-route assignment and the lower bound. |
| `d5_simulation_result.py` | `Move`, `Turn`, `SimulationResult` | Every movement of every turn.                              |
| `d6_drone.py`             | `Drone`                            | One drone's route and its position along it.               |
| `d7_occupancy.py`         | `Occupancy`                        | How many drones are at each location.                      |
| `d8_link_passage.py`      | `LinkPassage`                      | How many drones crossed each connection this turn.         |
| `d9_reservation.py`       | `Reservation`                      | How many drones are committed to entering each zone.       |
| `d10_layout.py`           | `Layout`                           | Window size, zone positions and zone radius.               |

### Other files

| File                       | Contents                                             |
| -------------------------- | ---------------------------------------------------- |
| `fly_in.py`                | Entry point. The only place that handles exceptions.  |
| `errors.py`                | The four exception types.                             |
| `colors.py`                | ANSI colour constants used for error messages.        |
| `d_types.py`, `p_types.py` | Re-export modules, so importers name one module.      |

Data classes are built on pydantic and are frozen, so a finished stage cannot be
modified by a later one. `Drone` is the single exception: it is the only object
that changes during a simulation, and only `Simulator` changes it.

## Resources

* [The Python `heapq` module](https://docs.python.org/3/library/heapq.html) —
  the binary heap behind the Dijkstra search.
* [Dijkstra's algorithm](https://en.wikipedia.org/wiki/Dijkstra%27s_algorithm)
  and [breadth-first search](https://en.wikipedia.org/wiki/Breadth-first_search)
  — the two searches implemented in `Pathfinder`.
* [Maximum flow and edge-disjoint paths](https://en.wikipedia.org/wiki/Maximum_flow_problem)
  — the idea behind extracting routes one at a time and subtracting their
  capacity, which is the shape of the planner.
* [pydantic documentation](https://docs.pydantic.dev/) — validators, frozen
  models and `model_copy`.
* [pygame documentation](https://www.pygame.org/docs/) — surfaces, blitting,
  blend modes and the event loop.

### Use of AI

Claude (Anthropic) was used throughout the project as a reviewer and a pair
programmer. Concretely:

* **Design discussion.** Splitting the original single visualiser class into
  `Visualizer`, `Layouter`, `ZonePainter` and the `Layout` data class, and
  deciding which responsibility belonged where.
* **Visualisation.** Drafting the drone, text and painter classes, the turn
  playback and keyboard controls, the interpolated movement, the grid layout for
  drones sharing a zone, and the additive glow used for priority zones. Each
  option was proposed, compared and chosen before being written.
* **Verification.** Writing throwaway scripts that replay every map and check
  that no zone or connection capacity is ever exceeded, that no drone enters a
  blocked zone, and that the measured turn count never falls below the lower
  bound.
* **Requirement review.** Cross-checking the implementation against the subject
  PDF, which is how the output-format deviation and the missing docstrings were
  found.

The graph algorithms, the parser and the simulation rules were written and are
understood by the author; AI assistance was used to review them and to build the
presentation layer around them.
